"""Apply reviewed RC9 return-to-menu dialogue bodies to an isolated data layer."""

import argparse
import csv
import json
import re
import shutil
from collections import defaultdict, deque
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir

from .rule_body_academy import (
    COLUMNS,
    FALLBACKS,
    FIELDS,
    KEY,
    LOAN,
    full_bucket,
)
from .rule_body_academy import read_witness as read_bucket_witness
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import (
    Rows,
    check_sources,
    read_ledger,
    scan_bindings,
)
from .rule_data_guards import (
    BORNANEW_OPTION_GATE,
    BORNANEW_TRIGGER,
    check_display_markup,
    check_options,
    check_rule_text,
    rule_rows,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.tsv')
DISPATCH = re.compile(r'!?Fire(?:All|Best) ([A-Za-z][A-Za-z0-9_]*)')
LOCAL_OPTION = re.compile(r'\$option = ([A-Za-z][A-Za-z0-9_]*)(?: 0)?')
# Ambient native commands were reviewed separately from rule-to-rule transitions.
# Tooltip commands act on the option panel, not the last paragraph.
CONDITION_COMMANDS = frozenset(
    """AICores Commission HA_CMD HT_CMD HostileFleetNearbyAndAware
    MiscCMD MissionHubCMD PK_CMD PersonIsDefaultMarketPost
    PlayerFleetHasShipWithBaseHull PlayerFleetHasShipWithId PlayerHasCargo RepGTE
    RepairAvailable RepairEnoughSupplies
    RepairNeeded RollProbability SellToFleet ZGRTurnIn""".split()
)
SCRIPT_COMMANDS = frozenset(
    """AddCommodity AddRaidObjective AddText AdjustRepActivePerson
    MakeOptionOpenCore PrintDescription RemoveOption RepGTE SalvageGenFromSeed
    SetEnabled SetOptionColor SetOptionText SetShortcut SetStoryOption SetTooltip
    SetTooltipHighlightColors
    SetTooltipHighlights ShowDefaultVisual ShrineCMD unset""".split()
)
REFLECTION = re.compile(
    r'Call (?:\$global\.(?:bffi|gaATG|gaDHO|gaFC|gaIntro2|gaKA|gaPZ|gaVIP|'
    r'locrlf|rdsm|rsom|sd7s|sdtu)'
    r'_ref updateData|\$mHub setMHOptionText)'
    r'|CallEvent \$global\.ttli_unpaidEventRef (?:isMajorLoan|noPaymentMessage)'
    r'|CallEvent \$mpm_eventRef hasEnough'
)


# Only guard already-applied display parameters in the incoming combined layer.
PRIOR_DISPLAY = re.compile(r'((?:AddText|SetTooltip [A-Za-z0-9_]+) )"([^"\\]+)"')


def same_script_controls(before: str, after: str) -> bool:
    original, merged = before.split('\n'), after.split('\n')
    if len(original) != len(merged):
        return False
    for en, zh in zip(original, merged, strict=True):
        if en == zh:
            continue
        src, dst = PRIOR_DISPLAY.fullmatch(en), PRIOR_DISPLAY.fullmatch(zh)
        if (
            not src
            or not dst
            or src[1] != dst[1]
            or check_display_markup(src[2], dst[2])
        ):
            return False
    return True


def read_manifest(path: Path = MANIFEST) -> tuple[list[Approval], dict[str, list[str]]]:
    approvals: list[Approval] = []
    publishers: dict[str, list[str]] = {}
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != [*COLUMNS, 'publishers_json']:
            raise ReviewRequired('返回通用菜单正文白名单表头不符')
        for key, en, zh, pub in rows:
            source, localized, owner = map(json.loads, (en, zh, pub))
            match = KEY.fullmatch(key)
            if (
                not match
                or match[1] in publishers
                or not isinstance(source, str)
                or not isinstance(localized, str)
                or source == localized
                or check_rule_text(source, localized)
                or not isinstance(owner, list)
                or not owner
                or not all(isinstance(item, str) and item for item in owner)
            ):
                raise ReviewRequired(f'{key}：白名单重复或格式无效')
            publishers[match[1]] = owner
            approvals.append(Approval(key, match[1], source, localized))
    if not approvals:
        raise ReviewRequired('返回通用菜单正文白名单为空')
    return approvals, publishers


def preceding_text_scope(
    rows: Rows, direct: dict[str, list[str]]
) -> dict[tuple[str, str], list[str]]:
    """Follow built-in literal calls while the caller's paragraph can still be last."""
    triggers: dict[str, list[str]] = defaultdict(list)
    for rid, row in rows.items():
        triggers[row['trigger']].append(rid)
    queue = deque([('PopulateOptions', ''), ('FireAllIntercept', '')])
    visited: dict[tuple[str, str], list[str]] = {}
    while queue:
        trigger, gate = queue.popleft()
        if (trigger, gate) in visited:
            continue
        bucket = triggers[trigger]
        if gate:
            reachable = set(direct.get(gate, ())) | FALLBACKS | {LOAN}
            bucket = [rid for rid in bucket if rid in reachable]
        visited[trigger, gate] = bucket
        for rid in bucket:
            row = rows[rid]
            for field, commands in (
                ('conditions', CONDITION_COMMANDS),
                ('script', SCRIPT_COMMANDS),
            ):
                # Both dispatchers append the selected nonempty body before runScript.
                # Match-time commands still execute before that append.
                if field == 'script' and row['text'].strip():
                    continue
                selected = ''
                for raw in row[field].splitlines():
                    line = raw.strip()
                    if not line or line.startswith('#'):
                        continue
                    if (
                        field == 'script'
                        and line == 'ClearText'
                        and rid == 'gaATGkantasDenHostileOverride1'
                    ):
                        # This intercept discards the caller's entire text panel.
                        break
                    if dispatch := DISPATCH.fullmatch(line):
                        dest = dispatch[1]
                        if dest == BORNANEW_TRIGGER and not selected:
                            raise ReviewRequired(f'{rid}：缺少可复核的固定选项转接')
                        queue.append(
                            (dest, selected if dest == BORNANEW_TRIGGER else '')
                        )
                    elif not (
                        line.startswith(('$', '!$'))
                        or line.split()[0].lstrip('!') in commands
                        or REFLECTION.fullmatch(line)
                    ):
                        raise ReviewRequired(
                            f'{rid}：菜单可能读取上一段，或命令未经复核：{line}'
                        )
                    assignment = (
                        LOCAL_OPTION.fullmatch(line) if field == 'script' else None
                    )
                    selected = assignment[1] if assignment else ''
    return visited


def check_routes(stock: Rows, current: Rows, publishers: dict[str, list[str]]) -> None:
    index = full_bucket(stock, current, read_bucket_witness())
    gates: dict[str, str] = {}
    for rid in publishers:
        row = stock[rid]
        match = BORNANEW_OPTION_GATE.fullmatch(row['conditions'])
        if (
            not match
            or row['trigger'] != BORNANEW_TRIGGER
            or row['script'] != 'FireAll PopulateOptions'
            or row['options'].strip()
            or index.get(match[1]) != [rid]
            or row['conditions'] != f'$option == {match[1]}'
        ):
            raise ReviewRequired(f'{rid}：不再是单一返回通用菜单的选项')
        gates[rid] = match[1]
    scope = preceding_text_scope(stock, index)
    if preceding_text_scope(current, index) != scope:
        raise ReviewRequired('通用菜单的后继规则或顺序漂移')
    scoped = {rid for bucket in scope.values() for rid in bucket} | publishers.keys()
    for rows in (stock, current):
        pub, refs = scan_bindings(rows, set(gates.values()))
        if any(
            pub[gate] != publishers[rid] or refs[gate] for rid, gate in gates.items()
        ):
            raise ReviewRequired('选项发布者或脚本直接调用关系漂移')
        scoped |= {rid for group in pub.values() for rid in group}
    for rid in scoped:
        before, after = stock[rid], current[rid]
        if (
            any(before[f] != after[f] for f in FIELDS[:2])
            or not same_script_controls(before['script'], after['script'])
            or (
                before['options'] != after['options']
                and check_options(before['options'], after['options'])
            )
            or bool(before['text'].strip()) != bool(after['text'].strip())
        ):
            raise ReviewRequired(f'{rid}：规则条件、脚本、选项或后继正文形状漂移')


def patch_rules(
    original: str,
    current: str,
    approvals: list[Approval],
    publishers: dict[str, list[str]],
) -> tuple[str, list[Change]]:
    if {a.rule_id for a in approvals} != publishers.keys():
        raise ReviewRequired('白名单与发布者证据不一致')
    stock = rule_rows(original)
    check_routes(stock, rule_rows(current), publishers)
    patched, records, already = apply_batch(current, original, approvals, column='text')
    if already or {c.key for c in records} != {a.key for a in approvals}:
        raise ReviewRequired('试写回执与批准的正文键不一致')
    check_routes(stock, rule_rows(patched), publishers)
    return patched, records


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, ROOT, stock.parent))
    ):
        raise ReviewRequired('输出须是仓库和输入树之外的全新 TEMP 目录')
    approvals, publishers = read_manifest()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, {a.key for a in approvals})
    original = read_rules_file(stock)
    check_sources(
        rule_rows(original),
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        approvals,
    )
    patched, changes = patch_rules(
        original, read_rules_file(tree / RULES), approvals, publishers
    )
    delta = [['csv', RULES, change.key, 'verified_write'] for change in changes]
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    if files.keys() != after.keys() or {
        name
        for name, path in files.items()
        if path.read_bytes() != after[name].read_bytes()
    } != {RULES}:
        raise ReviewRequired('输出文件集变化，或写入溢出 rules.csv')
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
        (
            'changes.json',
            dict(
                baseline=str(baseline),
                stock=str(stock),
                writes=[asdict(c) for c in changes],
            ),
        ),
    ):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), len(ledger) + len(delta)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, type=Path)
    p.add_argument('--stock', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    try:
        delta, total = write_layer(args.baseline, args.stock, args.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        p.error(str(error))
    print(f'仅写入 rules.csv $text：{delta} 条；合并台账：{total:,} 条')


if __name__ == '__main__':
    main()

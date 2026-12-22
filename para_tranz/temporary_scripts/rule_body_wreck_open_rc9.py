"""Replay seven same-source RC9 ghost wreck opening bodies into a new TEMP layer.

The bundled-JRE probe confirms the native OpenInteractionDialog winners and
fallbacks in both versions. FireBest presents pickText after token substitution
and before running these scripts. This batch never advances an Explore branch.
"""

import argparse
import csv
import json
import re
import shutil
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir

from .rule_body_academy import COLUMNS, KEY
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, check_sources, read_ledger
from .rule_data_guards import check_options, check_rule_text, rule_rows
from .rule_options_display_rc9 import indexes
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

MANIFEST = Path(__file__).with_suffix('.tsv')
OPEN = 'OpenInteractionDialog'
SELECT = 'DialogOptionSelected'
KINDS = (
    'GS_ACADEMY',
    'GS_ADVENTURERS',
    'GS_AI_CORES',
    'GS_OPIS',
    'GS_PIRATES',
    'GS_TRI_TACHYON',
    'GS_ZGR_MERC',
)
TARGETS = {f'{kind}_open' for kind in KINDS}
GATE = '$tag:salvageable\n$gsType == {kind} score:1000\n!$explored'
TYPE_GATE = re.compile(r'^\s*\$gsType\s*(?:==|!=)\s*(GS_\w+)\b', re.M)
OPEN_SCRIPT = 'ShowDefaultVisual\nPrintWreckDescription'
EXPLORE_SCRIPT = '$explored = true\nUniqueEncounter setInteractedWith $gsType'
EXTRA_STATE = {
    'GS_ACADEMY': '\n$global.foundGAabyssExpedition = true',
    'GS_ZGR_MERC': '\n$global.foundZGRabyssMercs = true',
}
BOOM = 'GS_ADVENTURERS_cont1SelBoom'
BOOM_SCRIPT = EXPLORE_SCRIPT + '\nRemoveCommodity crew 1\nPlaySound hit_heavy'
FALLBACKS = {
    'defaultOpenDialog': (
        '',
        'ShowDefaultVisual\nPrintDescription 3\nSetShortcut defaultLeave "ESCAPE"',
        'defaultLeave:Leave',
    ),
    'sal_default': (
        '$tag:salvageable',
        'SalvageGenFromSeed\nFireBest ShowSalvageEntityDetails\n'
        'FireBest SalvageCheckHostile',
        '',
    ),
}


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    approvals: list[Approval] = []
    seen: set[str] = set()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('残骸正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('残骸正文白名单列数不符')
            key, en_json, zh_json = row
            match = KEY.fullmatch(key)
            en, zh = json.loads(en_json), json.loads(zh_json)
            if (
                match is None
                or match[1] not in TARGETS
                or match[1] in seen
                or not all(isinstance(s, str) and s.strip() for s in (en, zh))
                or en == zh
                or len(en.splitlines()) != 1
                or len(zh.splitlines()) != 1
                or check_rule_text(en, zh)
            ):
                raise ReviewRequired(f'{key}：残骸正文键、译文或控制标记不符')
            seen.add(match[1])
            approvals.append(Approval(key, match[1], en, zh))
    if seen != TARGETS:
        raise ReviewRequired('白名单须恰含 7 条残骸首次接近正文')
    return approvals


def check_row(
    rows: Rows, rid: str, trigger: str, conditions: str, script: str, options: str
) -> None:
    row = rows.get(rid, {})
    if (row.get('trigger'), row.get('conditions'), row.get('script')) != (
        trigger,
        conditions,
        script,
    ) or check_options(options, row['options']):
        raise ReviewRequired(f'{rid}：触发、条件、脚本或选项动作漂移')


def check_controls(rows: Rows) -> list[tuple[str, str]]:
    # The two stock versions have the same seven typed entries and eight direct
    # Explore receivers. Labels may already have been translated in the overlay.
    idx = indexes(rows)
    bucket = [(rid, rows[rid]['conditions']) for rid in idx['buckets'].get(OPEN, [])]
    typed: dict[str, list[str]] = {}
    for rid, conditions in bucket:
        for kind in dict.fromkeys(TYPE_GATE.findall(conditions)):
            typed.setdefault(kind, []).append(rid)
    for kind in KINDS:
        rid, action = f'{kind}_open', f'{kind}_cont1'
        check_row(
            rows,
            rid,
            OPEN,
            GATE.format(kind=kind),
            OPEN_SCRIPT,
            f'{action}:Explore\ndefaultLeave:Leave',
        )
        receiver, predicate = f'{action}Sel', f'$option == {action}'
        expected = [receiver]
        check_row(
            rows,
            receiver,
            SELECT,
            predicate,
            EXPLORE_SCRIPT + EXTRA_STATE.get(kind, ''),
            f'{kind}_cont2:Continue',
        )
        if kind == 'GS_ADVENTURERS':
            expected.append(BOOM)
            check_row(
                rows,
                BOOM,
                SELECT,
                predicate + '\nRollProbability 0.5',
                BOOM_SCRIPT,
                f'{kind}_contBoom:Continue',
            )
        if (
            typed.get(kind) != [rid]
            or idx['publishers'].get(action) != [rid]
            or any(idx[k].get(action) != expected for k in ('routes', 'prefix_routes'))
        ):
            raise ReviewRequired(f'{rid}：唯一入口、Explore 发布者或后继派发漂移')
    for rid, (conditions, script, options) in FALLBACKS.items():
        check_row(rows, rid, OPEN, conditions, script, options)
    return bucket


def patch_rules(
    stock: str,
    current: str,
    old: Rows,
    donor: Rows,
    approvals: list[Approval],
    receipts: set[str],
) -> tuple[str, list[Change], int]:
    original, overlay = map(rule_rows, (stock, current))
    check_sources(original, old, donor, approvals)
    check_controls(old)
    if check_controls(original) != check_controls(overlay):
        raise ReviewRequired(f'{OPEN}：RC9 原版与合并层的选择桶成员、顺序或条件漂移')
    # apply_batch validates all parsed fields and exact byte reversal.
    patched, changes, already = apply_batch(current, stock, approvals, column='text')
    if set(already) != (receipts & {a.key for a in approvals}) or (already and changes):
        raise ReviewRequired('残骸正文只应用了部分条目，或正文与回执不符')
    return patched, changes, len(already)


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, stock.parent, ROOT))
    ):
        raise ReviewRequired('输出须是仓库和输入目录之外的全新 TEMP 目录')
    approvals = read_approvals()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, set())
    targets = {a.key for a in approvals}
    if any(
        path == RULES and key in targets and loader != 'csv'
        for loader, path, key, _ in ledger
    ):
        raise ReviewRequired('残骸正文回执类型不符')
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    patched, changes, already = patch_rules(
        read_rules_file(stock),
        read_rules_file(tree / RULES),
        old,
        donor,
        approvals,
        {key for loader, path, key, _ in ledger if (loader, path) == ('csv', RULES)},
    )
    output.mkdir(parents=True, exist_ok=False)
    target = output / 'overlay'
    shutil.copytree(tree, target)
    if changes:
        (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    if files.keys() != after.keys() or {
        name
        for name, path in files.items()
        if path.read_bytes() != after[name].read_bytes()
    } != ({RULES} if changes else set()):
        raise ReviewRequired('输出文件集变化或写入溢出 rules.csv')
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    for name, data in (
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
            json.dumps(data, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), already, len(ledger) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    args = parser.parse_args()
    try:
        written, already, total = replay(args.baseline, args.stock, args.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        parser.error(str(error))
    print(
        f'仅写入 rules.csv $text：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )


if __name__ == '__main__':
    main()

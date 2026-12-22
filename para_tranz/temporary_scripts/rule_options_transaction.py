"""Replay ten RC9 transaction option cells, or only the Aristo freighter cell.

Run from the repo root with python -B -X utf8 -m
para_tranz.temporary_scripts.rule_options_transaction --baseline ... --stock ...
--output ... (a new directory under TEMP). This batch changes only $options;
translated bodies in the input layer are allowed and preserved.
"""

import argparse
import csv
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import (
    OPTION_ID,
    check_options,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_option_manifest,
    read_rules_file,
    rules_file,
    write_batch,
)

MANIFEST = Path(__file__).with_name('rule_options_transaction_rc9.tsv')
FREIGHTER_MANIFEST = Path(__file__).with_name(
    'rule_options_transaction_freighter_rc9.tsv'
)
FREIGHTER_ID = 'hmdfLookAtFreighterAristo'
WITNESSES = Path(__file__).with_name('rule_options_transaction_rc9.json')
TARGETS = frozenset(
    {
        'gaDataMissionTextBasicOrPirates',
        'pwiOpenComm',
        'ttwiOpenComm',
        'gaRRMissionTextPirate3',
        'gaRRMissionTextChurch3',
        'hmdfOfferTextContactAristo',
        'lptOfferTextBarPoor',
        'dhiOfferTextBar',
        'dhiOfferTextBarPirate',
        'fwtOpenCommGenericAggroNoPay',
    }
)
HOLDS = frozenset({'lptOfferTextBarRich'})
DIRECT_OPTION = re.compile(r'^\s*\$option\s*==\s*([A-Za-z0-9_]+)(?:\s|$)')


@dataclass(frozen=True)
class Witness:
    trigger: str
    conditions: str
    script: str
    selectors: list[str]


@dataclass(frozen=True)
class Proof:
    direct: dict[str, list[str]]
    hooks: dict[str, list[str]]
    controls: dict[str, Witness]
    held_options: dict[str, str]


def read_proof(path: Path = WITNESSES) -> Proof:
    data = json.loads(path.read_text(encoding='utf-8'))
    controls = {rid: Witness(*row) for rid, row in data['controls'].items()}
    held = {rid: entry['source_options'] for rid, entry in data['holds'].items()}
    routed = {
        rid
        for bucket in ('direct', 'hooks')
        for ids in data[bucket].values()
        for rid in ids
    }
    if (
        held.keys() != HOLDS
        or (TARGETS | HOLDS | routed | {FREIGHTER_ID}) - controls.keys()
    ):
        raise ReviewRequired('交易选项证据缺少目标、暂挂项或关键规则')
    return Proof(data['direct'], data['hooks'], controls, held)


def option_selectors(cell: str) -> list[str]:
    # Preserve exact ID, explicit priority if present, and option order.
    return [line.rsplit(':', 1)[0] for line in cell.split('\n') if line]


def read_transaction_manifest(path: Path = MANIFEST, *, proof: Proof) -> list[Approval]:
    approvals = read_option_manifest(path)
    if {a.rule_id for a in approvals} != TARGETS:
        raise ReviewRequired('交易选项清单须恰含已批准的 10 个规则 ID')
    count = 0
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        if any(
            cell.splitlines() != cell.split('\n') for cell in (a.source, a.translation)
        ):
            raise ReviewRequired(f'{a.key}：清单仅支持 LF 选项分隔符')
        selectors = option_selectors(a.source)
        if (
            selectors != proof.controls[a.rule_id].selectors
            or any(
                not OPTION_ID.fullmatch(selector) or selector not in proof.direct
                for selector in selectors
            )
            or len(set(selectors)) != len(selectors)
        ):
            raise ReviewRequired(f'{a.key}：选项 ID、优先级或顺序偏离已核查路径')
        for old, new in zip(
            a.source.split('\n'), a.translation.split('\n'), strict=True
        ):
            source, target = old.partition(':')[2], new.partition(':')[2]
            if source == target or any(
                label != label.strip() for label in (source, target)
            ):
                raise ReviewRequired(f'{a.key}：标签未翻译或边缘空白发生变化')
        count += len(selectors)
    if count != 21:
        raise ReviewRequired('交易选项清单须恰含 21 个显示标签')
    return approvals


def read_freighter_approval(path: Path = FREIGHTER_MANIFEST) -> Approval:
    approvals = read_option_manifest(path)
    if len(approvals) != 1 or approvals[0].rule_id != FREIGHTER_ID:
        raise ReviewRequired('货船增量须恰含已核准的 #63 选项')
    approval = approvals[0]
    if (
        check_options(approval.source, approval.translation)
        or option_selectors(approval.source) != ['contact_accept', 'contact_decline']
        or any(
            cell.splitlines() != cell.split('\n')
            for cell in (approval.source, approval.translation)
        )
        or any(
            old == new
            for old, new in zip(
                approval.source.split('\n'),
                approval.translation.split('\n'),
                strict=True,
            )
        )
    ):
        raise ReviewRequired(f'{approval.key}：批准的动作、换行或占位符结构不符')
    return approval


def freighter_proof(proof: Proof) -> Proof:
    direct = {
        action: proof.direct[action]
        for action in ('hmdf_start', 'hmdf_look', 'contact_accept', 'contact_decline')
    }
    hooks = {
        trigger: proof.hooks[trigger]
        for trigger in (
            'ContactPrintAcceptText',
            'ContactPrintDeclineText',
            'ContactPostAccept',
        )
    }
    ids = {
        rid for routes in (direct, hooks) for group in routes.values() for rid in group
    }
    return Proof(
        direct,
        hooks,
        {rid: proof.controls[rid] for rid in ids | HOLDS},
        proof.held_options,
    )


def verify_transaction_routes(
    stock: str, baseline: str, proof: Proof, *, freighter: Approval
) -> None:
    for name, raw, allowed_freighter in (
        ('RC9 原版', stock, {freighter.source}),
        ('输入合并层', baseline, {freighter.source, freighter.translation}),
    ):
        rows = rule_rows(raw)
        direct: dict[str, list[str]] = {action: [] for action in proof.direct}
        hooks: dict[str, list[str]] = {trigger: [] for trigger in proof.hooks}
        for rid, row in rows.items():
            trigger = row['trigger']
            if trigger == 'DialogOptionSelected':
                actions = {
                    m[1]
                    for line in row['conditions'].split('\n')
                    if (m := DIRECT_OPTION.match(line)) and m[1] in direct
                }
                for action in actions:
                    direct[action].append(rid)
            if trigger in hooks:
                hooks[trigger].append(rid)
        for actual, expected in ((direct, proof.direct), (hooks, proof.hooks)):
            for route, ids in expected.items():
                if actual[route] != ids:
                    raise ReviewRequired(f'{name} {route}：派发候选或顺序变化')
        for rid, w in proof.controls.items():
            row = rows.get(rid)
            if (
                row is None
                or (row['trigger'], row['conditions'], row['script'])
                != (w.trigger, w.conditions, w.script)
                or option_selectors(row['options']) != w.selectors
            ):
                raise ReviewRequired(f'{name} {rid}：关键条件、脚本或后继选项变化')
        for rid, expected in proof.held_options.items():
            if rows[rid]['options'] != expected:
                raise ReviewRequired(f'{name} {rid}：暂挂选项已变化，需先复核')
        if rows[freighter.rule_id]['options'] not in allowed_freighter:
            raise ReviewRequired(f'{name} {freighter.key}：不符原版或精确批准译文')


def freighter_ledger(
    baseline: Path, approval: Approval, *, already: bool
) -> list[list[str]]:
    raw: object = json.loads(
        (baseline / 'verified-mapped.json').read_text(encoding='utf-8')
    )
    if not isinstance(raw, list):
        raise ReviewRequired('合并层台账不是清单')
    seen = set()
    receipt = ['csv', RULES, approval.key, 'verified_write']
    for item in raw:
        if (
            not isinstance(item, list)
            or len(item) != 4
            or not all(isinstance(value, str) for value in item)
        ):
            raise ReviewRequired('合并层台账行格式不符')
        key = (item[1], item[2])
        if key in seen:
            raise ReviewRequired(f'合并层台账键重复：{key}')
        seen.add(key)
        if key == (RULES, approval.key) and item != receipt:
            raise ReviewRequired(f'{approval.key}：台账状态不是 verified_write')
    if ((RULES, approval.key) in seen) != already:
        raise ReviewRequired(f'{approval.key}：输入台账与实际选项不符')
    ledger = cast('list[list[str]]', raw)
    return ledger if already else [*ledger, receipt]


def write_transaction_batch(
    baseline: Path,
    stock: Path,
    output: Path,
    *,
    freighter_only: bool = False,
    merge_layer: bool = False,
) -> tuple[int, int]:
    proof = read_proof()
    freighter = read_freighter_approval()
    if freighter_only:
        proof = freighter_proof(proof)
        approvals = [freighter]
    else:
        approvals = read_transaction_manifest(proof=proof)
    base_file = rules_file(baseline).resolve()
    base_raw = read_rules_file(base_file)
    verify_transaction_routes(
        read_rules_file(stock), base_raw, proof, freighter=freighter
    )
    if not merge_layer:
        return write_batch(base_file, stock, output, approvals=approvals)

    baseline, output = baseline.resolve(), output.resolve()
    if not freighter_only or not baseline.is_dir() or output.is_relative_to(baseline):
        raise ReviewRequired('完整层仅支持 #63；须指定已核对的输入层和独立输出目录')
    ledger = freighter_ledger(
        baseline,
        freighter,
        already=rule_rows(base_raw)[FREIGHTER_ID]['options'] == freighter.translation,
    )
    counts = write_batch(base_file, stock, output, approvals=approvals)

    def ignore_patched(directory: str, _names: list[str]) -> list[str]:
        return (
            ['rules.csv']
            if Path(directory) == baseline / 'overlay' / Path(RULES).parent
            else []
        )

    shutil.copytree(
        baseline / 'overlay',
        output / 'overlay',
        dirs_exist_ok=True,
        ignore=ignore_patched,
    )
    (output / 'verified-mapped.json').write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    return counts


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument('--baseline', required=True, type=Path, help='输入层或 rules.csv')
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    cli.add_argument(
        '--freighter-only', action='store_true', help='只写 #63 的两个标签'
    )
    cli.add_argument(
        '--merge-layer',
        action='store_true',
        help='复制输入 overlay 并追加累计台账；仅用于 --freighter-only',
    )
    args = cli.parse_args()
    try:
        written, already = write_transaction_batch(
            args.baseline,
            args.stock,
            args.output,
            freighter_only=args.freighter_only,
            merge_layer=args.merge_layer,
        )
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条')
    print(args.output.resolve() / 'overlay' / RULES)


if __name__ == '__main__':
    main()

"""Replay ten reviewed changed-source RC9 option cells into a new TEMP layer."""

import argparse
import csv
import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import (
    PRIORITY,
    check_options,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    read_option_manifest,
    read_rules_file,
)
from para_tranz.temporary_scripts.rule_options_same_source import (
    Batch,
    verify_controls,
    write_layer,
)
from para_tranz.temporary_scripts.rule_options_transaction import (
    Witness,
    freighter_ledger,
    option_selectors,
    read_freighter_approval,
)

MANIFEST = Path(__file__).with_name('rule_options_changed_source_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_options_changed_source_rc9.json')
BASE_SIZE = 13_421
BASE_RULES = {'options': 5_144, 'text': 3_062, 'script': 127}
# Only the RC9 publisher gets a write receipt. The old anchor stays empty.
MOVED = {
    'stellarMirrorOpenDialog': (
        'stellarMirrorLeaveOpt',
        'StellarMirrorOptions',
        'stellarMirrorLeave',
    ),
    'stellarShadeDialog': (
        'stellarShadeLeaveOpt',
        'StellarShadeOptions',
        'stellarShadeLeave',
    ),
}
TARGETS = {
    'gaFCFikenhildBotherVIPoptA1',
    'gaFCFikenhildBotherVIPoptA2',
    'gaFCFikenhildAdonyaB2',
    'LCP_notEnoughLieSel2',
    'gaDHOvisitElekAltAskHubOptA',
    'ZGRfirstVisitIntro3',
    'raoWarHero',
    'PKHackStoryOptOmega2b',
} | {dst for dst, _, _ in MOVED.values()}
# The serious ZGR option continues into the office and offers sit/stand.
# Witness these paths and the separate sarcasm state write, never translate them here.
ZGR_TAIL = {'ZGR_firstVisitIntro5', 'ZGR_firstVisitIntro6', 'ZGR_firstVisitIntro6stand'}


@dataclass(frozen=True)
class ChangedSourceBatch:
    batch: Batch
    buckets: dict[str, list[str]]


def read_batch(
    manifest: Path = MANIFEST, witness: Path = WITNESS
) -> ChangedSourceBatch:
    approvals = read_option_manifest(manifest)
    data = json.loads(witness.read_text(encoding='utf-8'))
    controls = {rid: Witness(*r) for rid, r in data['controls'].items()}
    routes, buckets, held = data['routes'], data['buckets'], data['held']
    if (
        {a.rule_id for a in approvals} != TARGETS
        or held.keys() != {'lptOfferTextBarRich'}
        or buckets.keys()
        != {
            'StellarMirrorOptions',
            'StellarShadeOptions',
            'PKHackStoryOptions',
            'FireAllIntercept',
        }
        or (
            TARGETS
            | MOVED.keys()
            | {rid for group in (*routes.values(), *buckets.values()) for rid in group}
        )
        - controls.keys()
        or not all(len(ids) == 1 for ids in routes.values())
        or any(
            buckets[trigger] != [dst] or routes.get(action) != [action]
            for dst, trigger, action in MOVED.values()
        )
    ):
        raise ReviewRequired('改词选项白名单、派发证据或迁位目标不符')
    actions = set()
    count = 0
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        selectors = option_selectors(a.source)
        if (
            selectors != controls[a.rule_id].selectors
            or (a.rule_id == 'raoWarHero' and selectors != ['5:rao_warHero1'])
            or any(s.splitlines() != s.split('\n') for s in (a.source, a.translation))
            or len(selectors) != len(a.source.split('\n'))
            or a.source == a.translation
        ):
            raise ReviewRequired(f'{a.key}：动作、优先级、顺序或选项分隔异常')
        for old, new in zip(
            a.source.split('\n'), a.translation.split('\n'), strict=True
        ):
            src, dst = (line.rsplit(':', 1)[1] for line in (old, new))
            # The RC9 parser normalizes smart quotes to ASCII.
            if (
                src != src.strip()
                or dst != dst.strip()
                or src.count('"') != dst.count('"')
                or set('‘’“”') & set(dst)
            ):
                raise ReviewRequired(f'{a.key}：选项引号或边缘空白不符')
        actions.update(s.rsplit(':', 1)[-1] for s in selectors)
        count += len(selectors)
    if count != 11 or actions | ZGR_TAIL != routes.keys():
        raise ReviewRequired('应恰写 11 个标签，ZGR 后继只作证据')
    return ChangedSourceBatch(Batch(approvals, controls, routes, held), buckets)


def published_actions(cell: str) -> Iterable[str]:
    for line in cell.split('\n'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split(':', 2)
        if len(parts) >= 2:
            yield (
                parts[1].strip()
                if PRIORITY.fullmatch(parts[0].strip())
                else parts[0].strip()
            )


def verify_routes(
    rows: dict[str, dict[str, str]], plan: ChangedSourceBatch, *, stock: bool
) -> None:
    verify_controls(rows, plan.batch, stock=stock)
    for trigger, expected in plan.buckets.items():
        if [rid for rid, row in rows.items() if row['trigger'] == trigger] != expected:
            raise ReviewRequired(f'{trigger}：触发桶成员或顺序变化')
    for src, (dst, _, action) in MOVED.items():
        publishers = [
            rid
            for rid, row in rows.items()
            if action in published_actions(row['options'])
        ]
        if rows[src]['options'] or publishers != [dst]:
            raise ReviewRequired(f'{src}：迁位动作须由 {dst} 独占发布')


def verify_no_old_receipts(ledger: list[list[str]]) -> None:
    old_keys = {f'rules.csv#{rid}$options' for rid in MOVED}
    if any(path == RULES and key in old_keys for _, path, key, _ in ledger):
        raise ReviewRequired('迁位旧锚已有写入回执；拒绝源/目标双写')


def replay_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    plan = read_batch()
    verify_routes(rule_rows(read_rules_file(stock)), plan, stock=True)
    verify_routes(
        rule_rows(read_rules_file(baseline / 'overlay' / RULES)), plan, stock=False
    )
    verify_no_old_receipts(
        freighter_ledger(baseline, read_freighter_approval(), already=True)
    )
    return write_layer(
        baseline, stock, output, plan.batch, base_size=BASE_SIZE, base_rules=BASE_RULES
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整 13,421 层或本批产物'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument(
        '--output', required=True, type=Path, help='新的独立 TEMP 输出目录'
    )
    args = cli.parse_args()
    try:
        written, already, total = replay_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )
    print(args.output.resolve())


if __name__ == '__main__':
    main()

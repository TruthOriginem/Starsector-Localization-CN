"""Replay the RC9 Cavin first-identification and Jangala shrine dialogue labels."""

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import check_options, rule_rows
from para_tranz.temporary_scripts.rule_options_changed_source import published_actions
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

MANIFEST = Path(__file__).with_name('rule_options_cavin_jangala_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_options_cavin_jangala_rc9.json')
BASE_SIZE = 13_558
BASE_RULES = {'options': 5_163, 'text': 3_127, 'script': 180}
OLD_CAVIN = 'gaFCCavinInterruptOptions1'
CAVIN_FIRST = 'gaFCCavinInterruptOptions1a'
CAVIN_KNOWN = 'gaFCCavinInterruptOptions1b'
CAVIN_BUCKET = 'GAFCCavinInterruptOptions'
CAVIN_ACTION = 'gaFC_fikenhildSiyavongInterruptA'
JANGALA = 'lppJangalaattendantVisit'
TARGETS = {
    CAVIN_FIRST: [f'10:{CAVIN_ACTION}'],
    JANGALA: [
        'lpp_jangalaVisitShrine',
        'lpp_jangalaattendantVisitOutside',
        'lpp_jangalaShrineLeaveNoHook',
    ],
}
TAIL = {
    'gaFC_fikenhildSiyavongInterruptEnd',
    'lpp_jangalaattendantOutsideChoice',
    'lpp_jangalaattendantVisitOutsideC2',
}


@dataclass(frozen=True)
class CavinJangalaBatch:
    batch: Batch
    cavin_bucket: list[str]
    cavin_known_options: str


def read_batch(manifest: Path = MANIFEST, witness: Path = WITNESS) -> CavinJangalaBatch:
    approvals = read_option_manifest(manifest)
    data = json.loads(witness.read_text(encoding='utf-8'))
    controls = {rid: Witness(*row) for rid, row in data['controls'].items()}
    routes, bucket = data['routes'], data['cavin_bucket']
    if (
        {a.rule_id for a in approvals} != TARGETS.keys()
        or routes.keys() != TAIL | {CAVIN_ACTION} | set(TARGETS[JANGALA])
        or any(
            not group or not set(group) <= controls.keys() for group in routes.values()
        )
        or bucket
        != [
            CAVIN_FIRST,
            CAVIN_KNOWN,
            'gaFCCavinInterruptOptions2',
            'gaFCCavinInterruptOptions3',
        ]
        or not TARGETS.keys() | {CAVIN_KNOWN} <= controls.keys()
    ):
        raise ReviewRequired('Cavin/Jangala 白名单或派发见证不符')
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        expected = TARGETS[a.rule_id]
        if (
            option_selectors(a.source) != expected
            or controls[a.rule_id].selectors != expected
            or any(
                cell.splitlines() != cell.split('\n')
                for cell in (a.source, a.translation)
            )
            or any(
                old == new or old.count('"') != new.count('"')
                for old, new in zip(
                    a.source.split('\n'), a.translation.split('\n'), strict=True
                )
            )
        ):
            raise ReviewRequired(f'{a.key}：优先级、动作、顺序或引号异常')
    return CavinJangalaBatch(
        Batch(
            approvals,
            controls,
            routes,
            {'lptOfferTextBarRich': data['tartessus_options']},
        ),
        bucket,
        data['cavin_known_agent_options'],
    )


def verify_routes(
    rows: dict[str, dict[str, str]], plan: CavinJangalaBatch, *, stock: bool
) -> None:
    verify_controls(rows, plan.batch, stock=stock)
    if OLD_CAVIN in rows:
        raise ReviewRequired('Cavin 旧发布者不应在 RC9 中重新出现')
    if [
        rid for rid, row in rows.items() if row['trigger'] == CAVIN_BUCKET
    ] != plan.cavin_bucket:
        raise ReviewRequired('Cavin 触发桶成员或顺序变化')
    if rows[CAVIN_KNOWN]['options'] != plan.cavin_known_options:
        raise ReviewRequired('Cavin 已见特工分支另有台词，不属于本批')
    publishers = [
        rid
        for rid, row in rows.items()
        for action in published_actions(row['options'])
        if action == CAVIN_ACTION
    ]
    if publishers != [CAVIN_FIRST, CAVIN_KNOWN]:
        raise ReviewRequired('Cavin 动作的发布者或数量变化')
    if stock and 'before visiting the interior shrine' not in rows[JANGALA]['text']:
        raise ReviewRequired('Jangala 原版正文不再指向室内圣地')


def verify_no_old_receipt(ledger: list[list[str]]) -> None:
    if any(
        path == RULES and key == f'rules.csv#{OLD_CAVIN}$options'
        for _, path, key, _ in ledger
    ):
        raise ReviewRequired('Cavin 旧锚已有台账，拒绝重复记账')


def replay_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    plan = read_batch()
    verify_routes(rule_rows(read_rules_file(stock)), plan, stock=True)
    verify_routes(
        rule_rows(read_rules_file(baseline / 'overlay' / RULES)), plan, stock=False
    )
    ledger = freighter_ledger(baseline, read_freighter_approval(), already=True)
    verify_no_old_receipt(ledger)
    return write_layer(
        baseline,
        stock,
        output,
        plan.batch,
        base_size=BASE_SIZE,
        base_rules=BASE_RULES,
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整 13,558 层或本批产物'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument(
        '--output', required=True, type=Path, help='新的独立 TEMP 输出目录'
    )
    args = cli.parse_args()
    try:
        written, skipped, total = replay_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'已写入：{written}；已应用：{skipped}；合并台账：{total:,}')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

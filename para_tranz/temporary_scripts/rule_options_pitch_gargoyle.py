"""Replay the five RC9 ZGR pitch and Arroyo Gargoyle option labels."""

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import check_options, rule_rows
from para_tranz.temporary_scripts.rule_options_cavin_jangala import (
    MANIFEST as CAVIN_JANGALA_MANIFEST,
)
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

MANIFEST = Path(__file__).with_name('rule_options_pitch_gargoyle_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_options_pitch_gargoyle_rc9.json')
BASE_SIZE = 13_560
BASE_RULES = {'options': 5_165, 'text': 3_127, 'script': 180}
MOVED = {
    'ZGRstartPitch10z': ('ZGRstartPitch10mercs', 'ZGRstartPitch10mercsAnother'),
    'GAKARayanArroyo_GET_HACK_HARDWARE': ('GAKAarroyoGetHackHardware',),
    'GAKARayanArroyo_INSTALL_HACK': ('GAKAarroyoInstallHack',),
    'GAKARayanArroyo_expensesSel': ('GAKAarroyoGargoyleExpensesSel',),
}
EXPENSE_ACTION = 'gaKA_arroyoExpenses'
EXPENSE_PUBLISHERS = ('GAKAarroyoGetHackHardware', 'GAKAarroyoInstallHack')
TARGETS = {
    'ZGRstartPitch10mercs': 'zgr_makePitch11',
    'ZGRstartPitch10mercsAnother': 'zgr_makePitch11',
    'GAKAarroyoGetHackHardware': f'10:{EXPENSE_ACTION}',
    'GAKAarroyoInstallHack': f'10:{EXPENSE_ACTION}',
    'GAKAarroyoGargoyleExpensesSel': 'cutCommLinkNoText',
}
NONMERC = {'ZGRstartPitch10', 'ZGRstartPitch10another'}
HELD = {'lptOfferTextBarRich', 'ArroyoAskAboutZGR4noOMKI', 'ArroyoAskAboutZGR4found'}
ROUTES = {
    'zgr_makePitch9a',
    'zgr_makePitch9b',
    'zgr_makePitch10',
    'zgr_makePitch11',
    EXPENSE_ACTION,
    'cutCommLinkNoText',
}


@dataclass(frozen=True)
class PitchGargoyleBatch:
    batch: Batch
    stock_nonmerc: dict[str, str]
    layer_nonmerc: dict[str, str]


def read_batch(
    manifest: Path = MANIFEST, witness: Path = WITNESS
) -> PitchGargoyleBatch:
    approvals = read_option_manifest(manifest)
    data = json.loads(witness.read_text(encoding='utf-8'))
    controls = {rid: Witness(*row) for rid, row in data['controls'].items()}
    routes, held = data['routes'], data['held']
    stock_nonmerc, layer_nonmerc = data['stock_nonmerc'], data['layer_nonmerc']
    if (
        {a.rule_id for a in approvals} != TARGETS.keys()
        or routes.keys() != ROUTES
        or any(not ids or len(ids) != len(set(ids)) for ids in routes.values())
        or {rid for ids in routes.values() for rid in ids} | TARGETS.keys()
        != controls.keys()
        or held.keys() != HELD
        or stock_nonmerc.keys() != NONMERC
        or layer_nonmerc.keys() != NONMERC
        or NONMERC - controls.keys()
    ):
        raise ReviewRequired('ZGR/Arroyo 白名单或派发见证不符')
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        expected = [TARGETS[a.rule_id]]
        labels = [cell.rsplit(':', 1)[1] for cell in (a.source, a.translation)]
        if (
            option_selectors(a.source) != expected
            or controls[a.rule_id].selectors != expected
            or any(cell.splitlines() != [cell] for cell in (a.source, a.translation))
            or labels[0] == labels[1]
            or labels[0].count('"') != labels[1].count('"')
            or any(label != label.strip() for label in labels)
        ):
            raise ReviewRequired(f'{a.key}：动作、优先级、引号或标签变化不符')
    return PitchGargoyleBatch(
        Batch(approvals, controls, routes, held), stock_nonmerc, layer_nonmerc
    )


def verify_routes(
    rows: dict[str, dict[str, str]], plan: PitchGargoyleBatch, *, stock: bool
) -> None:
    verify_controls(rows, plan.batch, stock=stock)
    if MOVED.keys() & rows.keys():
        raise ReviewRequired('RC9 出现已迁位的旧发布规则')
    publishers = tuple(
        rid
        for rid, row in rows.items()
        for action in published_actions(row['options'])
        if action == EXPENSE_ACTION
    )
    if publishers != EXPENSE_PUBLISHERS:
        raise ReviewRequired('Gargoyle 费用选项的阶段发布者变化')
    nonmerc = plan.stock_nonmerc if stock else plan.layer_nonmerc
    if any(rows[rid]['options'] != cell for rid, cell in nonmerc.items()):
        raise ReviewRequired('ZGR 普通远征分支不在写集')


def verify_base(rows: dict[str, dict[str, str]], ledger: list[list[str]]) -> None:
    receipts = {item[2]: item for item in ledger if item[1] == RULES}
    if any(f'rules.csv#{rid}$options' in receipts for rid in MOVED):
        raise ReviewRequired('旧锚已在台账，不能与迁位目标重复记账')
    for a in read_option_manifest(CAVIN_JANGALA_MANIFEST):
        if (
            receipts.get(a.key) != ['csv', RULES, a.key, 'verified_write']
            or rows.get(a.rule_id, {}).get('options') != a.translation
        ):
            raise ReviewRequired(f'{a.key}：缺少 13,560 层的 Cavin/Jangala 写入或回执')


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    plan = read_batch()
    verify_routes(rule_rows(read_rules_file(stock)), plan, stock=True)
    rows = rule_rows(read_rules_file(baseline / 'overlay' / RULES))
    verify_routes(rows, plan, stock=False)
    ledger = freighter_ledger(baseline, read_freighter_approval(), already=True)
    verify_base(rows, ledger)
    return write_layer(
        baseline, stock, output, plan.batch, base_size=BASE_SIZE, base_rules=BASE_RULES
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整 13,560 或本批产物'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = cli.parse_args()
    try:
        written, already, total = replay(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )
    print(args.output.resolve())


if __name__ == '__main__':
    main()

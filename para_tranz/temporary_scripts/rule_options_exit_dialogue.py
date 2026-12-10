"""Replay twelve same-source exit and single-step dialogue option cells on RC9."""

import argparse
import csv
import json
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import check_options
from para_tranz.temporary_scripts.rule_options_first_batch import read_option_manifest
from para_tranz.temporary_scripts.rule_options_same_source import Batch, write_layer
from para_tranz.temporary_scripts.rule_options_transaction import (
    Witness,
    option_selectors,
)

MANIFEST = Path(__file__).with_name('rule_options_exit_dialogue_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_options_exit_dialogue_rc9.json')
BASE_SIZE = 13_365
BASE_RULES = {'options': 5_132, 'text': 3_018, 'script': 127}
# The bar raid has a separate Leave action after Continue; witness only.
TAIL = 'sdbr_end2'


def read_batch(manifest: Path = MANIFEST, witness: Path = WITNESS) -> Batch:
    approvals = read_option_manifest(manifest)
    data = json.loads(witness.read_text(encoding='utf-8'))
    publishers = {rid: Witness(*row) for rid, row in data['publishers'].items()}
    receivers = {rid: Witness(*row) for rid, row in data['receivers'].items()}
    routes, held = data['routes'], data['held']
    if (
        len(approvals) != 12
        or {a.rule_id for a in approvals} != publishers.keys()
        or publishers.keys() & receivers.keys()
        or {rid for ids in routes.values() for rid in ids} != receivers.keys()
        or len(receivers) != 11
        or len(routes) != 10
        or routes.get(TAIL) != ['sdBarRaidLeave']
        or not all(routes.values())
        or held.keys() != {'lptOfferTextBarRich'}
    ):
        raise ReviewRequired('退出与对话的白名单和固定派发证据不符')
    actions = set()
    count = 0
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        source, target = (cell.split('\n') for cell in (a.source, a.translation))
        selectors = option_selectors(a.source)
        if (
            selectors != publishers[a.rule_id].selectors
            or len(selectors) != len(source)
            or any(s.splitlines() != [s] for s in (*source, *target))
        ):
            raise ReviewRequired(f'{a.key}：动作、优先级或选项分隔变化')
        for old, new in zip(source, target, strict=True):
            original, translated = (line.rsplit(':', 1)[1] for line in (old, new))
            if (
                original == translated
                or original != original.strip()
                or translated != translated.strip()
                or original.count('"') != translated.count('"')
            ):
                raise ReviewRequired(f'{a.key}：标签未翻译，或空白、引号布局变化')
        actions.update(prefix.rsplit(':', 1)[-1] for prefix in selectors)
        count += len(selectors)
    if count != 13 or actions != routes.keys() - {TAIL}:
        raise ReviewRequired('应恰有 13 个标签；不能将后置 Leave 计作写入')
    return Batch(approvals, publishers | receivers, routes, held)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整 13,365 层或本批产物'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = cli.parse_args()
    try:
        written, already, total = write_layer(
            args.baseline,
            args.stock,
            args.output,
            read_batch(),
            base_size=BASE_SIZE,
            base_rules=BASE_RULES,
        )
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )
    print(args.output.resolve())


if __name__ == '__main__':
    main()

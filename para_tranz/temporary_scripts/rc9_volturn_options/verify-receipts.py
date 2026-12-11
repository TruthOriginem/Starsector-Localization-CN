"""Verify historical 2,039 firstpass writes, prior receipts, #10036, and #13089."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import require
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

HERE = Path(__file__).resolve().parent
EXPECTED_ADDED = [
    ['csv', RULES, 'rules.csv#lppVolturnShrineOption$options', 'verified_write'],
    ['csv', RULES, 'rules.csv#lppVolturnShrineOptionAgain$options', 'verified_write'],
]


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def main() -> None:
    anchors = _read_json(HERE / 'anchors.json')
    layer = Path(anchors['layer'])
    candidate = HERE / 'candidate'
    base_rows = rule_rows(read_rules_file(layer / 'overlay' / RULES))
    cand_rows = rule_rows(read_rules_file(candidate / 'overlay' / RULES))
    writes = _read_json(layer / 'changes.json')['writes']
    require(len(writes) == len({x['key'] for x in writes}) == 2039, '首遍写入条数异常')
    for write in writes:
        value = next(csv.reader(io.StringIO(write['after'], newline=''), strict=True))
        require(len(value) == 1, '首遍写入格式异常')
        expected = value[0].replace('\r\n', '\n').replace('\r', '\n')
        require(
            base_rows[write['id']][write['field']]
            == cand_rows[write['id']][write['field']]
            == expected,
            f'首遍写入发生漂移：{write["key"]}',
        )
    old_receipts = _read_json(layer / 'verified-mapped.json')
    new_receipts = _read_json(candidate / 'verified-mapped.json')
    require(
        len({tuple(x[:3]) for x in old_receipts}) == len(old_receipts)
        and len(new_receipts) == len(old_receipts) + 2
        and new_receipts[:-2] == old_receipts
        and new_receipts[-2:] == EXPECTED_ADDED,
        '回执仅允许新增 Volturn #1736/#1737 两键',
    )
    before = _read_json(Path(anchors['audit']) / 'mapped-dispositions.json')
    after = _read_json(HERE / 'audit-simulated/mapped-dispositions.json')
    require(
        before[10036] == after[10036]
        and before[10036]['resolution']['status'] == 'verified_write',
        '#10036 处置状态发生变化',
    )
    require(before[13089] == after[13089], '#13089 处置状态发生变化')
    summary = _read_json(HERE / 'audit-simulated/summary.json')
    require(
        summary['total'] == 17847 and summary['write_receipts'] == len(new_receipts),
        f'对账总计或回执数异常：{summary}',
    )
    if not anchors.get('explicit_baseline'):
        require(
            before[13089]['key'] == 'rules.csv#gaDHOvisitElekIntroz$options'
            and before[13089]['resolution']
            == {
                'status': 'verified_write',
                'target': [
                    'csv',
                    RULES,
                    'rules.csv#gaDHOvisitElekIntroArrayFirst$options',
                ],
                'additional_targets': [],
            },
            f'#13089 Elek 迁位账目异常：{before[13089]}',
        )
        require(
            len(old_receipts) == 16324
            and summary['write_receipts'] == 16326
            and summary['dispositions']
            == {
                'verified_write': 16322,
                'pending': 1491,
                'not_loaded': 24,
                'covered_alias': 9,
                'retain_rc9': 1,
            }
            and summary['pending_inventory_status']
            == {
                'review_rule_action_or_markup': 454,
                'same_key_same_source_candidate': 662,
                'changed_source': 323,
                'missing_key': 52,
            },
            f'Elek 基线对账计数异常：{summary}',
        )
    print(
        f'PASS 2039 historical writes, {len(old_receipts)} prior receipts preserved; '
        f'#10036 unchanged {before[10036]["key"]}; '
        f'#13089 unchanged {before[13089]["key"]}'
    )


if __name__ == '__main__':
    main()

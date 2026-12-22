"""Regression of the scoped Academy replay, with the full dispatch census."""

import csv
import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from para_tranz.temporary_scripts.rule_body_academy import (
    BASE_RULES,
    BASE_SIZE,
    BATCH_SIZE,
    BORNANEW_TRIGGER,
    BUCKET_SIZE,
    FIELDS,
    LOAN,
    PREFIX_COUNT,
    RULES,
    TRANSACTION,
    ReviewRequired,
    apply_academy,
    merge_ledger,
    predicates,
    read_approvals,
    read_witness,
    verify_routes,
    write_academy_batch,
)
from para_tranz.temporary_scripts.rule_options_first_batch import read_option_manifest
from para_tranz.temporary_scripts.rule_relationship_body_batch import (
    read_approvals as read_relationship_approvals,
)

COLS = ('id', *FIELDS, 'text', 'notes')
SENTINEL = Path('data/previous.csv')
SENTINEL_BYTES = b'name,text\r\nold,\x80\r\n'


def csv_text(rows: dict[str, dict[str, str]]) -> str:
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    writer.writerow(COLS)
    writer.writerow(['# keep comment', '', '', '', '', '', '\udc92'])
    for rid, row in rows.items():
        writer.writerow(
            [rid, *(row.get(f, '').replace('\n', '\r\n') for f in COLS[1:])]
        )
    return stream.getvalue()


class AcademyBodiesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = read_approvals()
        self.proof = read_witness()
        witnesses = (
            self.proof['producers'] | self.proof['leaves'] | self.proof['ambient']
        )
        self.stock = {
            rid: dict(zip(FIELDS, values, strict=True), text='Original follow-up')
            for rid, values in witnesses.items()
        }
        self.stock.update(
            {
                rid: dict.fromkeys(COLS[1:], '')
                | {'trigger': BORNANEW_TRIGGER, 'conditions': f'$option == {spelling}'}
                for rid, (spelling, _) in self.proof['native_gate_exceptions'].items()
            }
        )
        for a in self.approvals:
            gate, dst = self.proof['entries'][a.rule_id]
            self.stock[a.rule_id] = {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'$option == {gate}',
                'script': f'$option = {dst} 0\nFireBest {BORNANEW_TRIGGER}',
                'text': a.source,
                'options': '',
            }
        existing = sum(r['trigger'] == BORNANEW_TRIGGER for r in self.stock.values())
        prefix_count = sum(
            next(
                (i for i, line in enumerate(lines) if line.startswith('$option == ')),
                len(lines),
            )
            for row in self.stock.values()
            if row['trigger'] == BORNANEW_TRIGGER
            for lines in [predicates(row)]
        )
        for i in range(BUCKET_SIZE - existing):
            precondition = '$local.fixture\n' if i < PREFIX_COUNT - prefix_count else ''
            self.stock[f'filler{i}'] = dict.fromkeys(COLS[1:], '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'{precondition}$option == filler_{i}',
            }
        self.base = deepcopy(self.stock)
        self.base['GAFCSiyavongStonewall1']['options'] = (
            'cutCommLinkNoText:切断通讯链接'
        )
        self.zh = deepcopy(self.stock)
        for a in self.approvals:
            self.zh[a.rule_id]['text'] = a.translation

        prior = [*read_relationship_approvals(), *read_option_manifest(TRANSACTION)]
        self.ledger = [['csv', RULES, a.key, 'verified_write'] for a in prior]
        for field, count in BASE_RULES.items():
            remaining = count - sum(a.key.endswith(f'${field}') for a in prior)
            self.ledger.extend(
                ['csv', RULES, f'rules.csv#fixture{i}${field}', 'verified_write']
                for i in range(remaining)
            )
        self.ledger.extend(
            ['csv', SENTINEL.as_posix(), f'previous.csv#{i}$text', 'verified_write']
            for i in range(BASE_SIZE - len(self.ledger))
        )

    def test_replay_preserves_csv_bytes_overlay_and_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base, old, zh, output = (root / n for n in ('base', 'old', 'zh', 'out'))
            stock = root / 'stock' / 'rules.csv'
            rules = base / 'overlay' / RULES
            for path, rows in (
                (rules, self.base),
                (stock, self.stock),
                (old / RULES, self.stock),
                (zh / RULES, self.zh),
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(csv_text(rows).encode('utf-8', 'surrogateescape'))
            (base / 'verified-mapped.json').write_text(
                json.dumps(self.ledger), encoding='utf-8'
            )
            (base / 'overlay' / SENTINEL).write_bytes(SENTINEL_BYTES)
            before = rules.read_bytes()
            self.assertEqual(
                write_academy_batch(base, stock, output, original=old, localized=zh),
                (BATCH_SIZE, BASE_SIZE + BATCH_SIZE),
            )
            expected = self.base | {
                a.rule_id: dict(self.base[a.rule_id], text=a.translation)
                for a in self.approvals
            }
            self.assertEqual(
                (output / 'overlay' / RULES).read_bytes(),
                csv_text(expected).encode('utf-8', 'surrogateescape'),
            )
            self.assertEqual(rules.read_bytes(), before)
            self.assertEqual(
                (output / 'overlay' / SENTINEL).read_bytes(), SENTINEL_BYTES
            )
            delta = [['csv', RULES, a.key, 'verified_write'] for a in self.approvals]
            for name, expected_ledger in (
                ('result.json', delta),
                ('verified-mapped.json', self.ledger + delta),
            ):
                self.assertEqual(
                    json.loads((output / name).read_text(encoding='utf-8')),
                    expected_ledger,
                )

    def test_unrelated_bucket_condition_or_order_drift_fails(self) -> None:
        rid = 'filler0'
        for base in (
            self.base | {rid: self.base[rid] | {'conditions': '$option == unused'}},
            {rid: self.base[rid]} | self.base,
        ):
            with (
                self.subTest(first=next(iter(base))),
                self.assertRaisesRegex(
                    ReviewRequired, '完整 DialogOptionSelected 桶不匹配'
                ),
            ):
                verify_routes(self.stock, base, self.approvals, self.proof)

    def test_synchronized_edits_cannot_bypass_route_guards(self) -> None:
        rid = self.approvals[0].rule_id
        gate, dest = self.proof['entries'][rid]
        leaf = next(iter(self.proof['leaves']))
        for rule, edit, error in (
            (
                rid,
                {'script': f'$entity.option = {dest} 0\nFireBest {BORNANEW_TRIGGER}'},
                '本地派发漂移',
            ),
            ('filler100', {'conditions': f'$option == {gate}'}, '未知候选'),
            ('filler100', {'conditions': f'$option == {dest}'}, '未知候选'),
            (
                'filler0',
                {
                    'conditions': 'CallEvent $global.unknown isReady\n'
                    '$option == filler_0'
                },
                '未知可执行条件',
            ),
            ('filler0', {'options': f'1e0:{gate}:Extra option'}, '选项发布者漂移'),
            (leaf, {'script': 'Highlight "follow-up"'}, '路由或合并选项结构漂移'),
            ('GAFCSiyavongStonewall1', {'script': ''}, '路由或合并选项结构漂移'),
            (
                LOAN,
                {
                    'conditions': 'CallEvent $global.ttli_unpaidEventRef wrongMethod\n'
                    '$option == ttli_continue2'
                },
                '未知可执行条件',
            ),
        ):
            stock = self.stock | {rule: self.stock[rule] | edit}
            base = self.base | {rule: self.base[rule] | edit}
            with (
                self.subTest(rule=rule, edit=edit),
                self.assertRaisesRegex(ReviewRequired, error),
            ):
                verify_routes(stock, base, self.approvals, self.proof)

    def test_existing_option_structure_and_old_body_are_guarded(self) -> None:
        base = self.base | {
            LOAN: self.base[LOAN] | {'options': '1:ttli_continue3:继续'},
        }
        with self.assertRaisesRegex(ReviewRequired, '合并选项结构漂移'):
            verify_routes(self.stock, base, self.approvals, self.proof)
        rid = self.approvals[0].rule_id
        zh = self.zh | {rid: self.zh[rid] | {'text': '漂移的旧译 $playerName'}}
        with self.assertRaisesRegex(ReviewRequired, '单段字面旧译'):
            apply_academy(
                csv_text(self.base),
                csv_text(self.stock),
                csv_text(self.stock),
                csv_text(zh),
                self.approvals,
                self.proof,
            )

    def test_next_baseline_requires_explicit_count_and_unchanged_rules_census(
        self,
    ) -> None:
        extra = [
            'csv',
            SENTINEL.as_posix(),
            'previous.csv#later$text',
            'verified_write',
        ]
        later = [*self.ledger, extra]
        with self.assertRaisesRegex(ReviewRequired, f'{BASE_SIZE:,} 条完整合并台账'):
            merge_ledger(later, self.approvals)
        delta, merged = merge_ledger(
            later, self.approvals, baseline_count=BASE_SIZE + 1
        )
        self.assertEqual(merged, later + delta)
        with self.assertRaisesRegex(ReviewRequired, '规则字段计数漂移'):
            merge_ledger(
                [
                    *self.ledger,
                    ['csv', RULES, 'rules.csv#later$text', 'verified_write'],
                ],
                self.approvals,
                baseline_count=BASE_SIZE + 1,
            )

    def test_ledger_refuses_collision_even_if_counts_match(self) -> None:
        existing = next(
            row for row in self.ledger if row[2] == 'rules.csv#fixture0$text'
        )
        existing[2] = self.approvals[0].key
        with self.assertRaisesRegex(ReviewRequired, '既有写入有交叠'):
            merge_ledger(self.ledger, self.approvals)


if __name__ == '__main__':
    unittest.main()

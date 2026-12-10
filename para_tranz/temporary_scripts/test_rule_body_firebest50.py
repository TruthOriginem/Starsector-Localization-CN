"""Tests for the fixed FireBest 50, including joint input drift."""

import csv
import io
import json
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

from para_tranz.temporary_scripts.rule_body_academy import (
    BUCKET_SIZE,
    PREFIX_COUNT,
)
from para_tranz.temporary_scripts.rule_body_academy import (
    read_approvals as read_academy_approvals,
)
from para_tranz.temporary_scripts.rule_body_academy import (
    read_witness as read_bucket_witness,
)
from para_tranz.temporary_scripts.rule_body_firebest50 import (
    BASE_RULES,
    BASE_SIZE,
    BORNANEW_OPTION_GATE,
    BORNANEW_TRIGGER,
    FIELDS,
    LOAN,
    RULES,
    SIZE,
    ReviewRequired,
    Rows,
    check_routes,
    predicates,
    read_approvals,
    read_witness,
    root_fields,
    write_layer,
)
from para_tranz.temporary_scripts.rule_options_transaction import (
    read_freighter_approval,
)

COLUMNS = ('id', *FIELDS, 'text', 'notes')
PREVIOUS = 'data/previous.csv'
LITERAL = 'ShroudedHullmodItemRCMantle3'
RELAY = 'raoNerieneSelWonC2a2a'
LEAF = 'ShroudedHullmodItemRCMantle4a'
PRODUCER = 'BFFIattendPartyHub1optC'


def csv_bytes(rows: Rows) -> bytes:
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    writer.writerow(COLUMNS)
    writer.writerow(['# keep comment', '', '', '', '', '', '\udc92'])
    for rid, row in rows.items():
        writer.writerow(
            [rid, *(row.get(f, '').replace('\n', '\r\n') for f in COLUMNS[1:])]
        )
    return stream.getvalue().encode('utf-8', 'surrogateescape')


class FireBest50Test(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = read_approvals()
        self.proof = read_witness()
        shapes = (
            self.proof['leaves']
            | self.proof['publishers']
            | self.proof['incoming']
            | self.proof['ambient']
            | {rid: root_fields(entry) for rid, entry in self.proof['roots'].items()}
        )
        self.stock: Rows = {
            rid: dict(zip(FIELDS, shape, strict=True), text='Fixture body')
            for rid, shape in shapes.items()
        }
        self.stock.update(
            {
                rid: dict.fromkeys(COLUMNS[1:], '')
                | {
                    'trigger': BORNANEW_TRIGGER,
                    'conditions': f'$option == {spelling}',
                }
                for rid, (spelling, _) in read_bucket_witness()[
                    'native_gate_exceptions'
                ].items()
            }
        )
        for a in self.approvals:
            self.stock[a.rule_id]['text'] = a.source
        active = [r for r in self.stock.values() if r['trigger'] == BORNANEW_TRIGGER]
        prefix = sum(
            next(
                (
                    i
                    for i, line in enumerate(lines)
                    if BORNANEW_OPTION_GATE.fullmatch(line)
                ),
                len(lines),
            )
            for row in active
            for lines in [predicates(row)]
        )
        for i in range(BUCKET_SIZE - len(active)):
            p = '$local.fixture\n' if i < PREFIX_COUNT - prefix else ''
            self.stock[f'filler{i}'] = dict.fromkeys(COLUMNS[1:], '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'{p}$option == filler_{i}',
            }
        self.base = deepcopy(self.stock)
        self.base[PRODUCER]['options'] = (
            'bffi_apHub1optC:"你怎么认识 $global.jethroName？"'
        )
        self.zh = deepcopy(self.stock)
        for a in self.approvals:
            self.zh[a.rule_id]['text'] = a.translation

    def test_synchronized_route_drift_fails(self) -> None:
        gate = self.proof['roots'][LITERAL][0]
        for rid, field, value, error in (
            (
                LITERAL,
                'script',
                self.stock[LITERAL]['script'].replace('$option', '$entity.option'),
                '路由',
            ),
            (RELAY, 'script', 'FireAll DialogOptionSelected', '路由'),
            (LEAF, 'script', 'Highlight "text"', '路由'),
            (
                'filler0',
                'conditions',
                self.stock['filler0']['conditions'].replace('filler_0', gate),
                '竞争者',
            ),
            (
                LOAN,
                'conditions',
                self.stock[LOAN]['conditions'].replace('isMajorLoan', 'changed'),
                '未知可执行条件',
            ),
        ):
            original, current = self.stock[rid], self.base[rid]
            with (
                self.subTest(rule=rid, field=field),
                self.assertRaisesRegex(ReviewRequired, error),
            ):
                check_routes(
                    self.stock | {rid: original | {field: value}},
                    self.base | {rid: current | {field: value}},
                    self.approvals,
                    self.proof,
                )

    def test_option_token_drift_fails(self) -> None:
        self.base[PRODUCER]['options'] = self.base[PRODUCER]['options'].replace(
            '$global.', '$local.'
        )
        with self.assertRaisesRegex(ReviewRequired, PRODUCER):
            check_routes(self.stock, self.base, self.approvals, self.proof)

    def test_only_approved_text_bytes_and_receipts_change(self) -> None:
        prior = [*read_academy_approvals(), read_freighter_approval()]
        ledger = [['csv', RULES, a.key, 'verified_write'] for a in prior]
        counts = Counter(a.key.rpartition('$')[2] for a in prior)
        for field, count in BASE_RULES.items():
            ledger.extend(
                ['csv', RULES, f'rules.csv#fixture{i}${field}', 'verified_write']
                for i in range(count - counts[field])
            )
        ledger.extend(
            ['csv', PREVIOUS, f'previous.csv#{i}$text', 'verified_write']
            for i in range(BASE_SIZE - len(ledger))
        )
        delta = [['csv', RULES, a.key, 'verified_write'] for a in self.approvals]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base, old, zh, out = (root / name for name in ('base', 'old', 'zh', 'out'))
            stock = root / 'stock' / 'rules.csv'
            tree = base / 'overlay'
            for path, rows in (
                (tree / RULES, self.base),
                (stock, self.stock),
                (old / RULES, self.stock),
                (zh / RULES, self.zh),
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(csv_bytes(rows))
            (base / 'verified-mapped.json').write_text(
                json.dumps(ledger), encoding='utf-8'
            )
            (tree / PREVIOUS).write_bytes(b'foo,\x80\r\n')
            self.assertEqual(
                write_layer(base, stock, out, original=old, localized=zh),
                (SIZE, BASE_SIZE + SIZE),
            )
            expected = self.base | {
                a.rule_id: self.base[a.rule_id] | {'text': a.translation}
                for a in self.approvals
            }
            self.assertEqual(
                (out / 'overlay' / RULES).read_bytes(), csv_bytes(expected)
            )
            self.assertEqual((tree / RULES).read_bytes(), csv_bytes(self.base))
            self.assertEqual((out / 'overlay' / PREVIOUS).read_bytes(), b'foo,\x80\r\n')
            for name, rows in (
                ('result.json', delta),
                ('verified-mapped.json', ledger + delta),
            ):
                self.assertEqual(
                    json.loads((out / name).read_text(encoding='utf-8')), rows
                )
            refused = root / 'wrong-baseline'
            with self.assertRaisesRegex(ReviewRequired, '13,315'):
                write_layer(out, stock, refused, original=old, localized=zh)
            self.assertFalse(refused.exists())


if __name__ == '__main__':
    unittest.main()

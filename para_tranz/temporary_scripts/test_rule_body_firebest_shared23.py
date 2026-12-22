"""Regression tests for the fixed 23-row shared-option FireBest batch."""

import csv
import io
import json
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from . import rule_body_firebest_shared23 as batch

FIELDS = ('id', *batch.FIELDS, 'text', 'notes')
OTHER = 'data/non-rules.csv'
OTHER_BYTES = b'id,text\r\nstable,\x80\r\n'
RISKY_ROOT = 'ShroudedHullmodItemRCMantle1b'
UPSTREAM = 'BFFIulmusPrestartLoadout1'
LEAF = 'BFFIulmusPrestartLoadout2done'
PUBLISHER = 'LKEvirensRaidJethro2'


def csv_bytes(rows: batch.Rows) -> bytes:
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    writer.writerow(FIELDS)
    writer.writerow(['# leave bytes alone', '', '', '', '', '', '\udc92'])
    for rid, row in rows.items():
        writer.writerow(
            [rid, *(row.get(f, '').replace('\n', '\r\n') for f in FIELDS[1:])]
        )
    return stream.getvalue().encode('utf-8', 'surrogateescape')


class FireBestShared23Test(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = batch.read_approvals()
        self.w = batch.read_witness()
        shapes = (
            self.w['entries']
            | self.w['leaf_rows']
            | self.w['upstream']
            | self.w['ambient']
        )
        self.stock: batch.Rows = {
            rid: dict(zip(batch.FIELDS, shape, strict=True), text='Untouched text')
            for rid, shape in shapes.items()
        }
        for rid, (spelling, _) in batch.read_bucket_witness()[
            'native_gate_exceptions'
        ].items():
            self.stock[rid] = {
                **dict.fromkeys(FIELDS[1:], ''),
                'trigger': batch.BORNANEW_TRIGGER,
                'conditions': f'$option == {spelling}',
            }
        for a in self.approvals:
            self.stock[a.rule_id]['text'] = a.source

        count = sum(
            row['trigger'] == batch.BORNANEW_TRIGGER for row in self.stock.values()
        )
        # Frozen cohort data uses 2 + 1 pure fallback predicates and one loan prefix.
        # Remaining generic bucket predicates fill the existing native census.
        for i in range(6546 - count):
            predicate = '$local.fixture\n' if i < 56 else ''
            self.stock[f'filler{i}'] = dict.fromkeys(FIELDS[1:], '') | {
                'trigger': batch.BORNANEW_TRIGGER,
                'conditions': f'{predicate}$option == filler_{i}',
            }
        self.base = deepcopy(self.stock)
        self.base[PUBLISHER]['options'] = self.base[PUBLISHER]['options'].replace(
            'Let him tell it', '听他说'
        )
        self.zh = deepcopy(self.stock)
        for a in self.approvals:
            self.zh[a.rule_id]['text'] = a.translation
        self.old_batch = batch.prior.read_approvals()
        for a in self.old_batch:
            row = self.base.setdefault(a.rule_id, dict.fromkeys(FIELDS[1:], ''))
            row['text'] = a.translation

    def test_every_shared_branch_is_required(self) -> None:
        with self.assertRaisesRegex(batch.ReviewRequired, '名单'):
            batch.check_routes(self.stock, self.base, self.approvals[:-1], self.w)

    def test_synchronized_route_drift_is_rejected(self) -> None:
        for rid, field, altered, reason in (
            (
                RISKY_ROOT,
                'script',
                self.stock[RISKY_ROOT]['script'].replace('$option', '$entity.option'),
                '路由',
            ),
            (
                'filler0',
                'conditions',
                self.stock['filler0']['conditions'].replace(
                    'filler_0', 'soe_danceRound1'
                ),
                '竞争者',
            ),
            (LEAF, 'script', 'Highlight "text"', '路由'),
            (
                UPSTREAM,
                'script',
                self.stock[UPSTREAM]['script'].replace('$option', '$entity.option'),
                '路由',
            ),
            (
                batch.LOAN,
                'conditions',
                self.stock[batch.LOAN]['conditions'].replace('isMajorLoan', 'wrong'),
                '未知可执行条件',
            ),
        ):
            with (
                self.subTest(rid=rid),
                self.assertRaisesRegex(batch.ReviewRequired, reason),
            ):
                batch.check_routes(
                    self.stock | {rid: self.stock[rid] | {field: altered}},
                    self.base | {rid: self.base[rid] | {field: altered}},
                    self.approvals,
                    self.w,
                )

    def test_new_unwitnessed_caller_is_rejected(self) -> None:
        extra = self.stock['filler0'] | {'script': batch.handoffs('soe_danceRound1')[0]}
        with self.assertRaisesRegex(batch.ReviewRequired, '脚本入口变化'):
            batch.check_routes(
                self.stock | {'filler0': extra},
                self.base | {'filler0': extra},
                self.approvals,
                self.w,
            )

    def test_published_option_action_drift_is_rejected(self) -> None:
        self.base[PUBLISHER]['options'] = self.base[PUBLISHER]['options'].replace(
            'lke_virensRaidJethro3:', 'different:'
        )
        with self.assertRaisesRegex(batch.ReviewRequired, PUBLISHER):
            batch.check_routes(self.stock, self.base, self.approvals, self.w)

    def test_literal_guard_is_not_a_variable_approval(self) -> None:
        approval = self.approvals[0]
        en, localized = (
            approval.source + ' $PersonName',
            approval.translation + ' $PersonName',
        )
        for rows, value in ((self.stock, en), (self.base, en), (self.zh, localized)):
            rows[approval.rule_id]['text'] = value
        with self.assertRaisesRegex(batch.ReviewRequired, '字面正文'):
            batch.apply_shared23(
                csv_bytes(self.base).decode('utf-8', 'surrogateescape'),
                csv_bytes(self.stock).decode('utf-8', 'surrogateescape'),
                csv_bytes(self.stock).decode('utf-8', 'surrogateescape'),
                csv_bytes(self.zh).decode('utf-8', 'surrogateescape'),
                [
                    replace(approval, source=en, translation=localized),
                    *self.approvals[1:],
                ],
                self.w,
            )

    def test_full_layer_preserves_existing_options_files_and_ledger(self) -> None:
        prior = [*self.old_batch, batch.prior.read_freighter_approval()]
        ledger = [['csv', batch.RULES, a.key, 'verified_write'] for a in prior]
        prior_counts = Counter(a.key.rpartition('$')[2] for a in prior)
        for col, count in batch.BASE_RULES.items():
            ledger.extend(
                ['csv', batch.RULES, f'rules.csv#fixture{i}${col}', 'verified_write']
                for i in range(count - prior_counts[col])
            )
        ledger.extend(
            ['csv', OTHER, f'non-rules.csv#{i}$text', 'verified_write']
            for i in range(batch.MIN_BASE - len(ledger))
        )
        for i in range(batch.BASE_SIZE - batch.MIN_BASE):
            rid = f'newOption{i}'
            self.base[rid] = dict.fromkeys(FIELDS[1:], '') | {
                'options': f'choice{i}:继续'
            }
            ledger.append(
                ['csv', batch.RULES, f'rules.csv#{rid}$options', 'verified_write']
            )
        delta = [['csv', batch.RULES, a.key, 'verified_write'] for a in self.approvals]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base, old, zh, out = (root / name for name in ('base', 'old', 'zh', 'out'))
            stock = root / 'stock' / 'rules.csv'
            tree = base / 'overlay'
            for path, rows in (
                (tree / batch.RULES, self.base),
                (stock, self.stock),
                (old / batch.RULES, self.stock),
                (zh / batch.RULES, self.zh),
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(csv_bytes(rows))
            (tree / OTHER).write_bytes(OTHER_BYTES)
            ledger_file = base / 'verified-mapped.json'
            ledger_file.write_text(json.dumps(ledger), encoding='utf-8')
            self.assertEqual(
                batch.write_layer(base, stock, out, original=old, localized=zh),
                (23, 13400),
            )
            expected = self.base | {
                a.rule_id: self.base[a.rule_id] | {'text': a.translation}
                for a in self.approvals
            }
            self.assertEqual(
                (out / 'overlay' / batch.RULES).read_bytes(), csv_bytes(expected)
            )
            self.assertEqual((tree / batch.RULES).read_bytes(), csv_bytes(self.base))
            self.assertEqual((out / 'overlay' / OTHER).read_bytes(), OTHER_BYTES)
            for name, rows in (
                ('result.json', delta),
                ('verified-mapped.json', ledger + delta),
            ):
                self.assertEqual(
                    json.loads((out / name).read_text(encoding='utf-8')), rows
                )
            bad = root / 'wrong-count'
            with self.assertRaisesRegex(batch.ReviewRequired, '13,365'):
                batch.write_layer(
                    base, stock, bad, baseline_count=13365, original=old, localized=zh
                )
            self.assertFalse(bad.exists())
            with self.assertRaises(batch.ReviewRequired):
                batch.write_layer(out, stock, bad, original=old, localized=zh)
            self.assertFalse(bad.exists())
            stale = deepcopy(self.base)
            stale[self.old_batch[0].rule_id]['text'] = self.old_batch[0].source
            (tree / batch.RULES).write_bytes(csv_bytes(stale))
            with self.assertRaisesRegex(batch.ReviewRequired, '上一批 50 条'):
                batch.write_layer(base, stock, bad, original=old, localized=zh)
            self.assertFalse(bad.exists())


if __name__ == '__main__':
    unittest.main()

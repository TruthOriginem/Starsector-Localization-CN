"""Isolated transaction-batch tests: no game data, Jar, or game process."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_context31 import read_context_manifest
from para_tranz.temporary_scripts.rule_options_first_batch import (
    COLUMNS,
    read_manifest,
    read_option_manifest,
)
from para_tranz.temporary_scripts.rule_options_state import MANIFEST as STATE_MANIFEST
from para_tranz.temporary_scripts.rule_options_transaction import (
    HOLDS,
    MANIFEST,
    read_freighter_approval,
    read_proof,
    read_transaction_manifest,
    write_transaction_batch,
)

FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def encode_rows(rows: dict[str, dict[str, str]]) -> bytes:
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator='\r\n')
    writer.writerow(FIELDS)
    writer.writerow(['# original byte \udc93', '', '', '', '', '', ''])
    for rid, row in rows.items():
        writer.writerow(
            [rid, *(row[field].replace('\n', '\r\n') for field in FIELDS[1:])]
        )
    return out.getvalue().encode('utf-8', 'surrogateescape')


class RuleOptionsTransactionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.proof = read_proof()
        self.approvals = read_transaction_manifest(proof=self.proof)
        self.freighter = read_freighter_approval()
        self.rows = {
            rid: {
                'trigger': w.trigger,
                'conditions': w.conditions,
                'script': w.script,
                'options': '\n'.join(f'{selector}:Label' for selector in w.selectors),
                'text': 'Vanilla text, line one\nLine two',
                'notes': 'leave untouched',
            }
            for rid, w in self.proof.controls.items()
        }
        for item in (*self.approvals, self.freighter):
            self.rows[item.rule_id]['options'] = item.source
        for rid, options in self.proof.held_options.items():
            self.rows[rid]['options'] = options
        self.base = {rid: dict(row) for rid, row in self.rows.items()}
        # Model a preceding $text layer, on both a write target and a guarded hook.
        for rid in ('dhiOfferTextBar', 'hmdfPostAccept'):
            self.base[rid]['text'] = '已迁正文，“保留引号”\n保留第二行。'
        self.base['unrelatedOption'] = dict(self.base['convEndNoText'])
        self.base['unrelatedOption'].update(
            trigger='DialogOptionSelected', conditions='$option == unrelated'
        )

    def test_fixed_scope_and_no_overlap_with_prior_batches(self) -> None:
        approved = {item.rule_id for item in self.approvals}
        self.assertEqual(len(approved), 10)
        self.assertEqual(
            sum(len(a.translation.splitlines()) for a in self.approvals), 21
        )
        self.assertTrue(approved.isdisjoint(HOLDS))
        prior = (
            *read_manifest(),
            *read_context_manifest(),
            *read_option_manifest(STATE_MANIFEST),
        )
        self.assertEqual(len(prior), 101)
        self.assertTrue(approved.isdisjoint(a.rule_id for a in prior))
        self.assertNotIn(self.freighter.rule_id, approved | HOLDS)
        self.assertTrue(all(self.freighter.rule_id != a.rule_id for a in prior))

    def test_writes_only_labels_and_replays_byte_for_byte(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stock, base = root / 'stock.csv', root / 'merged.csv'
            source, merged = encode_rows(self.rows), encode_rows(self.base)
            stock.write_bytes(source)
            base.write_bytes(merged)
            output = root / 'out'
            self.assertEqual(write_transaction_batch(base, stock, output), (10, 0))
            expected = {rid: dict(row) for rid, row in self.base.items()}
            for a in self.approvals:
                expected[a.rule_id]['options'] = a.translation
            result = (output / 'overlay' / RULES).read_bytes()
            self.assertEqual(result, encode_rows(expected))
            self.assertEqual(base.read_bytes(), merged)
            self.assertEqual(stock.read_bytes(), source)
            again = root / 'again'
            self.assertEqual(write_transaction_batch(output, stock, again), (0, 10))
            self.assertEqual((again / 'overlay' / RULES).read_bytes(), result)

    def test_rejects_charge_cancel_and_competing_routes(self) -> None:
        cases = [
            (
                'hmdfPostAccept',
                'script',
                'AddCommodity credits $hmdf_price',
                'hmdfPostAccept',
            ),
            (
                'gaRRMissionAccept',
                'script',
                'RemoveCommodity credits $gaRR_costNormal',
                'gaRRMissionAccept',
            ),
            (
                'contactMissionDeclineGenericBarNC',
                'script',
                'BarCMD returnFromEvent true',
                'contactMissionDeclineGenericBarNC',
            ),
            (
                'ttwi_declineGABA',
                'conditions',
                '$option == ttwi_decline\n!$entity.missionImportant_gaBA',
                'ttwi_declineGABA',
            ),
            (
                'fwtOpenCommGenericAggroNoPay',
                'conditions',
                '$entity.fwt_payment > 0',
                'fwtOpenCommGenericAggroNoPay',
            ),
            ('unrelatedOption', 'trigger', 'ContactPostAccept', 'ContactPostAccept'),
            ('unrelatedOption', 'conditions', '$option == pwi_accept', 'pwi_accept'),
            (
                'hmdfLookAtFreighterAristo',
                'options',
                self.freighter.source.replace('Buy the freighter', '购买'),
                '不符原版或精确批准译文',
            ),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stock, base = root / 'stock.csv', root / 'base.csv'
            stock.write_bytes(encode_rows(self.rows))
            for rid, field, val, message in cases:
                with self.subTest(rid=rid, field=field):
                    rows = {**self.base, rid: {**self.base[rid], field: val}}
                    base.write_bytes(encode_rows(rows))
                    with self.assertRaisesRegex(ReviewRequired, message):
                        write_transaction_batch(base, stock, root / 'must-not-exist')
            self.assertFalse((root / 'must-not-exist').exists())

    def test_freighter_one_cell_one_receipt_and_order_independent(self) -> None:
        for prior_trades in (False, True):
            with (
                self.subTest(prior_trades=prior_trades),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory)
                stock, base = root / 'stock.csv', root / 'merged.csv'
                rows = {rid: dict(row) for rid, row in self.base.items()}
                rows['gaKAArroyoVisitAMoment'] = {
                    **rows['unrelatedOption'],
                    'text': '学院正文已写入。',
                }
                rows[self.freighter.rule_id]['text'] = '其他批次译文，保留正文。'
                if prior_trades:
                    for a in self.approvals:
                        rows[a.rule_id]['options'] = a.translation
                stock.write_bytes(encode_rows(self.rows))
                merge_bytes = encode_rows(rows)
                base.write_bytes(merge_bytes)
                out, again, old = (root / name for name in ('out', 'again', 'old'))
                self.assertEqual(
                    write_transaction_batch(base, stock, out, freighter_only=True),
                    (1, 0),
                )
                expected = {rid: dict(row) for rid, row in rows.items()}
                expected[self.freighter.rule_id]['options'] = self.freighter.translation
                result = (out / 'overlay' / RULES).read_bytes()
                self.assertEqual(result, encode_rows(expected))
                self.assertEqual(base.read_bytes(), merge_bytes)
                self.assertEqual(
                    json.loads((out / 'result.json').read_text(encoding='utf-8')),
                    [['csv', RULES, self.freighter.key, 'verified_write']],
                )
                self.assertEqual(
                    write_transaction_batch(out, stock, again, freighter_only=True),
                    (0, 1),
                )
                self.assertEqual((again / 'overlay' / RULES).read_bytes(), result)
                self.assertEqual(
                    json.loads((again / 'result.json').read_text(encoding='utf-8')), []
                )
                # Also support replaying the previous 10 after #63.
                self.assertEqual(
                    write_transaction_batch(out, stock, old),
                    (0, 10) if prior_trades else (10, 0),
                )
                for a in self.approvals:
                    expected[a.rule_id]['options'] = a.translation
                self.assertEqual(
                    (old / 'overlay' / RULES).read_bytes(), encode_rows(expected)
                )

    def test_freighter_full_layer_appends_once_and_preserves_other_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stock, base, output = (root / name for name in ('stock.csv', 'base', 'out'))
            stock.write_bytes(encode_rows(self.rows))
            base_rules = base / 'overlay' / RULES
            base_rules.parent.mkdir(parents=True)
            base_rules.write_bytes(encode_rows(self.base))
            other = Path('overlay/data/untouched.bin')
            (base / other).write_bytes(b'other overlay\x00\xff')
            prior = [
                'csv',
                RULES,
                'rules.csv#gaKAArroyoVisitAMoment$text',
                'verified_write',
            ]
            new = ['csv', RULES, self.freighter.key, 'verified_write']
            base_ledger = base / 'verified-mapped.json'
            base_ledger.write_text(json.dumps([prior]), encoding='utf-8')
            self.assertEqual(
                write_transaction_batch(
                    base, stock, output, freighter_only=True, merge_layer=True
                ),
                (1, 0),
            )
            again = root / 'again'
            self.assertEqual(
                write_transaction_batch(
                    output, stock, again, freighter_only=True, merge_layer=True
                ),
                (0, 1),
            )
            for layer in (output, again):
                self.assertEqual(
                    (layer / other).read_bytes(), (base / other).read_bytes()
                )
                self.assertEqual(
                    json.loads(
                        (layer / 'verified-mapped.json').read_text(encoding='utf-8')
                    ),
                    [prior, new],
                )
            self.assertEqual(
                (again / 'overlay' / RULES).read_bytes(),
                (output / 'overlay' / RULES).read_bytes(),
            )
            self.assertEqual(
                json.loads(base_ledger.read_text(encoding='utf-8')), [prior]
            )
            base_ledger.write_text(json.dumps([prior, new]), encoding='utf-8')
            bad = root / 'invalid'
            with self.assertRaisesRegex(ReviewRequired, '台账与实际选项不符'):
                write_transaction_batch(
                    base, stock, bad, freighter_only=True, merge_layer=True
                )
            self.assertFalse(bad.exists())

    def test_freighter_fails_closed_on_stock_route_or_hold_drift(self) -> None:
        rid = self.freighter.rule_id
        target_script = self.proof.controls[rid].script
        pilgrim = next(iter(HOLDS))
        cases = [
            ('stock', rid, 'options', self.freighter.translation),
            ('base', rid, 'options', self.freighter.source.replace('credits', '星币')),
            ('base', rid, 'conditions', '$option == hmdf_look'),
            ('base', rid, 'script', target_script.replace(' false', ' true')),
            ('base', 'hmdfPostAccept', 'script', 'AddCommodity credits $hmdf_price'),
            (
                'base',
                'contactMissionDeclineGeneric',
                'script',
                'FireBest ContactPostAccept',
            ),
            ('base', 'unrelatedOption', 'conditions', '$option == hmdf_start'),
            ('base', 'unrelatedOption', 'trigger', 'ContactPostAccept'),
            (
                'base',
                pilgrim,
                'options',
                self.proof.held_options[pilgrim].replace(':Accept', ':接受'),
            ),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stock, base, out = root / 'stock.csv', root / 'base.csv', root / 'out'
            for file, changed_id, field, value in cases:
                with self.subTest(file=file, rule=changed_id, field=field):
                    for name, path, original in (
                        ('stock', stock, self.rows),
                        ('base', base, self.base),
                    ):
                        rows = {key: dict(row) for key, row in original.items()}
                        if name == file:
                            rows[changed_id][field] = value
                        path.write_bytes(encode_rows(rows))
                    with self.assertRaises(ReviewRequired):
                        write_transaction_batch(base, stock, out, freighter_only=True)
                    self.assertFalse(out.exists())

    def test_freighter_manifest_rejects_changed_variable_or_action(self) -> None:
        approval = self.freighter
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.tsv'
            for bad in (
                approval.translation.replace('$hmdf_price', '$hmdf_cost'),
                approval.translation.replace('contact_decline', 'contact_accept'),
            ):
                with (
                    self.subTest(bad=bad),
                    path.open('w', encoding='utf-8', newline='') as f,
                ):
                    writer = csv.writer(f, delimiter='\t')
                    writer.writerow(COLUMNS)
                    writer.writerow(
                        [approval.key, json.dumps(approval.source), json.dumps(bad)]
                    )
                with self.assertRaises(ReviewRequired):
                    read_freighter_approval(path)

    def test_manifest_rejects_modified_action_and_variable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.tsv'
            cells = MANIFEST.read_text(encoding='utf-8')
            for before, after in (
                ('pwi_bluff:虚张', 'pwi_fake:虚张'),
                ('交出 $entity.fwt_theThing', '交出 $entity.fwt_thingDesc'),
            ):
                with self.subTest(before=before):
                    changed = cells.replace(before, after)
                    self.assertNotEqual(changed, cells)
                    path.write_text(changed, encoding='utf-8')
                    with self.assertRaises(ReviewRequired):
                        read_transaction_manifest(path, proof=self.proof)
            with path.open(encoding='utf-8', newline='') as handle:
                self.assertEqual(
                    csv.DictReader(handle, delimiter='\t').fieldnames, COLUMNS
                )


if __name__ == '__main__':
    unittest.main()

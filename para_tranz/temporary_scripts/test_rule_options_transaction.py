"""Isolated transaction-batch tests: no game data, Jar, or game process."""

import csv
import io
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
        for item in self.approvals:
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
                self.proof.held_options['hmdfLookAtFreighterAristo'].replace(
                    'Buy the freighter', '购买'
                ),
                '暂挂',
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

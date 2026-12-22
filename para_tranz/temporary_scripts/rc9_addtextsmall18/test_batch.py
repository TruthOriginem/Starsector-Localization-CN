import copy
import csv
import json
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired

from .guards import approvals, verify_overlay


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch1.tsv'
        )
        with path.open(encoding='utf-8', newline='') as f:
            rows = {r['old_key']: r for r in csv.DictReader(f, delimiter='\t')}
        for a in self.batch:
            row = rows[a.key]
            self.assertEqual(a.source, json.loads(row['rc9_source_json']))
            self.assertEqual(a.translation, json.loads(row['candidate_script_json']))

    def test_receipts_and_exact_mutations(self):
        verify_overlay(self.stock, self.overlay, self.receipts)
        for rid, before, after in [
            ('TTmarketWeirdModsOutro', '   特殊', '  特殊'),
            ('gsVambraceSample', 'highlight', 'bad'),
            ('LKEchalcedonThreatSedge2', '$market.lkeBuggedVIPs++\n', ''),
            ('lppJaspisWrapUp5', 'DO_NOT_FIRE', ''),
            ('CGRpatrolWeirdModsUnknownEnd', 'HOSTILE -30', 'HOSTILE -20'),
            ('lkeChalcedonLookingBornanewA3', 'unset ', 'set '),
            ('LKEmazTest3a', 'BeginMission lke', 'BeginMission other'),
        ]:
            with self.subTest(rid=rid):
                bad = copy.deepcopy(self.overlay)
                value = bad[rid]['script']
                self.assertIn(before, value)
                bad[rid]['script'] = value.replace(before, after, 1)
                with self.assertRaises(ReviewRequired):
                    verify_overlay(self.stock, bad, self.receipts)
        with self.assertRaises(ReviewRequired):
            verify_overlay(self.stock, self.overlay, set())
        with self.assertRaises(ReviewRequired):
            verify_overlay(self.stock, self.stock, self.receipts)
        bad_stock = copy.deepcopy(self.stock)
        bad_stock[self.batch[0].rule_id]['script'] += ' '
        with self.assertRaises(ReviewRequired):
            verify_overlay(bad_stock, self.overlay, self.receipts)


if __name__ == '__main__':
    unittest.main()

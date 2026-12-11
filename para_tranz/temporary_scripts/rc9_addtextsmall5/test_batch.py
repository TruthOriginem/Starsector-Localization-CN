import copy
import csv
import json
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired

from .guards import approvals, verify_legacy_sources, verify_overlay


class Batch2Tests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch2.tsv'
        )
        with path.open(encoding='utf-8', newline='') as f:
            rows = {r['old_key']: r for r in csv.DictReader(f, delimiter='\t')}
        self.assertEqual(set(rows), {a.key for a in self.batch})
        for a in self.batch:
            row = rows[a.key]
            self.assertEqual(a.source, json.loads(row['rc9_source_json']))
            self.assertEqual(a.translation, json.loads(row['candidate_script_json']))

    def test_requires_real_legacy_translation_and_same_control(self):
        original = {
            a.rule_id: dict(
                id=a.rule_id, script=a.source, trigger='Test', conditions='', notes=''
            )
            for a in self.batch
        }
        verify_legacy_sources(original, self.overlay, original)
        with self.assertRaisesRegex(
            ReviewRequired, 'RC8 原文、旧译或 RC9 控制字段不符'
        ):
            verify_legacy_sources(original, self.stock, original)
        stock = copy.deepcopy(original)
        stock[self.batch[0].rule_id]['conditions'] = '$newCondition'
        with self.assertRaisesRegex(
            ReviewRequired, 'RC8 原文、旧译或 RC9 控制字段不符'
        ):
            verify_legacy_sources(original, self.overlay, stock)

    def test_receipts_and_exact_mutations(self):
        verify_overlay(self.stock, self.overlay, self.receipts)
        for rid, before, after in [
            ('BFFIpartyOutro1buyer', 'highlight', 'bad'),
            ('BFFIpartyOutro1buyer', 'unset $global.bffi_intendToBeBuyer\n', ''),
            (
                'BFFIpartyOutro1buyer',
                'FireBest BFFIpartyOutro1buyerCheck',
                'FireBest Other',
            ),
            ('BFFIulmusSedge3', 'HideSecondPerson\n', ''),
            ('BFFIulmusSedge3', 'Ulmus Pond 中枪了', ' Ulmus Pond 中枪了'),
            ('BFFIpsRuseNiceA', '50,000', '5,000'),
            ('BFFIpsRuseNiceA', '$reasons++\n', ''),
            ('BFFIpatherStationDefeated', '已摧毁纳米锻炉', '已销毁纳米锻炉'),
            ('BFFIpatherStationDefeated', 'Call $global.bffi_ref updateStage\n', ''),
            ('BFFIpatherStationRaidOutro2', '已提取数据核心', '已获取数据核心'),
            (
                'BFFIpatherStationRaidOutro2',
                'Call $global.bffi_ref cleanUpPatherBase',
                '',
            ),
        ]:
            with self.subTest(rid=rid, before=before):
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

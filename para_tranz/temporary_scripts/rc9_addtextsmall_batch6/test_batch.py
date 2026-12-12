import copy
import csv
import json
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired

from .guards import (
    HELD_KEY,
    HELD_RULE_ID,
    approvals,
    verify_legacy_sources,
    verify_overlay,
)


class Batch6Tests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.stock[HELD_RULE_ID] = {
            'script': '#AddTextSmall "Luddic pilgrims boarded $shipOrFleet" highlight'
        }
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        self.overlay[HELD_RULE_ID] = dict(self.stock[HELD_RULE_ID])
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch6.tsv'
        )
        with path.open(encoding='utf-8', newline='') as f:
            rows = {r['old_key']: r for r in csv.DictReader(f, delimiter='\t')}
        self.assertEqual(set(rows), {a.key for a in self.batch} | {HELD_KEY[2]})
        for a in self.batch:
            row = rows[a.key]
            self.assertEqual(row['disposition'], 'verified_write')
            self.assertEqual(a.source, json.loads(row['rc9_source_json']))
            self.assertEqual(a.translation, json.loads(row['candidate_script_json']))
        held = rows[HELD_KEY[2]]
        self.assertEqual(held['disposition'], 'hold_commented_out')
        self.assertIsNone(json.loads(held['candidate_script_json']))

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
            ('rdsmFinishedRaid', 'ShowImageVisual salvor_ruins', ''),
            ('rdsmFinishedRaid', 'highlight', 'bad'),
            ('rdsmPlanetGetDataDistraction2', 'Call $global.rdsm_ref updateStage', ''),
            ('rdsmreturnToContact2', 'FireAll PopulateOptions', ''),
            ('RSOMfakeAccept', '$option = contact_accept 0\n', ''),
            ('rsomDidRaidOutro', 'AddCommodity $rsom_productID $rsom_quantity\n', ''),
            ('rsomAvoidCombatOutro', '$global.rsom_raidedOutpost = true\n', ''),
            ('defaultDaudHolo2', '$player.gotHegemonyHoloExperience = true\n', ''),
            (
                'ZGRmakePitch9both2',
                "已传输 '威胁' 的遭遇数据",
                "已传输 '威胁' 的遭遇数据 ",
            ),
            ('ZGRmakePitch9both2', '已传输异常遭遇数据', ' 已传输异常遭遇数据'),
            ('ZGRmakePitch9both2', '$global.gaveZGRdwellerData = true\n', ''),
            ('ZGRstartPitch9threat2', '$option = zgr_makePitch9threat3 0\n', ''),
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

    def test_held_commented_rule_cannot_be_written_or_receipted(self):
        bad_comment = copy.deepcopy(self.overlay)
        bad_comment[HELD_RULE_ID]['script'] = bad_comment[HELD_RULE_ID][
            'script'
        ].replace(
            'Luddic pilgrims boarded $shipOrFleet',
            '卢德朝圣者们登上了你的$shipOrFleet',
        )
        with self.assertRaisesRegex(ReviewRequired, '注释行'):
            verify_overlay(self.stock, bad_comment, self.receipts)
        with self.assertRaisesRegex(ReviewRequired, '注释行'):
            verify_overlay(self.stock, self.overlay, self.receipts | {HELD_KEY})


if __name__ == '__main__':
    unittest.main()

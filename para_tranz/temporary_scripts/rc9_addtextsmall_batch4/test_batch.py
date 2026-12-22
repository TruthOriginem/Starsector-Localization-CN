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


class Batch4Tests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.stock[HELD_RULE_ID] = {
            'script': (
                'Highlight "Janus Device"\n'
                'AddTextSmall "Received Gate scanning device" highlight\n'
                'Call $global.gaATG_ref setGalatiaGateScanned\n'
                '$global.canScanGates = true\n'
                '$global.gaATG_goTalkToYaribay = true\n'
                'Call $global.gaATG_ref updateStage\n'
                '$global.numGatesScanned = 0\n'
                'SetPersonHidden horus_yaribay false'
            )
        }
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        self.overlay[HELD_RULE_ID] = dict(self.stock[HELD_RULE_ID])
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch4.tsv'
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
        self.assertEqual(held['disposition'], 'hold_highlight_and_sibling_pending')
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
            ('gaFCProbe2InvestigationStart', 'highlight', 'bad'),
            ('gaFCProbe2InvestigationStart', 'DespawnEntity', ''),
            ('gaATGcontactYaribay4', 'unset $global.gaATG_goTalkToYaribay\n', ''),
            ('gaATGcontactYaribay4', '= true \n', '= true\n'),
            ('gaATGdaudMeetingHubA1', '$answered++\n', ''),
            (
                'gaATGhegFleetScanTransmit3',
                'Call $global.gaATG_ref sentHegemonyScan\n',
                '',
            ),
            (
                'gaATGttScanFleet2accept',
                'EndConversation NO_CONTINUE',
                'EndConversation',
            ),
            ('gaATGttScanFleet2accept', '获得了星门扫描数据', ' 获得了星门扫描数据'),
            ('gaATGjanusPrototype4', 'unset $global.gaATG_nowGoScan\n', ''),
            ('gaATGzalMissionHubD2', 'FireAll GAATGzalMissionStartHub2', ''),
            ('gaATGkantaRaidFinishedB', 'AdjustRepPerson kanta VENGEFUL -20\n', ''),
            ('gaATGcottonRaidFinishedB', '$global.bairdWillTalk = false\n', ''),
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

    def test_held_rule_cannot_be_written_or_receipted(self):
        bad_overlay = copy.deepcopy(self.overlay)
        bad_overlay[HELD_RULE_ID]['script'] = bad_overlay[HELD_RULE_ID][
            'script'
        ].replace(
            'Received Gate scanning device',
            '获得了 星门扫描装置',
        )
        with self.assertRaisesRegex(ReviewRequired, 'Highlight'):
            verify_overlay(self.stock, bad_overlay, self.receipts)
        with self.assertRaisesRegex(ReviewRequired, 'Highlight'):
            verify_overlay(self.stock, self.overlay, self.receipts | {HELD_KEY})


if __name__ == '__main__':
    unittest.main()

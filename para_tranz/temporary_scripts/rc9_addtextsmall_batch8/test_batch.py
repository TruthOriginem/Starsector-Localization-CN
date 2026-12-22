import copy
import csv
import json
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired

from .guards import (
    EXTRA_HELD_RULES,
    HELD_KEY,
    HELD_RULE_ID,
    approvals,
    verify_legacy_sources,
    verify_overlay,
)


class Batch8Tests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.stock[HELD_RULE_ID] = {
            'script': (
                'SetTooltip lcDealConfirm "The Knights of Ludd will stop their '
                'interference. Removes benefits of Luddic Majority for your colonies. '
                'Luddic Majority may be lost upon colony growth."\n'
                'SetTooltipHighlights lcDealConfirm "Knights of Ludd" '
                '"Luddic Majority" "Luddic Majority"\n'
                'SetTooltipHighlightColors lcDealConfirm  luddic_church\n'
                'AddTextSmall "Removes benefits of Luddic Majority on your colonies" '
                'highlight'
            )
        }
        self.stock['lcMakeDealProposal2'] = {
            'script': (
                '$player.wasOfferedChurchImmigrationDeal = true\n'
                + self.stock[HELD_RULE_ID]['script']
            )
        }
        self.stock['mk1_explore7'] = {
            'script': (
                '$player.hasThreatDetectionSensorMods = true\n'
                'AddTextSmall "T H R E A T  D E T E C T E D" bad\n'
                'AddTextSmall "T H R E A T  D E T E C T E D" bad\n'
                'AddTextSmall "T H R E A T  D E T E C T E D" bad\n'
                'AddText "\\"I think it\'s working.\\" '
                'Their words are almost a whisper."\n'
                'MiscCMD mk1_spawnThreatFleet'
            )
        }
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        for rid in (HELD_RULE_ID, 'lcMakeDealProposal2', 'mk1_explore7'):
            self.overlay[rid] = dict(self.stock[rid])
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch8.tsv'
        )
        with path.open(encoding='utf-8', newline='') as f:
            rows = {r['old_key']: r for r in csv.DictReader(f, delimiter='\t')}
        extra_keys = {key[2] for _, key, _ in EXTRA_HELD_RULES}
        self.assertEqual(
            set(rows), {a.key for a in self.batch} | {HELD_KEY[2]} | extra_keys
        )
        for a in self.batch:
            row = rows[a.key]
            self.assertEqual(row['disposition'], 'verified_write')
            self.assertEqual(a.source, json.loads(row['rc9_source_json']))
            self.assertEqual(a.translation, json.loads(row['candidate_script_json']))
        for held_key, expected_disp in (
            (HELD_KEY[2], 'hold_settooltip_and_highlights'),
            ('rules.csv#lcMakeDealProposal2$script', 'hold_settooltip_and_highlights'),
            ('rules.csv#mk1_explore7$script', 'hold_addtext_diff'),
        ):
            held = rows[held_key]
            self.assertEqual(held['disposition'], expected_disp)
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
            ('anhDiktatPatrolMixedEnd', 'AddCredits 8000\n', ''),
            ('anhDiktatPatrolMixedEnd', 'MakeOtherFleetAvoidContact true', ''),
            ('anhDiktatPatrolMixedEnd', 'highlight', 'bad'),
            (
                'SDMakeDealSel',
                '将 50% 燃料产业毛利润交给 辛达强权',
                ' 将 50% 燃料产业毛利润交给 辛达强权',
            ),
            ('SDMakeDealSelCom2', 'FireAll SDMakeDealSelComOptions', ''),
            ('SDHAmakeDealSelComReject2', 'Commission resignNoPenalty\n', ''),
            ('SDHAmakeDealSelComReject2', 'bad', 'highlight'),
            ('mk1_explore8', 'SalvageSpecialInteraction', ''),
            ('mk1_explore8', '侦 测 到 威 胁', '侦测到威胁'),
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

    def test_held_rules_cannot_be_written_or_receipted(self):
        for rid, key, expected_pattern in (
            (HELD_RULE_ID, HELD_KEY, 'SetTooltip'),
            ('lcMakeDealProposal2', EXTRA_HELD_RULES[0][1], 'SetTooltip'),
            ('mk1_explore7', EXTRA_HELD_RULES[1][1], 'AddText'),
        ):
            with self.subTest(rid=rid):
                bad_script = copy.deepcopy(self.overlay)
                bad_script[rid]['script'] = bad_script[rid]['script'].replace(
                    'AddTextSmall "', 'AddTextSmall " '
                )
                with self.assertRaisesRegex(ReviewRequired, expected_pattern):
                    verify_overlay(self.stock, bad_script, self.receipts)
                with self.assertRaisesRegex(ReviewRequired, expected_pattern):
                    verify_overlay(self.stock, self.overlay, self.receipts | {key})


if __name__ == '__main__':
    unittest.main()

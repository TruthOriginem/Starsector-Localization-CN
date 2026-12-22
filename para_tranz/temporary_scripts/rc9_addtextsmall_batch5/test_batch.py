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


class Batch5Tests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.stock[HELD_RULE_ID] = {
            'script': (
                'KantaCMD loseProtection\n#AddTextSmall "Kanta\'s Protection lost" bad'
            )
        }
        self.stock['LOCRMremoveBecauseColony2'] = {
            'script': (
                'AddTextSmall "Lost miners rescued" highlight\n'
                'AddPopGrowth 3 90 "Rescued abandoned miners"\n'
                '$menuState = main 0\n'
                'FireAll PopulateOptions'
            )
        }
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        self.overlay[HELD_RULE_ID] = dict(self.stock[HELD_RULE_ID])
        self.overlay['LOCRMremoveBecauseColony2'] = dict(
            self.stock['LOCRMremoveBecauseColony2']
        )
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch5.tsv'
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
        held_comment = rows[HELD_KEY[2]]
        self.assertEqual(held_comment['disposition'], 'hold_commented_out')
        self.assertIsNone(json.loads(held_comment['candidate_script_json']))
        held_pop = rows['rules.csv#LOCRMremoveBecauseColony2$script']
        self.assertEqual(held_pop['disposition'], 'hold_addpopgrowth_diff')
        self.assertIsNone(json.loads(held_pop['candidate_script_json']))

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
            ('gaATGmeetCottonEnd4', 'BeginConversation clone_loke\n', ''),
            ('gaATGmeetCottonEnd4', 'highlight', 'bad'),
            (
                'gaATGreturnLokeAirlock1a',
                '$option = gaATG_returnLokeGateRunStart1\n',
                '',
            ),
            (
                'gaATGreturnLokeAirlock1b',
                'FireBest GAATGkillLokeKantaCheck\n',
                '',
            ),
            ('gaATGMagecGateJanus', 'FireAll GAATGmagecGateOptions', ''),
            ('gaATGconclusion', 'AddStoryPoints 1\n', ''),
            ('gaATGconclusion', 'SetPersonHidden adonya_coureuse false\n', ''),
            ('soeDuelPrepStudied', '$player.gotSword = true 0\n', ''),
            (
                'LOCRPtransportLie',
                '"俘虏了被遗弃的海盗船员"',
                '"俘虏了被遗弃的海盗船员" highlight',
            ),
            ('LOCRPtransportLie', 'EndConversation NO_CONTINUE\n', ''),
            ('LOCRPraidFinishedB', 'FireAll PopulateOptions', ''),
            ('LOCRPraidFinishedB', '抓捕了海盗', ' 抓捕了海盗'),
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
        bad_comment = copy.deepcopy(self.overlay)
        bad_comment[HELD_RULE_ID]['script'] = bad_comment[HELD_RULE_ID][
            'script'
        ].replace("Kanta's Protection lost", '失去了 Kanta 的保护')
        with self.assertRaisesRegex(ReviewRequired, '注释行'):
            verify_overlay(self.stock, bad_comment, self.receipts)
        with self.assertRaisesRegex(ReviewRequired, '注释行'):
            verify_overlay(self.stock, self.overlay, self.receipts | {HELD_KEY})

        _, pop_key, _ = EXTRA_HELD_RULES[0]
        bad_pop = copy.deepcopy(self.overlay)
        bad_pop['LOCRMremoveBecauseColony2']['script'] = bad_pop[
            'LOCRMremoveBecauseColony2'
        ]['script'].replace('Lost miners rescued', '失联矿工获救')
        with self.assertRaisesRegex(ReviewRequired, 'AddPopGrowth'):
            verify_overlay(self.stock, bad_pop, self.receipts)
        with self.assertRaisesRegex(ReviewRequired, 'AddPopGrowth'):
            verify_overlay(self.stock, self.overlay, self.receipts | {pop_key})


if __name__ == '__main__':
    unittest.main()

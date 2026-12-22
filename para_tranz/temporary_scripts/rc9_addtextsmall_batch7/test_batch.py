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


class Batch7Tests(unittest.TestCase):
    def setUp(self):
        self.batch = approvals()
        self.stock = {a.rule_id: {'script': a.source} for a in self.batch}
        self.stock[HELD_RULE_ID] = {
            'script': (
                'SetTextHighlights "fringe jump-point"\n'
                'AddTextSmall "Received secret transponder frequency" highlight\n'
                'Call $global.sdtu_ref endMusic'
            )
        }
        self.overlay = {a.rule_id: {'script': a.translation} for a in self.batch}
        self.overlay[HELD_RULE_ID] = dict(self.stock[HELD_RULE_ID])
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_exact_evidence(self):
        path = (
            Path(__file__).resolve().parents[3]
            / 'docs/paratranz/data_migration_rule_script_addtextsmall_batch7.tsv'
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
        self.assertEqual(
            held['disposition'], 'hold_settexthighlights_and_sibling_pending'
        )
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
            ('ZGRstartPitch9threat2OMKI', '$option = zgr_makePitch9threat3 0\n', ''),
            ('ZGRstartPitch9threat2OMKI', 'highlight', 'bad'),
            ('ZGRstartPitch9dweller2', '$global.gaveZGRdwellerData = true\n', ''),
            ('andradaOfficeServe2', r'\"最高元首语录\"', '最高元首语录'),
            ('andradaOfficeServe2', '$player.gotAndradaBook = true', ''),
            (
                'sdtuTraitorPatrolDefeated',
                'AddRemoveAnyItem WEAPONS gigacannon 1\n',
                '',
            ),
            ('sdtuTraitorPatrolDefeated', "抓获了 '叛徒'。", "抓获了 '叛徒'"),
            ('sdtuPostHyderPrisonerRespC3', 'FireAll SDTUPostHyderReports\n', ''),
            ('sdtuUmbraRaidFinishedB', 'FireAll SDTUUmbraGotAgent', ''),
            ('sdtuUmbraAskAgentQM5', 'EndConversation DO_NOT_FIRE\n', ''),
            (
                'sdtuUmbraTrickVIPending2',
                '$global.sdtu_usedTrickToExtractAgent = true\n',
                '',
            ),
            (
                'sdtuCadenAgentMacarioSecondLie3b',
                'AdjustRepActivePerson VENGEFUL -5\n',
                '',
            ),
            (
                'sdtuCadenAgentMacarioSecondLie3b',
                '将你没有可以交给 Caden 的特工的责任归咎于 Macario',
                ' 将你没有可以交给 Caden 的特工的责任归咎于 Macario',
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

    def test_held_settexthighlights_rule_cannot_be_written_or_receipted(self):
        bad_hl = copy.deepcopy(self.overlay)
        bad_hl[HELD_RULE_ID]['script'] = bad_hl[HELD_RULE_ID]['script'].replace(
            'fringe jump-point', '边缘跳跃点'
        )
        with self.assertRaisesRegex(ReviewRequired, 'SetTextHighlights'):
            verify_overlay(self.stock, bad_hl, self.receipts)
        bad_small = copy.deepcopy(self.overlay)
        bad_small[HELD_RULE_ID]['script'] = bad_small[HELD_RULE_ID]['script'].replace(
            'Received secret transponder frequency', '收到了加密的 应答器 频率'
        )
        with self.assertRaisesRegex(ReviewRequired, 'SetTextHighlights'):
            verify_overlay(self.stock, bad_small, self.receipts)
        with self.assertRaisesRegex(ReviewRequired, 'SetTextHighlights'):
            verify_overlay(self.stock, self.overlay, self.receipts | {HELD_KEY})


if __name__ == '__main__':
    unittest.main()

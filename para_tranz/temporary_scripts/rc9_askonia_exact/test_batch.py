"""Unit and integration tests for rc9_askonia_exact."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile

from .audit import audit_askonia_exact, report_summary_dict
from .replay import replay_askonia_exact

STOCK_CORE = Path('F:/Game/Starsector/0985-RC9/starsector-core')
STOCK_ASKONIA = STOCK_CORE / 'data/campaign/rules/askoniaCrisis2.csv'
STOCK_MAIN = STOCK_CORE / 'data/campaign/rules.csv'
STOCK_SETTINGS = STOCK_CORE / 'data/config/settings.json'
CSV_COLUMNS = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')


def _write_rules_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, lineterminator='\n')
        writer.writeheader()
        for row in rows:
            full = dict.fromkeys(CSV_COLUMNS, '')
            full.update(row)
            writer.writerow(full)


class TestAskoniaExactAuditUnit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.rc8_orig = self.root / 'rc8_orig.csv'
        self.rc8_loc = self.root / 'rc8_loc.csv'
        self.rc8_json = self.root / 'rc8_rules.json'

        rc8_orig_rows = [
            {
                'id': 'greetingFallthrough',
                'trigger': 'PopulateOptions',
                'options': 'cutCommLink:Cut the comm link',
            },
            {
                'id': 'goToGA_barEvent4',
                'trigger': 'DialogOptionSelected',
                'options': 'backToBar:Return to the bar',
            },
            {
                'id': 'gaFCAskAroundFikenhildBar5',
                'trigger': 'DialogOptionSelected',
                'options': 'backToBar:Return to the bar',
            },
            {
                'id': 'GAPZArroyoKelise3',
                'trigger': 'DialogOptionSelected',
                'options': 'cutCommLink:Cut the comms',
            },
            {
                'id': 'goToTheGABarEventOption',
                'trigger': 'AddBarEvents',
                'script': (
                    'AddBarEvent goToGA_barEvent '
                    '"Talk to the distinguished academician" '
                    '"A distinguished, uniformed academician seems to be holding court '
                    'with a handful of successful-looking ship officers." highlight'
                ),
            },
            {
                'id': 'imoinuUmbraGoBackB',
                'trigger': 'DialogOptionSelected',
                'text': 'She nods.',
            },
            {
                'id': 'LKEvirensRaidToBusiness',
                'trigger': 'DialogOptionSelected',
                'text': '"No."',
            },
            {
                'id': 'gaDHOhookStart',
                'trigger': 'MarketPostDock',
                'script': 'Highlight "message for you"',
                'text': 'Your comms officer says "there\'s a message for you."',
            },
            {
                'id': 'gaFCFikenhildBioneB2',
                'trigger': 'DialogOptionSelected',
                'script': (
                    'AddTextSmall "Received comms ID for Finlay Siyavong" highlight'
                ),
            },
        ]
        rc8_loc_rows = [
            {
                'id': 'greetingFallthrough',
                'trigger': 'PopulateOptions',
                'options': 'cutCommLink:切断通讯链接',
            },
            {
                'id': 'goToGA_barEvent4',
                'trigger': 'DialogOptionSelected',
                'options': 'backToBar:回到酒吧',
            },
            {
                'id': 'gaFCAskAroundFikenhildBar5',
                'trigger': 'DialogOptionSelected',
                'options': 'backToBar:返回酒吧',
            },
            {
                'id': 'GAPZArroyoKelise3',
                'trigger': 'DialogOptionSelected',
                'options': 'cutCommLink:切断通讯',
            },
            {
                'id': 'goToTheGABarEventOption',
                'trigger': 'AddBarEvents',
                'script': (
                    'AddBarEvent goToGA_barEvent "和院士对话" '
                    '"几位看起来十分成功的舰船军官正倾听着一位穿着制服的著名院士讲话。"'
                    ' highlight'
                ),
            },
            {
                'id': 'imoinuUmbraGoBackB',
                'trigger': 'DialogOptionSelected',
                'text': '她点了点头。',
            },
            {
                'id': 'LKEvirensRaidToBusiness',
                'trigger': 'DialogOptionSelected',
                'text': '"不。"',
            },
            {
                'id': 'gaDHOhookStart',
                'trigger': 'MarketPostDock',
                'script': 'Highlight "一条给您的讯息"',
                'text': '通讯军官说"有{一条给您的讯息}。"',
            },
            {
                'id': 'gaFCFikenhildBioneB2',
                'trigger': 'DialogOptionSelected',
                'script': 'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight',
            },
        ]
        _write_rules_csv(self.rc8_orig, rc8_orig_rows)
        _write_rules_csv(self.rc8_loc, rc8_loc_rows)

        json_entries = [
            {
                'key': 'rules.csv#greetingFallthrough$options',
                'original': 'cutCommLink:Cut the comm link',
                'translation': 'cutCommLink:切断通讯链接',
                'stage': 5,
            },
            {
                'key': 'rules.csv#goToGA_barEvent4$options',
                'original': 'backToBar:Return to the bar',
                'translation': 'backToBar:回到酒吧',
                'stage': 5,
            },
            {
                'key': 'rules.csv#gaFCAskAroundFikenhildBar5$options',
                'original': 'backToBar:Return to the bar',
                'translation': 'backToBar:返回酒吧',
                'stage': 5,
            },
            {
                'key': 'rules.csv#GAPZArroyoKelise3$options',
                'original': 'cutCommLink:Cut the comms',
                'translation': 'cutCommLink:切断通讯',
                'stage': 1,
            },
            {
                'key': 'rules.csv#goToTheGABarEventOption$script',
                'original': rc8_orig_rows[4]['script'],
                'translation': rc8_loc_rows[4]['script'],
                'stage': 5,
            },
            {
                'key': 'rules.csv#imoinuUmbraGoBackB$text',
                'original': 'She nods.',
                'translation': '她点了点头。',
                'stage': 1,
            },
            {
                'key': 'rules.csv#LKEvirensRaidToBusiness$text',
                'original': '"No."',
                'translation': '"不。"',
                'stage': 1,
            },
            {
                'key': 'rules.csv#gaDHOhookStart$text',
                'original': rc8_orig_rows[7]['text'],
                'translation': rc8_loc_rows[7]['text'],
                'stage': 1,
            },
            {
                'key': 'rules.csv#gaDHOhookStart$script',
                'original': 'Highlight "message for you"',
                'translation': 'Highlight "一条给您的讯息"',
                'stage': 1,
            },
            {
                'key': 'rules.csv#gaFCFikenhildBioneB2$script',
                'original': rc8_orig_rows[8]['script'],
                'translation': rc8_loc_rows[8]['script'],
                'stage': 1,
            },
        ]
        self.rc8_json.write_text(
            json.dumps(json_entries, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )

        self.rc9_core = self.root / 'rc9_core'
        self.stock_ask = self.rc9_core / 'data/campaign/rules/askoniaCrisis2.csv'
        self.stock_main = self.rc9_core / 'data/campaign/rules.csv'
        self.stock_settings = self.rc9_core / 'data/config/settings.json'
        self.stock_settings.parent.mkdir(parents=True, exist_ok=True)
        self.stock_settings.write_text(
            json.dumps(
                {
                    'rules': [
                        'data/campaign/rules.csv',
                        'data/campaign/rules/askoniaCrisis2.csv',
                    ]
                }
            ),
            encoding='utf-8',
        )
        _write_rules_csv(
            self.stock_main,
            [
                {
                    'id': 'convEnd',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == cutCommLink',
                },
                {
                    'id': 'genericBarEventBackToBar',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == backToBar',
                },
            ],
        )
        _write_rules_csv(
            self.stock_ask,
            [
                # Mergeable option (with leading \n)
                {
                    'id': 'OptLeadNl',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test_leadnl',
                    'options': '\ncutCommLink:Cut the comm link',
                },
                # Mergeable AddBarEvent (preserves iscare_barEvent)
                {
                    'id': 'IscareBarEventNotMet',
                    'trigger': 'AddBarEvents',
                    'script': (
                        'AddBarEvent iscare_barEvent '
                        '"Talk to the distinguished academician" '
                        '"A distinguished, uniformed academician seems to be holding '
                        'court with a handful of successful-looking ship officers." '
                        'highlight'
                    ),
                },
                {
                    'id': 'IscareBarHandler',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == iscare_barEvent',
                    'text': 'Handler.',
                },
                # Hold: stage 5 conflict
                {
                    'id': 'OptConflict',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test_conflict',
                    'options': 'backToBar:Return to the bar',
                },
                # Hold: stage 1 option
                {
                    'id': 'OptStage1',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test_stage1',
                    'options': 'cutCommLink:Cut the comms',
                },
                # Hold: stage 1 text + context ambiguity
                {
                    'id': 'SDRrao2BriefingHyderDeal4b',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == sdr_rao2BriefingHyderDeal4b',
                    'text': '"No."',
                },
                # Hold: paired stage 1 text + script
                {
                    'id': 'MsgPair',
                    'trigger': 'MarketPostDock',
                    'script': 'Highlight "message for you"',
                    'text': 'Your comms officer says "there\'s a message for you."',
                },
                # Hold: stage 1 AddTextSmall script
                {
                    'id': 'ScriptStage1',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test_s1',
                    'script': (
                        'AddTextSmall '
                        '"Received comms ID for Finlay Siyavong" highlight\n'
                        'FireAll PopulateOptions'
                    ),
                },
                # Excluded Tier-2 navigation
                {
                    'id': 'NavTier2',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test_nav',
                    'options': 'nav_only_id:Continue',
                },
                # Excluded partial mixed
                {
                    'id': 'PartialMixed',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test_partial',
                    'options': (
                        'cutCommLink:Cut the comm link\nnew_opt:Say something new'
                    ),
                },
            ],
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_audit_and_isolated_replay(self) -> None:
        report = audit_askonia_exact(
            stock=self.stock_ask,
            main_rules=self.stock_main,
            settings=self.stock_settings,
            rc8_orig=self.rc8_orig,
            rc8_loc=self.rc8_loc,
            rc8_json=self.rc8_json,
        )
        summary = report_summary_dict(report)
        self.assertEqual(summary['audited_total'], 8)
        self.assertEqual(summary['tier1_options_count'], 3)
        self.assertEqual(summary['tier1_text_count'], 2)
        self.assertEqual(summary['homologous_script_count'], 3)
        self.assertEqual(summary['excluded_tier2_nav_count'], 1)
        self.assertEqual(summary['excluded_partial_count'], 1)
        self.assertEqual(summary['mergeable_count'], 2)
        self.assertEqual(summary['hold_count'], 6)

        m_map = report.mergeable_by_key
        self.assertEqual(
            m_map['askoniaCrisis2.csv#OptLeadNl$options'].candidate_translation,
            '\ncutCommLink:切断通讯链接',
        )
        self.assertEqual(
            m_map[
                'askoniaCrisis2.csv#IscareBarEventNotMet$script'
            ].candidate_translation,
            'AddBarEvent iscare_barEvent "和院士对话" '
            '"几位看起来十分成功的舰船军官正倾听着一位穿着制服的著名院士讲话。"'
            ' highlight',
        )

        h_map = report.hold_by_key
        self.assertEqual(
            h_map['askoniaCrisis2.csv#OptConflict$options'].hold_reason,
            'stage5_translation_conflict',
        )
        self.assertEqual(
            h_map['askoniaCrisis2.csv#SDRrao2BriefingHyderDeal4b$text'].hold_reason,
            'rc8_unreviewed_stage1_context_ambiguity',
        )
        self.assertEqual(
            h_map['askoniaCrisis2.csv#MsgPair$script'].hold_reason,
            'rc8_unreviewed_stage1_paired_highlight',
        )

        with tempfile.TemporaryDirectory(prefix='rc9-askonia-exact-') as tmp:
            out_dir = Path(tmp) / 'run'
            res_dir, _, replay_rep = replay_askonia_exact(
                stock=self.stock_ask,
                output=out_dir,
                main_rules=self.stock_main,
                settings=self.stock_settings,
                rc8_orig=self.rc8_orig,
                rc8_loc=self.rc8_loc,
                rc8_json=self.rc8_json,
            )
            self.assertEqual(replay_rep['diff_count'], 2)
            self.assertTrue(replay_rep['idempotent'])
            self.assertEqual(replay_rep['reverse_restore_diff_count'], 0)
            self.assertTrue((res_dir / 'checklists/mergeable_manifest.tsv').is_file())
            self.assertTrue((res_dir / 'checklists/hold_manifest.tsv').is_file())
            json_entries = CsvFile.read_json_strings(
                res_dir / 'para_tranz/data/campaign/rules/askoniaCrisis2.json'
            )
            self.assertEqual(len(json_entries), 2)


@unittest.skipUnless(STOCK_ASKONIA.is_file(), '缺少本地 RC9 游戏目录')
class TestAskoniaExactIntegration(unittest.TestCase):
    def test_stock_askonia_exact_audit_and_replay(self) -> None:
        with tempfile.TemporaryDirectory(prefix='rc9-askonia-exact-') as tmp:
            out_dir = Path(tmp) / 'run'
            res_dir, report, replay_rep = replay_askonia_exact(
                stock=STOCK_ASKONIA,
                output=out_dir,
                main_rules=STOCK_MAIN,
                settings=STOCK_SETTINGS,
            )
            summary = report_summary_dict(report)
            self.assertEqual(summary['audited_total'], 117)
            self.assertEqual(summary['tier1_total'], 109)
            self.assertEqual(summary['tier1_options_count'], 101)
            self.assertEqual(summary['tier1_text_count'], 8)
            self.assertEqual(summary['homologous_script_count'], 8)
            self.assertEqual(summary['excluded_tier2_nav_count'], 633)
            self.assertEqual(summary['excluded_partial_count'], 33)
            self.assertEqual(summary['mergeable_count'], 89)
            self.assertEqual(summary['hold_count'], 28)
            self.assertEqual(replay_rep['diff_count'], 89)
            self.assertEqual(replay_rep['reverse_restore_diff_count'], 0)
            self.assertTrue(replay_rep['idempotent'])
            self.assertTrue((res_dir / 'checklists/mergeable_manifest.json').is_file())
            self.assertTrue((res_dir / 'checklists/hold_manifest.json').is_file())


if __name__ == '__main__':
    unittest.main()

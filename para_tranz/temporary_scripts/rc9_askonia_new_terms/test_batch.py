"""Tests for rc9_askonia_new_terms classification, export, and roundtrip checks."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String

from .classifier import (
    ASKONIA_REL,
    build_rc8_donor_index,
    classify_askonia_rules,
    parse_csv_rules,
    report_summary_dict,
)
from .export import export_askonia_new_terms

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


class TestAskoniaClassifierUnit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.rc8_orig = self.root / 'rc8_orig.csv'
        self.rc8_loc = self.root / 'rc8_loc.csv'
        self.rc8_json = self.root / 'rc8_rules.json'

        rc8_orig_rows = [
            {
                'id': 'imoinuUmbraGoBackB',
                'trigger': 'DialogOptionSelected',
                'text': 'She nods.',
            },
            {
                'id': 'defaultOpenDialog',
                'trigger': 'PopulateOptions',
                'options': 'defaultLeave:Leave',
            },
            {
                'id': 'gaATGgateScanSummaryLuddic',
                'trigger': 'DialogOptionSelected',
                'options': 'gaATG_gateScanSummaryLuddic2:Continue',
            },
            {
                'id': 'gaFCFikenhildBioneB2',
                'trigger': 'DialogOptionSelected',
                'script': (
                    'AddTextSmall "Received comms ID for Finlay Siyavong" highlight'
                ),
            },
            {
                'id': 'gaDHOhookStart',
                'trigger': 'MarketPostDock',
                'script': 'Highlight "message for you"',
                'text': 'Your comms officer says "there is a message for you."',
                'options': 'gaDHO_hook0:"Patch it through to my TriPad."',
            },
            {
                'id': 'goToTheGABarEventOption',
                'trigger': 'AddBarEvents',
                'script': (
                    'AddBarEvent goToGA_barEvent "Talk to the academician" '
                    '"He waves you over." highlight'
                ),
            },
            {
                'id': 'greetingDiktatHostileWeaker',
                'trigger': 'OpenCommLink',
                'text': 'First line.\nOR\nSecond old line.',
            },
            {
                'id': 'lppHesperusInitiateContinue1',
                'trigger': 'DialogOptionSelected',
                'options': 'lpp_hesperusInitiateContinue2a:"Yes."',
            },
        ]
        rc8_loc_rows = [
            {
                'id': 'imoinuUmbraGoBackB',
                'trigger': 'DialogOptionSelected',
                'text': '她点了点头。',
            },
            {
                'id': 'defaultOpenDialog',
                'trigger': 'PopulateOptions',
                'options': 'defaultLeave:离开',
            },
            {
                'id': 'gaATGgateScanSummaryLuddic',
                'trigger': 'DialogOptionSelected',
                'options': 'gaATG_gateScanSummaryLuddic2:继续',
            },
            {
                'id': 'gaFCFikenhildBioneB2',
                'trigger': 'DialogOptionSelected',
                'script': 'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight',
            },
            {
                'id': 'gaDHOhookStart',
                'trigger': 'MarketPostDock',
                'script': 'Highlight "一条给您的讯息"',
                'text': '通讯军官说“有{一条给您的讯息}。”',
                'options': 'gaDHO_hook0:"帮我转到我的 TriPad 上。"',
            },
            {
                'id': 'goToTheGABarEventOption',
                'trigger': 'AddBarEvents',
                'script': (
                    'AddBarEvent goToGA_barEvent "和学者对话" "他朝你招手。" highlight'
                ),
            },
            {
                'id': 'greetingDiktatHostileWeaker',
                'trigger': 'OpenCommLink',
                'text': '第一行。\nOR\n第二行旧译。',
            },
            {
                'id': 'lppHesperusInitiateContinue1',
                'trigger': 'DialogOptionSelected',
                'options': 'lpp_hesperusInitiateContinue2a:"见过。"',
            },
        ]
        _write_rules_csv(self.rc8_orig, rc8_orig_rows)
        _write_rules_csv(self.rc8_loc, rc8_loc_rows)
        self.rc8_json.write_text(
            json.dumps(
                [
                    {'key': 'rules.csv#imoinuUmbraGoBackB$text', 'stage': 1},
                    {'key': 'rules.csv#defaultOpenDialog$options', 'stage': 5},
                ],
                ensure_ascii=False,
            ),
            encoding='utf-8',
        )

        self.settings = self.root / 'data/config/settings.json'
        self.settings.parent.mkdir(parents=True, exist_ok=True)
        self.settings.write_text(
            '{\n  # comment\n  "rules": [\n'
            '    "data/campaign/rules.csv",\n'
            '    "data/campaign/rules/askoniaCrisis2.csv"\n'
            '  ]\n}\n',
            encoding='utf-8',
        )
        self.main_csv = self.root / 'data/campaign/rules.csv'
        _write_rules_csv(
            self.main_csv, [{'id': 'mainRule1', 'trigger': 'PopulateOptions'}]
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_synthetic_classification_and_roundtrip(self) -> None:
        ask_csv = self.root / 'data/campaign/rules/askoniaCrisis2.csv'
        _write_rules_csv(
            ask_csv,
            [
                {'id': '#commentedRow', 'text': 'Should be ignored'},
                {'id': '', 'text': 'Empty id ignored'},
                {
                    'id': 'DEVtestRule',
                    'trigger': 'PopulateOptions',
                    'conditions': '$global.isDevMode',
                    'text': 'Dev only text',
                    'options': 'dev_childOpt:Dev child',
                },
                {
                    'id': 'ChildOnlyFromDev',
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == dev_childOpt',
                    'text': 'Unreachable in normal play',
                },
                {
                    'id': 'PostSDRreynardTalkHectorDev',
                    'trigger': 'PostSDRreynardTalkOpts',
                    'conditions': '$global.sddDevastationLevel > 3',
                    'text': 'Devastation rule must NOT be treated as dev.',
                },
                {
                    'id': 'SD7SstartHackHubPLNo',
                    'trigger': 'SD7SstartHackHub',
                    'script': (
                        'SetTooltip sd7s_hack "Denied tooltip.\\n\\nSecond line."'
                    ),
                },
                {
                    'id': 'SD7SstartHackHubPLno',
                    'trigger': 'SD7SstartHackHubPL',
                    'text': 'Not a member of the League.',
                },
                {
                    'id': 'ReusableTextAndOpts',
                    'trigger': 'DialogOptionSelected',
                    'script': (
                        'AddTextSmall "Received comms ID for Finlay Siyavong" highlight'
                    ),
                    'text': 'She nods.',
                    'options': 'defaultLeave:Leave',
                },
                {
                    'id': 'ReusableNavContinue',
                    'trigger': 'DialogOptionSelected',
                    'options': 'sd7s_step1-1:Continue',
                },
                {
                    'id': 'ContextSensitiveYes',
                    'trigger': 'DialogOptionSelected',
                    'options': 'sd7s_netiYes:"Yes."',
                },
                {
                    'id': 'MixedOptionAndOrText',
                    'trigger': 'OpenCommLink',
                    'text': 'First line.\nOR\nBrand new second line.',
                    'options': (
                        'defaultLeave:Leave\n'
                        'sd7s_newOpt:New choice\n'
                        '#commentedOpt:Hidden'
                    ),
                    'script': (
                        'SetShortcut cutCommLink "ESCAPE"\n'
                        'AddTextSmall "New notice" highlight'
                    ),
                },
                {
                    'id': 'TrickyScriptVariants',
                    'trigger': 'DialogOptionSelected',
                    'script': (
                        'AddText"    (No space before quote)" $color\n'
                        'AddTextSmall "\\"Broken trailing quote\\""\n'
                        'SetStoryOption opt1 1 stat1 general "Convinced official"\n'
                        'AddRaidObjective icon "Secure bay" HIGH 1000 Done true\n'
                        'SDR_CMD addSDInsurgentActivity $x "ACA insurgent activity"\n'
                        '$callPC = "commission-bearing guest 0" 0'
                    ),
                },
                {
                    'id': 'ExcludedScripts',
                    'trigger': 'DialogOptionSelected',
                    'script': (
                        'SetTextHighlights "20,000"\nSetShortcut closeBtn "ESCAPE"'
                    ),
                    'text': '* * *',
                    'options': '#commentOnly:Leave',
                },
                {
                    'id': 'PureCodeIdRule',
                    'trigger': 'DialogOptionSelected',
                    'script': (
                        'AddTextSmall "ANDRADA-PERSEUS" highlight\n'
                        'AddTextSmall "ANDRADA-HECTOR" highlight'
                    ),
                },
                {
                    'id': 'UnquotedHighlightRule',
                    'trigger': 'DialogOptionSelected',
                    'script': 'SetTextHighlights flashing',
                    'text': 'A flashing indicator.',
                },
                {
                    'id': 'ReusableBarRule',
                    'trigger': 'AddBarEvents',
                    'script': (
                        'AddBarEvent iscare_barEvent "Talk to the academician" '
                        '"He waves you over." highlight'
                    ),
                },
            ],
        )

        donors = build_rc8_donor_index(self.rc8_orig, self.rc8_loc, self.rc8_json)
        loader = parse_csv_rules(ask_csv, ASKONIA_REL)
        report = classify_askonia_rules(
            loader,
            donors,
            main_rules_ids={'mainRule1'},
            settings_path=self.settings,
        )

        self.assertEqual(report.comment_rows, 1)
        self.assertEqual(report.empty_id_rows, 1)
        self.assertEqual(report.active_rule_count, 14)
        self.assertEqual(report.dev_total_count, 2)
        self.assertEqual(report.non_dev_rule_count, 12)
        self.assertEqual(
            report.case_collision_pairs,
            (('SD7SstartHackHubPLNo', 'SD7SstartHackHubPLno'),),
        )

        keys = report.export_keys
        self.assertIn('askoniaCrisis2.csv#PostSDRreynardTalkHectorDev$text', keys)
        self.assertIn('askoniaCrisis2.csv#SD7SstartHackHubPLNo$script', keys)
        self.assertIn('askoniaCrisis2.csv#SD7SstartHackHubPLno$text', keys)
        self.assertIn('askoniaCrisis2.csv#ContextSensitiveYes$options', keys)
        self.assertIn('askoniaCrisis2.csv#MixedOptionAndOrText$text', keys)
        self.assertIn('askoniaCrisis2.csv#MixedOptionAndOrText$options', keys)
        self.assertIn('askoniaCrisis2.csv#MixedOptionAndOrText$script', keys)
        self.assertIn('askoniaCrisis2.csv#TrickyScriptVariants$script', keys)
        self.assertIn('askoniaCrisis2.csv#UnquotedHighlightRule$script', keys)

        self.assertNotIn('askoniaCrisis2.csv#DEVtestRule$text', keys)
        self.assertNotIn('askoniaCrisis2.csv#ChildOnlyFromDev$text', keys)
        self.assertNotIn('askoniaCrisis2.csv#ReusableTextAndOpts$text', keys)
        self.assertNotIn('askoniaCrisis2.csv#ReusableTextAndOpts$options', keys)
        self.assertNotIn('askoniaCrisis2.csv#ReusableTextAndOpts$script', keys)
        self.assertNotIn('askoniaCrisis2.csv#ReusableNavContinue$options', keys)
        self.assertNotIn('askoniaCrisis2.csv#ExcludedScripts$script', keys)
        self.assertNotIn('askoniaCrisis2.csv#ExcludedScripts$text', keys)
        self.assertNotIn('askoniaCrisis2.csv#ExcludedScripts$options', keys)
        self.assertNotIn('askoniaCrisis2.csv#PureCodeIdRule$script', keys)
        self.assertNotIn('askoniaCrisis2.csv#ReusableBarRule$script', keys)

        # Verify TEMP export and ^n roundtrip
        out_dir = Path(tempfile.gettempdir()) / f'rc9-askonia-unit-{self.root.name}'
        self.addCleanup(
            lambda: (
                out_dir.exists()
                and __import__('shutil').rmtree(out_dir, ignore_errors=True)
            )
        )
        draft, _, exported = export_askonia_new_terms(
            stock=ask_csv,
            output=out_dir,
            main_rules=self.main_csv,
            settings=self.settings,
            rc8_orig=self.rc8_orig,
            rc8_loc=self.rc8_loc,
            rc8_json=self.rc8_json,
        )
        self.assertTrue(draft.is_file())
        pl_no = next(
            e
            for e in exported
            if e.key == 'askoniaCrisis2.csv#SD7SstartHackHubPLNo$script'
        )
        self.assertIn('^n^n', pl_no.original)
        self.assertEqual(pl_no.stage, 0)
        self.assertEqual(pl_no.translation, '')
        self.assertTrue(pl_no.context.startswith('版本：0.98.5a-RC9 '))

        # Verify CsvFile update_strings + save_file roundtrips ^n back to literal \n
        rt_csv = out_dir / 'rt.csv'
        rt_csv.write_bytes(ask_csv.read_bytes())
        rt_loader = CsvFile(
            Path(ASKONIA_REL),
            'id',
            {'text', 'options', 'script'},
            original_path=ask_csv,
            translation_path=rt_csv,
        )
        rt_loader.update_strings(
            [
                String(
                    pl_no.key,
                    pl_no.original,
                    pl_no.original.replace('Second line.', '第二行。'),
                    1,
                    f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：askoniaCrisis2.csv\n行：00001',
                )
            ]
        )
        rt_loader.save_file()
        self.assertIn('第二行。', rt_csv.read_text(encoding='utf-8'))
        self.assertIn('\\n\\n', rt_csv.read_text(encoding='utf-8'))


@unittest.skipUnless(STOCK_ASKONIA.is_file(), '缺少本地 RC9 游戏目录')
class TestAskoniaRc9Integration(unittest.TestCase):
    def test_stock_askonia_partition_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / 'askonia-export'
            draft, report, exported = export_askonia_new_terms(
                stock=STOCK_ASKONIA,
                output=out_dir,
                main_rules=STOCK_MAIN,
                settings=STOCK_SETTINGS,
            )
            summary = report_summary_dict(report)
            self.assertEqual(summary['total_csv_rows'], 6124)
            self.assertEqual(summary['comment_rows'], 357)
            self.assertEqual(summary['empty_id_rows'], 253)
            self.assertEqual(summary['active_rule_count'], 5514)
            self.assertEqual(summary['dev_total_count'], 273)
            self.assertEqual(summary['non_dev_rule_count'], 5241)
            self.assertEqual(len(exported), 6410)
            self.assertEqual(
                summary['case_collision_pairs'],
                [['SD7SstartHackHubPLNo', 'SD7SstartHackHubPLno']],
            )
            self.assertEqual(summary['literal_backslash_n_count'], 24)
            self.assertEqual(summary['or_text_count'], 18)

            exported_keys = {e.key for e in exported}
            self.assertIn(
                'askoniaCrisis2.csv#SD7SstartHackHubPLNo$script', exported_keys
            )
            self.assertIn('askoniaCrisis2.csv#SD7SstartHackHubPLno$text', exported_keys)
            self.assertIn('askoniaCrisis2.csv#SD7ScaTalkAskLeo$script', exported_keys)
            self.assertIn(
                'askoniaCrisis2.csv#SD7SqarasVisitAgentComms2$script', exported_keys
            )
            self.assertIn(
                'askoniaCrisis2.csv#PostSDRreynardTalkHectorDev$text', exported_keys
            )
            self.assertNotIn(
                'askoniaCrisis2.csv#SD7SstartNeedToKnow1$script', exported_keys
            )
            self.assertNotIn(
                'askoniaCrisis2.csv#SD7SfortunaSiyavong3$text', exported_keys
            )
            self.assertNotIn('askoniaCrisis2.csv#SDRraoMessage$text', exported_keys)
            self.assertNotIn('askoniaCrisis2.csv#SDRraoMessage$script', exported_keys)
            self.assertTrue((out_dir / 'checklists/reusable_items.tsv').is_file())
            self.assertTrue((out_dir / 'checklists/mixed_items.tsv').is_file())
            self.assertTrue((out_dir / 'checklists/hard_display_items.tsv').is_file())
            self.assertEqual(len(CsvFile.read_json_strings(draft)), 6410)


if __name__ == '__main__':
    unittest.main()

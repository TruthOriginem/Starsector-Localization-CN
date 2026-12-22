"""Unit and real-data integration tests for rc9_askonia_navigation."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile

from .audit import (
    DEFAULT_RC8_JSON,
    DEFAULT_RC8_LOC,
    DEFAULT_RC8_ORIG,
    audit_tier2_navigation,
    export_navigation_audit,
)
from .native import _apply_candidates_isolated, verify_native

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


class TestAskoniaNavigationUnit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.rc8_orig = self.root / 'rc8_orig.csv'
        self.rc8_loc = self.root / 'rc8_loc.csv'
        self.rc8_json = self.root / 'rc8_rules.json'
        self.stock = self.root / 'data/campaign/rules/askoniaCrisis2.csv'
        self.main_rules = self.root / 'data/campaign/rules.csv'
        self.settings = self.root / 'data/config/settings.json'
        self.checklist = self.root / 'reusable_items.json'

        rc8_orig_rows = [
            {
                'id': 'donorContinueS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_c:Continue',
            },
            {
                'id': 'donorContinueS1Outlier',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_c1:Continue',
            },
            {
                'id': 'donorCutCommsS1',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_cc1:Cut the comms',
            },
            {
                'id': 'donorCutCommsS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_cc5:Cut the comms',
            },
            {
                'id': 'donorCutCommLinkS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_ccl:Cut the comm link',
            },
            {
                'id': 'donorCutLinkS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_cl:Cut the link',
            },
            {
                'id': 'donorLeaveS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_lv:Leave',
            },
            {
                'id': 'donorCommDirS5',
                'trigger': 'DialogOptionSelected',
                'options': '1:marketCommDir:Open the comm directory',
            },
            {
                'id': 'donorTripadS1',
                'trigger': 'MarketPostDock',
                'options': 'gaDHO_hook0:"Patch it through to my TriPad."',
            },
            {
                'id': 'donorCloseInterfaceS1',
                'trigger': 'DialogOptionSelected',
                'options': 'lke_virensComms2:Close the comms interface',
            },
        ]
        rc8_loc_rows = [
            {
                'id': 'donorContinueS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_c:继续',
            },
            {
                'id': 'donorContinueS1Outlier',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_c1:继续。',
            },
            {
                'id': 'donorCutCommsS1',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_cc1:切断通讯',
            },
            {
                'id': 'donorCutCommsS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_cc5:切断通讯',
            },
            {
                'id': 'donorCutCommLinkS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_ccl:切断通讯链接',
            },
            {
                'id': 'donorCutLinkS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_cl:切断通讯链接',
            },
            {
                'id': 'donorLeaveS5',
                'trigger': 'DialogOptionSelected',
                'options': 'opt_lv:离开',
            },
            {
                'id': 'donorCommDirS5',
                'trigger': 'DialogOptionSelected',
                'options': '1:marketCommDir:打开通讯目录',
            },
            {
                'id': 'donorTripadS1',
                'trigger': 'MarketPostDock',
                'options': 'gaDHO_hook0:"帮我转到我的 TriPad 上。"',
            },
            {
                'id': 'donorCloseInterfaceS1',
                'trigger': 'DialogOptionSelected',
                'options': 'lke_virensComms2:关闭通信界面',
            },
        ]
        _write_rules_csv(self.rc8_orig, rc8_orig_rows)
        _write_rules_csv(self.rc8_loc, rc8_loc_rows)

        stages = {
            'donorContinueS5': 5,
            'donorContinueS1Outlier': 1,
            'donorCutCommsS1': 1,
            'donorCutCommsS5': 5,
            'donorCutCommLinkS5': 5,
            'donorCutLinkS5': 5,
            'donorLeaveS5': 5,
            'donorCommDirS5': 5,
            'donorTripadS1': 1,
            'donorCloseInterfaceS1': 1,
        }
        pt_entries = [
            {
                'key': f'rules.csv#{orig["id"]}$options',
                'original': orig['options'],
                'translation': loc['options'],
                'stage': stages[orig['id']],
                'context': '',
            }
            for orig, loc in zip(rc8_orig_rows, rc8_loc_rows, strict=True)
        ]
        self.rc8_json.write_text(
            json.dumps(pt_entries, ensure_ascii=False, indent=2), encoding='utf-8'
        )

        stock_rows = [
            {
                'id': 'rc9ContPrio',
                'trigger': 'DialogOptionSelected',
                'options': '2:rc9_cont:Continue',
            },
            {
                'id': 'rc9ContTrailingNewline',
                'trigger': 'DialogOptionSelected',
                'options': 'sd7s_gaEndTalkHercOut1:Continue\r\n',
                'script': 'SetTooltip "a" "line1\\n\\nline2"',
            },
            {
                'id': 'rc9CutComms',
                'trigger': 'DialogOptionSelected',
                'options': 'rc9_cut:Cut the comms',
            },
            {
                'id': 'rc9CutCommLink',
                'trigger': 'DialogOptionSelected',
                'options': 'rc9_ccl:Cut the comm link',
            },
            {
                'id': 'rc9CutLink',
                'trigger': 'DialogOptionSelected',
                'options': 'sd7s_hercToOwnAskDone:Cut the link',
            },
            {
                'id': 'rc9Leave',
                'trigger': 'DialogOptionSelected',
                'options': 'cutCommLinkNoText:Leave',
            },
            {
                'id': 'rc9CommDir',
                'trigger': 'DialogOptionSelected',
                'options': 'marketCommDir:Open the comm directory',
            },
            {
                'id': 'rc9Tripad',
                'trigger': 'MarketPostDock',
                'options': 'sdr_raoMessage2:"Patch it through to my TriPad."',
            },
            {
                'id': 'rc9CloseInterface',
                'trigger': 'DialogOptionSelected',
                'options': 'defaultBack:Close the comms interface',
            },
            {
                'id': 'rc9Untouched',
                'trigger': 'DialogOptionSelected',
                'text': 'Some new dialogue.',
                'options': 'rc9_custom:Ask something else',
            },
        ]
        _write_rules_csv(self.stock, stock_rows)
        _write_rules_csv(
            self.main_rules,
            [{'id': 'mainRule1', 'trigger': 'PopulateOptions', 'options': 'x:Leave'}],
        )
        self.settings.parent.mkdir(parents=True, exist_ok=True)
        self.settings.write_text(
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

        checklist_items = []
        for row in stock_rows[:-1]:
            rid = row['id']
            checklist_items.append(
                {
                    'key': f'askoniaCrisis2.csv#{rid}$options',
                    'rule_id': rid,
                    'field': 'options',
                    'category': 'options_nav_label_rc8',
                    'disposition': 'exclude_reusable_tier2',
                    'rc9_original': row['options'].replace('\r\n', '\n'),
                }
            )
        self.checklist.write_text(
            json.dumps(checklist_items, ensure_ascii=False, indent=2), encoding='utf-8'
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_reviewed_filtering_preserves_id_prio_order_and_ctrl_chars(self) -> None:
        out_dir = self.root / 'out_audit'
        cand_json, report, entries = export_navigation_audit(
            stock=self.stock,
            output=out_dir,
            rc8_json=self.rc8_json,
            rc8_orig=self.rc8_orig,
            rc8_loc=self.rc8_loc,
            reusable_checklist=self.checklist,
            main_rules=self.main_rules,
            settings=self.settings,
        )

        self.assertEqual(report.total_tier2_count, 9)
        self.assertEqual(len(report.reusable_items), 7)
        self.assertEqual(len(report.review_items), 2)
        self.assertEqual(len(entries), 7)
        self.assertTrue(cand_json.is_file())

        by_id = {item.rule_id: item for item in report.reusable_items}
        # Priority prefix preserved
        self.assertEqual(by_id['rc9ContPrio'].candidate_translation, '2:rc9_cont:继续')
        self.assertEqual(by_id['rc9ContPrio'].priority, '2')
        # Trailing newline preserved
        self.assertEqual(
            by_id['rc9ContTrailingNewline'].candidate_translation,
            'sd7s_gaEndTalkHercOut1:继续\n',
        )
        # Stage 5 donor chosen over Stage 1 donor for Cut the comms
        self.assertEqual(
            by_id['rc9CutComms'].donor_key, 'rules.csv#donorCutCommsS5$options'
        )
        self.assertEqual(by_id['rc9CutComms'].donor_stage, 5)
        # Matching option_id preferred for Open the comm directory
        self.assertEqual(
            by_id['rc9CommDir'].donor_key, 'rules.csv#donorCommDirS5$options'
        )
        self.assertEqual(
            by_id['rc9CommDir'].candidate_translation, 'marketCommDir:打开通讯目录'
        )

        # Review items: TriPad and Close the comms interface (stage 1 only)
        review_ids = [r.rule_id for r in report.review_items]
        self.assertEqual(review_ids, ['rc9Tripad', 'rc9CloseInterface'])
        self.assertIn('通信', report.review_items[1].reason)

        # Order matches checklist order
        self.assertEqual(
            [r.rule_id for r in report.reusable_items],
            [
                'rc9ContPrio',
                'rc9ContTrailingNewline',
                'rc9CutComms',
                'rc9CutCommLink',
                'rc9CutLink',
                'rc9Leave',
                'rc9CommDir',
            ],
        )

        # Isolated writeback, idempotency, and ^n / \r\n preservation
        iso_core = self.root / 'iso_core'
        iso_csv = _apply_candidates_isolated(
            stock=self.stock,
            main_rules=self.main_rules,
            settings=self.settings,
            candidate_entries=entries,
            isolated_core=iso_core,
        )
        raw_bytes = iso_csv.read_bytes()
        self.assertIn(b'sd7s_gaEndTalkHercOut1:\xe7\xbb\xa7\xe7\xbb\xad\r\n', raw_bytes)
        self.assertIn(b'SetTooltip ""a"" ""line1\\n\\nline2""', raw_bytes)

        # Untouched & review cells remained stock
        readback = CsvFile(
            Path('data/campaign/rules/askoniaCrisis2.csv'),
            'id',
            {'text', 'options', 'script'},
            original_path=self.stock,
            translation_path=iso_csv,
        )
        self.assertEqual(
            readback.translation_id_data[('rc9Tripad',)]['options'],
            'sdr_raoMessage2:"Patch it through to my TriPad."',
        )
        self.assertEqual(
            readback.translation_id_data[('rc9Untouched',)]['options'],
            'rc9_custom:Ask something else',
        )

    def test_conflicting_stage5_donors_sent_to_review(self) -> None:
        pt_entries = json.loads(self.rc8_json.read_text(encoding='utf-8'))
        pt_entries.append(
            {
                'key': 'rules.csv#donorLeaveConflictS5$options',
                'original': 'opt_lv2:Leave',
                'translation': 'opt_lv2:告别',
                'stage': 5,
                'context': '',
            }
        )
        self.rc8_json.write_text(
            json.dumps(pt_entries, ensure_ascii=False, indent=2), encoding='utf-8'
        )
        report, _ = audit_tier2_navigation(
            stock=self.stock,
            rc8_json=self.rc8_json,
            rc8_orig=None,
            rc8_loc=None,
            reusable_checklist=self.checklist,
            main_rules=self.main_rules,
            settings=self.settings,
        )
        self.assertEqual(len(report.reusable_items), 6)
        self.assertEqual(len(report.review_items), 3)
        leave_rev = next(r for r in report.review_items if r.rule_id == 'rc9Leave')
        self.assertIn('多译文歧义', leave_rev.reason)

    def test_rejects_non_temp_and_existing_output(self) -> None:
        with self.assertRaises(ValueError):
            export_navigation_audit(
                stock=self.stock,
                output=Path('para_tranz/output/illegal_nav_out'),
                rc8_json=self.rc8_json,
                rc8_orig=self.rc8_orig,
                rc8_loc=self.rc8_loc,
                reusable_checklist=self.checklist,
                main_rules=self.main_rules,
                settings=self.settings,
            )
        existing = self.root / 'already_exists'
        existing.mkdir()
        with self.assertRaises(ValueError):
            export_navigation_audit(
                stock=self.stock,
                output=existing,
                rc8_json=self.rc8_json,
                rc8_orig=self.rc8_orig,
                rc8_loc=self.rc8_loc,
                reusable_checklist=self.checklist,
                main_rules=self.main_rules,
                settings=self.settings,
            )


class TestAskoniaNavigationRealIntegration(unittest.TestCase):
    @unittest.skipUnless(
        STOCK_ASKONIA.is_file() and DEFAULT_RC8_JSON.is_file(),
        '需要本机 RC9 游戏目录与 RC8 词条',
    )
    def test_real_data_isolated_write_and_native_joint_load(self) -> None:
        with tempfile.TemporaryDirectory(prefix='rc9-nav-test-') as tmp_dir:
            out_dir = Path(tmp_dir) / 'run'
            result_root = verify_native(
                stock=STOCK_ASKONIA,
                output=out_dir,
                rc8_json=DEFAULT_RC8_JSON,
                rc8_orig=DEFAULT_RC8_ORIG,
                rc8_loc=DEFAULT_RC8_LOC,
                main_rules=STOCK_MAIN,
                settings=STOCK_SETTINGS,
            )
            summary = json.loads(
                (result_root / 'checklists/summary.json').read_text(encoding='utf-8')
            )
            self.assertEqual(summary['total_tier2_count'], 633)
            self.assertEqual(summary['reusable_count'], 624)
            self.assertEqual(summary['review_count'], 9)
            self.assertEqual(
                summary['control_char_items'],
                ['askoniaCrisis2.csv#SD7SgaEndTalkHercHubBairdBsel$options'],
            )
            native_result = json.loads(
                (result_root / 'native_verify/result.json').read_text(encoding='utf-8')
            )
            self.assertIn('readback=OK', native_result['marker'])
            native_log = (result_root / 'native_verify/native.log').read_text(
                encoding='utf-8'
            )
            self.assertIn(
                'combined=16141; askonia=5514; reusable=624; review=9', native_log
            )


if __name__ == '__main__':
    unittest.main()

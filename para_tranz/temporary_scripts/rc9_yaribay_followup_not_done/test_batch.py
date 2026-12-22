"""Unit tests for #9806 YaribayFollowupNotDone$options not_loaded candidate."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    YARIBAY_FOLLOWUP_NAG_CONTROLS,
    YARIBAY_FOLLOWUP_RETIRED_RULE,
    YARIBAY_FOLLOWUP_SHARED_EXITS,
    YARIBAY_FOLLOWUP_SUCCESSOR_RULE,
    known_closures,
    rule_key,
    verify_yaribay_followup_not_done_retirement,
)
from para_tranz.temporary_scripts.rc9_yaribay_followup_not_done import replay


class Yaribay9806CandidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = {
            YARIBAY_FOLLOWUP_SUCCESSOR_RULE: dict(YARIBAY_FOLLOWUP_NAG_CONTROLS)
            | {'text': 'Stock nag', 'options': ''},
            'HorusGreetingDefault': {
                'id': 'HorusGreetingDefault',
                'trigger': 'PickGreeting',
                'conditions': '$id == horus_yaribay score:1000\nFireBest SetPLtitle',
                'script': 'ShowPersonVisual\nFireAll PopulateOptions',
                'text': 'Stock greeting',
                'options': '',
                'notes': '',
            },
        }
        self.overlay = {k: dict(v) for k, v in self.stock.items()}
        for rid, spec in YARIBAY_FOLLOWUP_SHARED_EXITS.items():
            base = {
                'id': spec['id'],
                'trigger': spec['trigger'],
                'conditions': spec['conditions'],
                'script': spec['script'],
                'text': spec['text'],
                'notes': spec['notes'],
            }
            self.stock[rid] = base | {'options': spec['stock_options']}
            self.overlay[rid] = base | {'options': spec['overlay_options']}
        self.receipts = {
            rule_key('convOptionLeave', 'options'),
            rule_key('convOptionLeavePolite', 'options'),
        }

    def test_no_hardcoded_user_temp_paths(self) -> None:
        pkg_dir = Path(replay.__file__).resolve().parent
        this_file = Path(__file__).resolve()
        for path in pkg_dir.iterdir():
            if (
                path.is_file()
                and path.resolve() != this_file
                and path.suffix in ('.py', '.java')
            ):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('AppData\\Local\\Temp', text)
                self.assertNotIn('AppData/Local/Temp', text)
                self.assertNotIn('C:\\Users\\', text)

    def test_expected_summary_delta_matches_model(self) -> None:
        derived = replay._derive_expected_summary(
            copy.deepcopy(replay.EXPECTED_BASELINE_SUMMARY)
        )
        self.assertEqual(derived['total'], 17847)
        self.assertEqual(derived['write_receipts'], 16421)
        self.assertEqual(derived['dispositions']['verified_write'], 16417)
        self.assertEqual(derived['dispositions']['not_loaded'], 28)
        self.assertEqual(derived['dispositions']['covered_alias'], 9)
        self.assertEqual(derived['dispositions']['retain_rc9'], 1)
        self.assertEqual(derived['dispositions']['pending'], 1392)
        self.assertEqual(
            derived['pending_inventory_status']['same_key_same_source_candidate'], 649
        )
        self.assertEqual(
            derived['pending_inventory_status']['review_rule_action_or_markup'], 443
        )
        self.assertEqual(derived['pending_inventory_status']['changed_source'], 249)
        self.assertEqual(derived['pending_inventory_status']['missing_key'], 51)

    def test_targeted_controls_pass_on_valid_fixture(self) -> None:
        summary = replay._verify_targeted_controls(
            self.stock, self.overlay, self.receipts
        )
        self.assertEqual(summary, {'positive_controls': 1, 'negative_controls': 8})

    def test_rejects_empty_new_cell_written_as_translation(self) -> None:
        closures = known_closures()
        bad_receipts = self.receipts | {
            rule_key(YARIBAY_FOLLOWUP_SUCCESSOR_RULE, 'options')
        }
        with self.assertRaisesRegex(ValueError, '空新格'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, self.overlay, bad_receipts, closures=closures
            )

        bad_overlay = {k: dict(v) for k, v in self.overlay.items()}
        bad_overlay[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['options'] = (
            'cutCommLink:切断通讯链接'
        )
        with self.assertRaisesRegex(ValueError, '局部退出'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, bad_overlay, self.receipts, closures=closures
            )

        # Retired old key must never appear in receipts.
        with self.assertRaisesRegex(ValueError, '不得写入回执'):
            verify_yaribay_followup_not_done_retirement(
                self.stock,
                self.overlay,
                self.receipts | {rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options')},
                closures=closures,
            )

"""Unit and negative tests for rule_gapz_rc9.py."""

import os
import unittest
from pathlib import Path

from para_tranz.temporary_scripts import rule_gapz_rc9 as gapz
from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

REPO = Path(__file__).resolve().parents[2]


class TestRuleGaPzRc9(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = Path(os.environ.get('TEMP', '/nonexistent'))
        cls.baseline = cls.temp / 'rc9-lpphook-integrated-e160fd82/verified-14100'
        cls.stock_csv = (
            cls.temp
            / 'starsector-rc9-method-review-20261209/smoke-windows-lantinghei'
            / 'starsector-core/data/campaign/rules.csv'
        )
        if not cls.baseline.exists() or not cls.stock_csv.exists():
            raise unittest.SkipTest('RC9 isolated fixtures unavailable')
        cls.base_raw = read_rules_file(cls.baseline / 'overlay/data/campaign/rules.csv')
        cls.stock_raw = read_rules_file(cls.stock_csv)
        cls.rc8_raw = read_rules_file(REPO / 'original/data/campaign/rules.csv')
        cls.donor_raw = read_rules_file(REPO / 'localization/data/campaign/rules.csv')
        cls.base_rows = rule_rows(cls.base_raw)
        cls.stock_rows = rule_rows(cls.stock_raw)
        cls.rc8_rows = rule_rows(cls.rc8_raw)
        cls.donor_rows = rule_rows(cls.donor_raw)
        cls.dispositions = gapz.read_dispositions()
        cls.approvals = gapz.read_manifest()

    def test_58_dispositions_and_33_approvals_counts(self) -> None:
        self.assertEqual(len(self.dispositions), 58)
        self.assertEqual(len(self.approvals), 33)
        self.assertEqual(
            sum(1 for d in self.dispositions if d.disposition == 'hold_review'), 25
        )
        self.assertFalse(any(d.disposition == 'not_loaded' for d in self.dispositions))
        self.assertIn(
            'rules.csv#gaPZDiktatEncounterOnlyZig2$text',
            {
                d.key
                for d in self.dispositions
                if d.inventory_status == 'changed_source'
            },
        )

    def test_apply_manifest_exact_33_and_idempotent(self) -> None:
        patched_raw, changes, already = gapz.apply_manifest(
            self.base_raw, self.stock_rows, self.base_rows, self.approvals
        )
        self.assertEqual(len(changes), 33)
        self.assertEqual(already, [])
        patched_rows = rule_rows(patched_raw)
        diff_cells = {
            (rid, field)
            for rid in self.base_rows
            for field in self.base_rows[rid]
            if self.base_rows[rid][field] != patched_rows[rid][field]
        }
        self.assertEqual(diff_cells, {(a.rule_id, a.field) for a in self.approvals})

        again_raw, again_changes, again_already = gapz.apply_manifest(
            patched_raw, self.stock_rows, patched_rows, self.approvals
        )
        self.assertEqual(again_raw, patched_raw)
        self.assertEqual(again_changes, [])
        self.assertEqual(len(again_already), 33)

    def test_negative_rejects_script_control_mutation(self) -> None:
        with self.assertRaises(ReviewRequired):
            gapz.verify_script_display(
                'gaPZ_cottonLight',
                '$player.gotBookOfLuddFromCotton = true\n'
                'AddTextSmall "Received Brother Cotton\'s Book of Ludd" highlight\n'
                'FireBest GAPZCottonSelCont4',
                '$player.gotBookOfLuddFromCotton = false\n'
                'AddTextSmall "获得了 Cotton 修士的卢德之书" highlight\n'
                'FireBest GAPZCottonSelCont4',
            )
        with self.assertRaises(ReviewRequired):
            gapz.verify_script_display(
                'gaPZ_cotton',
                'unset $global.gaPZ_brotherCottonEncounter\n'
                'FireBest BarShuttleDownPrintDesc\n'
                'FireBest BarPrintDesc\n'
                'BarCMD playAmbience\n'
                'AddText "abc"',
                'unset $global.gaPZ_brotherCottonEncounter\n'
                'FireBest BarShuttleDownPrintDesc\n'
                'FireBest BarPrintDesc\n'
                'BarCMD stopAmbience\n'
                'AddText "甲乙丙"',
            )

    def test_negative_rejects_held_key_injection(self) -> None:
        # A held key cannot be forced into approvals.
        held = next(d for d in self.dispositions if d.rule_id == 'gaPZ_sellFakes')
        bad_approval = gapz.ApprovedMigration(
            key=held.key,
            rule_id=held.rule_id,
            field=held.field,
            cluster=held.cluster,
            inventory_status=held.inventory_status,
            rc9_stock=held.rc9_stock,
            candidate=held.rc8_zh,
            rationale='forced',
        )
        with self.assertRaises(ReviewRequired):
            gapz.guard_baseline(
                self.stock_rows,
                self.base_rows,
                self.rc8_rows,
                self.donor_rows,
                set(),
                [bad_approval],
                self.dispositions,
            )


if __name__ == '__main__':
    unittest.main()

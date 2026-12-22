"""Isolated unit tests for the third 40-item same-source rules.csv $text batch."""

from __future__ import annotations

import copy
import csv
import io
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    known_closures,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    load_manifest as load_review20_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.manifest import (
    load_manifest as load_74_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import (
    FORBIDDEN_INDEXES,
    load_text40_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.patcher import (
    apply_text40_subset,
)
from para_tranz.temporary_scripts.rc9_rules_display_text_second40.manifest import (
    load_second40_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    check_rule_text,
    repair_person_token_case,
    rule_rows,
)

from . import replay
from .guards import EXPECTED_HOPS, verify_canonical_binding, verify_third40_text_overlay
from .manifest import (
    APPROVED_EXACT_INDEXES,
    APPROVED_INDEXES,
    CASE_REPAIRED_INDEXES,
    CN_OMISSION_HELD_INDEXES,
    EVIDENCE_TSV,
    EXPECTED_INDEXES,
    MIXED_CASE_HELD_INDEXES,
    OTHER_HELD_INDEXES,
    OVERLAP_HELD_INDEXES,
    load_third40_manifest,
)

CSV_FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def _render_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator='\r\n')
    writer.writeheader()
    for row in rows.values():
        writer.writerow({k: row[k].replace('\n', '\r\n') for k in CSV_FIELDS})
    return buf.getvalue()


class Rc9RulesDisplayTextThird40Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_third40_manifest()

    def test_manifest_partition_disjointness_and_strict_rule_guard(self) -> None:
        self.assertEqual({a.index for a in self.manifest.approved}, APPROVED_INDEXES)
        self.assertEqual(
            {a.index for a in self.manifest.exact_approved}, APPROVED_EXACT_INDEXES
        )
        self.assertEqual(
            {a.index for a in self.manifest.case_repaired}, CASE_REPAIRED_INDEXES
        )
        self.assertEqual(len(self.manifest.approved), 12)
        self.assertEqual(len(self.manifest.exact_approved), 8)
        self.assertEqual(len(self.manifest.case_repaired), 4)
        self.assertEqual(len(self.manifest.held), 28)

        all_indexes = tuple(
            sorted(
                [
                    *(a.index for a in self.manifest.approved),
                    *(h.index for h in self.manifest.held),
                ]
            )
        )
        self.assertEqual(all_indexes, EXPECTED_INDEXES)
        self.assertEqual(
            {h.index for h in self.manifest.held},
            OVERLAP_HELD_INDEXES | CN_OMISSION_HELD_INDEXES | OTHER_HELD_INDEXES,
        )
        for forbidden in FORBIDDEN_INDEXES:
            self.assertNotIn(forbidden, all_indexes)

        batch74 = load_74_manifest()
        text40 = load_text40_manifest()
        review20 = load_review20_manifest()
        second40 = load_second40_manifest()
        prior_keys = (
            {i.canonical_key for i in batch74.approved_items}
            | {i.canonical_key for i in batch74.held_items}
            | text40.approved_keys
            | text40.held_keys
            | review20.approved_keys
            | review20.retired_keys
            | review20.held_keys
            | second40.approved_keys
            | second40.held_keys
        )
        self.assertTrue(self.manifest.approved_keys.isdisjoint(prior_keys))
        self.assertTrue(self.manifest.held_keys.isdisjoint(prior_keys))

        closures = known_closures()
        for key in self.manifest.approved_keys | self.manifest.held_keys:
            self.assertNotIn(key, closures)
            self.assertNotIn(key, RELOCATED)

        # Ensure check_rule_text was not globally relaxed for the 7 CN-omission holds.
        self.assertEqual(len(self.manifest.cn_omission_held), 7)
        for cn_hold in self.manifest.cn_omission_held:
            self.assertIsNotNone(
                check_rule_text(cn_hold.rc9_target, cn_hold.old_translation)
            )

        # Ensure mixed-case holds (#4073/#4074/#4076/#4081/#4083) and #2889
        # fail both check_rule_text and repair_person_token_case.
        self.assertEqual(
            {h.index for h in self.manifest.mixed_case_held},
            MIXED_CASE_HELD_INDEXES | {2889},
        )
        for mixed_hold in self.manifest.mixed_case_held:
            self.assertIsNotNone(
                check_rule_text(mixed_hold.rc9_target, mixed_hold.old_translation)
            )
            self.assertIsNone(
                repair_person_token_case(
                    mixed_hold.rc9_target, mixed_hold.old_translation, ''
                )
            )

    def test_manifest_rejects_injected_held_or_mixed_case_or_forbidden(self) -> None:
        with EVIDENCE_TSV.open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f, delimiter='\t'))
            fieldnames = list(rows[0].keys())

        with tempfile.TemporaryDirectory() as td:
            bad_tsv = Path(td) / 'bad.tsv'

            # Promote #2502 CN-omission held entry to approved.
            bad_rows = [dict(r) for r in rows]
            for r in bad_rows:
                if r['canonical_index_zero_based'] == '2502':
                    r['disposition'] = 'exact_approved_for_isolated'
            with bad_tsv.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(
                    f, fieldnames=fieldnames, delimiter='\t', lineterminator='\n'
                )
                w.writeheader()
                w.writerows(bad_rows)
            with self.assertRaises(ValueError):
                load_third40_manifest(bad_tsv)

            # Promote #4074 mixed-case held entry to person_case_repaired.
            bad_rows_case = [dict(r) for r in rows]
            for r in bad_rows_case:
                if r['canonical_index_zero_based'] == '4074':
                    r['disposition'] = 'person_case_repaired_for_isolated'
            with bad_tsv.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(
                    f, fieldnames=fieldnames, delimiter='\t', lineterminator='\n'
                )
                w.writeheader()
                w.writerows(bad_rows_case)
            with self.assertRaises(ValueError):
                load_third40_manifest(bad_tsv)

            # Inject forbidden index #498.
            bad_rows2 = [dict(r) for r in rows]
            bad_rows2[0]['canonical_index_zero_based'] = '498'
            with bad_tsv.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(
                    f, fieldnames=fieldnames, delimiter='\t', lineterminator='\n'
                )
                w.writeheader()
                w.writerows(bad_rows2)
            with self.assertRaises(ValueError):
                load_third40_manifest(bad_tsv)

    def test_patcher_and_audit_guard_controls(self) -> None:
        stock_rows: dict[str, dict[str, str]] = {}
        inventory: dict[tuple[str, str, str], Candidate] = {}
        max_idx = max(EXPECTED_INDEXES)
        canonical: list[list[object]] = [
            ['csv', RULES, f'pad#{i}', 'same', 'a', 'b', 'a']
            for i in range(max_idx + 1)
        ]
        mapped: list[dict[str, object]] = [
            {
                'kind': 'csv',
                'path': RULES,
                'key': f'pad#{i}',
                'status': 'same',
                'source': 'a',
                'translation': 'b',
                'target': 'a',
                'resolution': {
                    'status': 'pending',
                    'target': None,
                    'additional_targets': [],
                },
            }
            for i in range(max_idx + 1)
        ]

        hops_seen: set[str] = set()
        for item in self.manifest.approved:
            script, hops = EXPECTED_HOPS[item.rule_id]
            hops_seen.update(hops)
            options = (
                'bffi_onBoardEndPLhostile3a:"ok1"\n'
                'bffi_onBoardEndPLhostile3b:"ok2"\n'
                'bffi_onBoardEndPLhostile3c:"ok3"'
                if item.rule_id == 'BFFIonBoardEndHostilePL2'
                else ''
            )
            stock_rows[item.rule_id] = {
                'id': item.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == test',
                'script': script,
                'text': item.rc9_target,
                'options': options,
                'notes': '',
            }
            inventory[item.canonical_key] = Candidate(
                'csv',
                RULES,
                item.key,
                'same_key_same_source_candidate',
                item.old_source,
                item.old_translation,
                item.rc9_target,
            )
            canonical[item.index] = [
                'csv',
                RULES,
                item.key,
                'same_key_same_source_candidate',
                item.old_source,
                item.old_translation,
                item.rc9_target,
            ]
            mapped[item.index] = {
                'kind': 'csv',
                'path': RULES,
                'key': item.key,
                'status': 'same_key_same_source_candidate',
                'source': item.old_source,
                'translation': item.old_translation,
                'target': item.rc9_target,
                'resolution': {
                    'status': 'pending',
                    'target': None,
                    'additional_targets': [],
                },
            }

        for hold in self.manifest.held:
            stock_rows[hold.rule_id] = {
                'id': hold.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == test',
                'script': '',
                'text': hold.rc9_target,
                'options': '',
                'notes': '',
            }
            inventory[hold.canonical_key] = Candidate(
                'csv',
                RULES,
                hold.key,
                'same_key_same_source_candidate',
                hold.rc9_target,
                hold.old_translation,
                hold.rc9_target,
            )
            canonical[hold.index] = [
                'csv',
                RULES,
                hold.key,
                'same_key_same_source_candidate',
                hold.rc9_target,
                hold.old_translation,
                hold.rc9_target,
            ]
            mapped[hold.index] = {
                'kind': 'csv',
                'path': RULES,
                'key': hold.key,
                'status': 'same_key_same_source_candidate',
                'source': hold.rc9_target,
                'translation': hold.old_translation,
                'target': hold.rc9_target,
                'resolution': {
                    'status': 'pending',
                    'target': None,
                    'additional_targets': [],
                },
            }

        for hop in sorted(hops_seen):
            if hop not in stock_rows:
                stock_rows[hop] = {
                    'id': hop,
                    'trigger': 'DialogOptionSelected',
                    'conditions': '$option == test',
                    'script': '',
                    'text': 'hop',
                    'options': '',
                    'notes': '',
                }

        verify_canonical_binding(self.manifest, canonical, mapped)

        stock_raw = _render_csv(stock_rows)
        res = apply_text40_subset(stock_raw, stock_raw, self.manifest)
        self.assertEqual(len(res.added_receipts), 12)
        self.assertEqual(len(res.sites_tsv_rows), 12)

        patched_rows = rule_rows(res.patched_csv)
        for item in self.manifest.approved:
            self.assertEqual(patched_rows[item.rule_id]['text'], item.approved_value)
            for col in ('trigger', 'conditions', 'script', 'options', 'notes'):
                self.assertEqual(
                    patched_rows[item.rule_id][col], stock_rows[item.rule_id][col]
                )
        for hold in self.manifest.held:
            self.assertEqual(patched_rows[hold.rule_id], stock_rows[hold.rule_id])

        # Idempotent replay passes with allow_already_applied=True and fails without.
        idem = apply_text40_subset(
            res.patched_csv, stock_raw, self.manifest, allow_already_applied=True
        )
        self.assertEqual(idem.patched_csv, res.patched_csv)
        self.assertEqual(idem.changes, ())
        with self.assertRaises(ValueError):
            apply_text40_subset(res.patched_csv, stock_raw, self.manifest)

        receipts = set(self.manifest.approved_keys)
        verify_third40_text_overlay(
            inventory, stock_rows, stock_rows, set(), manifest=self.manifest
        )
        verify_third40_text_overlay(
            inventory, stock_rows, patched_rows, receipts, manifest=self.manifest
        )

        # Negative controls on overlay guard:
        one = next(iter(receipts))
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory,
                stock_rows,
                patched_rows,
                receipts - {one},
                manifest=self.manifest,
            )

        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory,
                stock_rows,
                patched_rows,
                receipts | {next(iter(self.manifest.held_keys))},
                manifest=self.manifest,
            )

        bad_held = {k: dict(v) for k, v in patched_rows.items()}
        bad_held['LKEpatherFleetAskCottonSay']['text'] = '篡改省译正文'
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory, stock_rows, bad_held, receipts, manifest=self.manifest
            )

        bad_case = {k: dict(v) for k, v in patched_rows.items()}
        bad_case['BFFIstationBuyer1']['text'] = bad_case['BFFIstationBuyer1'][
            'text'
        ].replace('$HisOrHer', '$hisOrHer')
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory, stock_rows, bad_case, receipts, manifest=self.manifest
            )

        bad_boundary = {k: dict(v) for k, v in patched_rows.items()}
        bad_boundary['BFINstart5']['text'] = bad_boundary['BFINstart5']['text'].replace(
            ' 50,000 ', '50,000'
        )
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory, stock_rows, bad_boundary, receipts, manifest=self.manifest
            )

        bad_opts = {k: dict(v) for k, v in patched_rows.items()}
        bad_opts['BFFIonBoardEndHostilePL2']['options'] = ''
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory, stock_rows, bad_opts, receipts, manifest=self.manifest
            )

        bad_ctrl = {k: dict(v) for k, v in patched_rows.items()}
        bad_ctrl['BFINstart5']['script'] = 'EndConversation'
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory, stock_rows, bad_ctrl, receipts, manifest=self.manifest
            )

        bad_notes = {k: dict(v) for k, v in patched_rows.items()}
        bad_notes['BFFIstationBuyer1']['notes'] = '# edited'
        with self.assertRaises(ValueError):
            verify_third40_text_overlay(
                inventory, stock_rows, bad_notes, receipts, manifest=self.manifest
            )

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

    def test_expected_summary_delta_matches_dd99cbda_baseline(self) -> None:
        derived = replay._derive_expected_summary(
            copy.deepcopy(replay.EXPECTED_BASELINE_SUMMARY), self.manifest
        )
        self.assertEqual(
            derived,
            {
                'total': 17847,
                'write_receipts': 16433,
                'dispositions': {
                    'verified_write': 16429,
                    'pending': 1380,
                    'not_loaded': 28,
                    'covered_alias': 9,
                    'retain_rc9': 1,
                },
                'pending_inventory_status': {
                    'review_rule_action_or_markup': 443,
                    'same_key_same_source_candidate': 637,
                    'changed_source': 249,
                    'missing_key': 51,
                },
            },
        )


if __name__ == '__main__':
    unittest.main()

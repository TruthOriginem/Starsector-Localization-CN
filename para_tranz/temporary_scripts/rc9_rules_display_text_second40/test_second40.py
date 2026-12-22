"""Isolated unit tests for the second 40-item same-source rules.csv $text batch."""

from __future__ import annotations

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
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows

from .guards import verify_canonical_binding, verify_second40_text_overlay
from .manifest import (
    APPROVED_INDEXES,
    CN_OMISSION_HELD_INDEXES,
    EVIDENCE_TSV,
    EXPECTED_INDEXES,
    OTHER_HELD_INDEXES,
    OVERLAP_HELD_INDEXES,
    load_second40_manifest,
)

CSV_FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def _render_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator='\r\n')
    writer.writeheader()
    for row in rows.values():
        writer.writerow({k: row[k].replace('\n', '\r\n') for k in CSV_FIELDS})
    return buf.getvalue()


class Rc9RulesDisplayTextSecond40Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_second40_manifest()

    def test_manifest_partition_disjointness_and_strict_rule_guard(self) -> None:
        self.assertEqual({a.index for a in self.manifest.approved}, APPROVED_INDEXES)
        self.assertEqual(len(self.manifest.approved), 4)
        self.assertEqual(len(self.manifest.held), 36)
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
        prior_keys = (
            {i.canonical_key for i in batch74.approved_items}
            | {i.canonical_key for i in batch74.held_items}
            | text40.approved_keys
            | text40.held_keys
            | review20.approved_keys
            | review20.retired_keys
            | review20.held_keys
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

    def test_manifest_rejects_injected_held_or_relaxed_cn_omission(self) -> None:
        with EVIDENCE_TSV.open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f, delimiter='\t'))
            fieldnames = list(rows[0].keys())

        with tempfile.TemporaryDirectory() as td:
            bad_tsv = Path(td) / 'bad.tsv'

            # Promote #1959 CN-omission held entry to approved.
            bad_rows = [dict(r) for r in rows]
            for r in bad_rows:
                if r['canonical_index_zero_based'] == '1959':
                    r['disposition'] = 'exact_approved_for_isolated'
            with bad_tsv.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(
                    f, fieldnames=fieldnames, delimiter='\t', lineterminator='\n'
                )
                w.writeheader()
                w.writerows(bad_rows)
            with self.assertRaises(ValueError):
                load_second40_manifest(bad_tsv)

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
                load_second40_manifest(bad_tsv)

    def test_patcher_and_audit_guard_controls(self) -> None:
        scripts = {
            'customsInspectionResultToll': (
                'SetTextHighlights $entity.tollAmount\n'
                'FireAll CustomsInspectionPayOptions'
            ),
            'customsInspectionResultTollFine': (
                'SetTextHighlights $entity.tollAmount\n'
                'FireAll CustomsInspectionPayOptions'
            ),
            'lppEnding4d': (
                '$option = lpp_ending4makeTea 0\nFireBest DialogOptionSelected'
            ),
            'lppHesperusBarEventSel': (
                'DoCanAffordCheck 2000 lpp_hesperusShrineSneakBribe false\n'
                'SetTextHighlights 2,000'
            ),
        }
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

        for item in self.manifest.approved:
            stock_rows[item.rule_id] = {
                'id': item.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == test',
                'script': scripts[item.rule_id],
                'text': item.rc9_target,
                'options': 'opt:LocalizedLabel',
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

        for hop in ('lppEnding4makeTea', 'lppEnding5blind'):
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
        self.assertEqual(len(res.added_receipts), 4)
        self.assertEqual(len(res.sites_tsv_rows), 4)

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
        verify_second40_text_overlay(
            inventory, stock_rows, stock_rows, set(), manifest=self.manifest
        )
        verify_second40_text_overlay(
            inventory, stock_rows, patched_rows, receipts, manifest=self.manifest
        )

        # Negative controls on overlay guard:
        one = next(iter(receipts))
        with self.assertRaises(ValueError):
            verify_second40_text_overlay(
                inventory,
                stock_rows,
                patched_rows,
                receipts - {one},
                manifest=self.manifest,
            )

        with self.assertRaises(ValueError):
            verify_second40_text_overlay(
                inventory,
                stock_rows,
                patched_rows,
                receipts | {next(iter(self.manifest.held_keys))},
                manifest=self.manifest,
            )

        bad_held = {k: dict(v) for k, v in patched_rows.items()}
        bad_held['lppJangalaProtestInfo']['text'] = '篡改省译正文'
        with self.assertRaises(ValueError):
            verify_second40_text_overlay(
                inventory, stock_rows, bad_held, receipts, manifest=self.manifest
            )

        bad_boundary = {k: dict(v) for k, v in patched_rows.items()}
        bad_boundary['customsInspectionResultToll']['text'] = bad_boundary[
            'customsInspectionResultToll'
        ]['text'].replace(' $tollAmount ', '$tollAmount')
        with self.assertRaises(ValueError):
            verify_second40_text_overlay(
                inventory, stock_rows, bad_boundary, receipts, manifest=self.manifest
            )

        bad_ctrl = {k: dict(v) for k, v in patched_rows.items()}
        bad_ctrl['lppHesperusBarEventSel']['script'] = 'EndConversation'
        with self.assertRaises(ValueError):
            verify_second40_text_overlay(
                inventory, stock_rows, bad_ctrl, receipts, manifest=self.manifest
            )

        bad_notes = {k: dict(v) for k, v in patched_rows.items()}
        bad_notes['lppEnding4d']['notes'] = '# edited'
        with self.assertRaises(ValueError):
            verify_second40_text_overlay(
                inventory, stock_rows, bad_notes, receipts, manifest=self.manifest
            )


if __name__ == '__main__':
    unittest.main()

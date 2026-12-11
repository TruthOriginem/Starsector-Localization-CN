"""Unit and 8-group positive/negative control tests for review20 $options batch."""

from __future__ import annotations

import csv
import io
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    Resolution,
    known_closures,
    reconcile,
    verify_comment_only_options_retirement,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate
from para_tranz.temporary_scripts.rc9_rule_options_review20.guards import (
    ELEK_100K_RECEIVER_ID,
    ELEK_100K_RULE_ID,
    verify_canonical_binding,
    verify_live_candidate_rows,
    verify_review20_options_overlay,
)
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    APPROVED_INDEXES,
    CANDIDATES_TSV,
    HELD_INDEXES,
    RETIRED_INDEXES,
    load_manifest,
    verify_cleaned_option_skeleton,
)
from para_tranz.temporary_scripts.rc9_rule_options_review20.patcher import (
    apply_options_batch,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

CSV_FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def _render_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator='\r\n')
    writer.writeheader()
    for row in rows.values():
        writer.writerow({k: row[k].replace('\n', '\r\n') for k in CSV_FIELDS})
    return buf.getvalue()


class ManifestPartitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_exact_8_3_9_partition_and_forbidden_exclusions(self) -> None:
        self.assertEqual(
            {item.index for item in self.manifest.approved}, APPROVED_INDEXES
        )
        self.assertEqual(
            {item.index for item in self.manifest.retired}, RETIRED_INDEXES
        )
        self.assertEqual({item.index for item in self.manifest.held}, HELD_INDEXES)
        self.assertFalse(self.manifest.approved_keys & self.manifest.retired_keys)
        self.assertFalse(self.manifest.approved_keys & self.manifest.held_keys)
        self.assertFalse(self.manifest.retired_keys & self.manifest.held_keys)

        closures = known_closures()
        for item in self.manifest.approved:
            self.assertNotIn(item.canonical_key, closures)
            self.assertNotIn(item.canonical_key, RELOCATED)
            self.assertNotIn('{', item.candidate_options)
            self.assertNotIn('}', item.candidate_options)
        for retired in self.manifest.retired:
            self.assertIn(retired.canonical_key, closures)
            self.assertEqual(closures[retired.canonical_key].status, 'not_loaded')
        for hold in self.manifest.held:
            self.assertNotIn(hold.canonical_key, closures)
            self.assertNotIn(hold.canonical_key, RELOCATED)

    def test_rejects_injected_held_or_volturn_or_noop_in_candidates_tsv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_tsv = Path(tmp) / 'bad_candidates.tsv'
            with CANDIDATES_TSV.open(encoding='utf-8', newline='') as f:
                rows = list(csv.DictReader(f, delimiter='\t'))
            # Inject #4713 into candidates TSV.
            bad_rows = [dict(r) for r in rows]
            bad_rows[0]['index'] = '4713'
            bad_rows[0]['old_key'] = 'rules.csv#RACA_force$options'
            with bad_tsv.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=[
                        'index',
                        'old_key',
                        'expected_options_json',
                        'candidate_options_json',
                    ],
                    delimiter='\t',
                    lineterminator='\n',
                )
                w.writeheader()
                w.writerows(bad_rows)
            with self.assertRaises(ValueError):
                load_manifest(candidates_tsv=bad_tsv)


class Review20BatchControlsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()
        self.stock_rows: dict[str, dict[str, str]] = {}
        self.old_rows: dict[str, dict[str, str]] = {}
        self.loc_rows: dict[str, dict[str, str]] = {}
        self.inventory: dict[tuple[str, str, str], Candidate] = {}
        self.canonical: list[list[object]] = []
        self.mapped: list[dict[str, object]] = []

        max_idx = max(
            *(x.index for x in self.manifest.approved),
            *(x.index for x in self.manifest.retired),
            *(x.index for x in self.manifest.held),
        )
        self.canonical = [
            ['csv', RULES, f'pad#{i}', 'same', 'a', 'b', 'a']
            for i in range(max_idx + 1)
        ]
        self.mapped = [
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
            script = 'Highlight "100k"' if item.rule_id == ELEK_100K_RULE_ID else ''
            base = {
                'id': item.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == test_opt',
                'script': script,
                'text': 'localized',
                'options': item.expected_options,
                'notes': '',
            }
            self.stock_rows[item.rule_id] = dict(base)
            self.old_rows[item.rule_id] = dict(base) | {'options': item.old_source}
            self.loc_rows[item.rule_id] = dict(base) | {'options': item.old_translation}
            self.inventory[item.canonical_key] = Candidate(
                'csv',
                RULES,
                item.key,
                'review_rule_action_or_markup',
                item.old_source,
                item.old_translation,
                item.expected_options,
            )
            self.canonical[item.index] = [
                'csv',
                RULES,
                item.key,
                'review_rule_action_or_markup',
                item.old_source,
                item.old_translation,
                item.expected_options,
            ]
            self.mapped[item.index] = {
                'kind': 'csv',
                'path': RULES,
                'key': item.key,
                'status': 'review_rule_action_or_markup',
                'source': item.old_source,
                'translation': item.old_translation,
                'target': item.expected_options,
                'resolution': {
                    'status': 'pending',
                    'target': None,
                    'additional_targets': [],
                },
            }

        for item in (*self.manifest.retired, *self.manifest.held):
            base = {
                'id': item.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == test_opt',
                'script': '',
                'text': 'localized',
                'options': item.expected_options,
                'notes': '',
            }
            self.stock_rows[item.rule_id] = dict(base)
            self.old_rows[item.rule_id] = dict(base)
            self.loc_rows[item.rule_id] = dict(base) | {'options': item.old_translation}
            self.inventory[item.canonical_key] = Candidate(
                'csv',
                RULES,
                item.key,
                'review_rule_action_or_markup',
                item.expected_options,
                item.old_translation,
                item.expected_options,
            )
            self.canonical[item.index] = [
                'csv',
                RULES,
                item.key,
                'review_rule_action_or_markup',
                item.expected_options,
                item.old_translation,
                item.expected_options,
            ]
            self.mapped[item.index] = {
                'kind': 'csv',
                'path': RULES,
                'key': item.key,
                'status': 'review_rule_action_or_markup',
                'source': item.expected_options,
                'translation': item.old_translation,
                'target': item.expected_options,
                'resolution': {
                    'status': 'pending',
                    'target': None,
                    'additional_targets': [],
                },
            }

        self.stock_rows[ELEK_100K_RECEIVER_ID] = {
            'id': ELEK_100K_RECEIVER_ID,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == gaDHO_visitElekAltIntroPiracy',
            'script': 'AdjustRepActivePerson HOSTILE -25',
            'text': 'localized',
            'options': '',
            'notes': '',
        }
        self.stock_raw = _render_csv(self.stock_rows)
        self.patch = apply_options_batch(self.stock_raw, self.stock_raw, self.manifest)
        self.overlay_rows = rule_rows(self.patch.patched_csv)
        self.receipts = set(self.manifest.approved_keys)

    def test_positive_roundtrip_idempotency_and_reconcile(self) -> None:
        verify_canonical_binding(self.manifest, self.canonical, self.mapped)
        verify_live_candidate_rows(
            self.manifest,
            self.stock_rows,
            self.stock_rows,
            self.old_rows,
            self.loc_rows,
        )
        verify_rule_receipts(self.stock_rows, self.overlay_rows, self.receipts)
        verify_review20_options_overlay(
            self.inventory,
            self.stock_rows,
            self.overlay_rows,
            self.receipts,
            manifest=self.manifest,
        )
        verify_comment_only_options_retirement(
            self.stock_rows, self.overlay_rows, self.receipts
        )
        # Disjoint baseline skips cleanly.
        verify_review20_options_overlay(
            self.inventory,
            self.stock_rows,
            self.stock_rows,
            set(),
            manifest=self.manifest,
        )
        # Idempotent replay yields 0 changes.
        replay = apply_options_batch(
            self.patch.patched_csv,
            self.stock_raw,
            self.manifest,
            allow_already_applied=True,
        )
        self.assertEqual(replay.patched_csv, self.patch.patched_csv)
        self.assertEqual(replay.changes, ())
        self.assertEqual(len(replay.already_applied), 8)

        closures = {
            r.canonical_key: known_closures()[r.canonical_key]
            for r in self.manifest.retired
        }
        reconciled = reconcile(self.inventory, self.receipts, {}, closures)
        for item in self.manifest.approved:
            self.assertEqual(
                reconciled[item.canonical_key],
                Resolution('verified_write', item.canonical_key),
            )
        for retired in self.manifest.retired:
            self.assertEqual(
                reconciled[retired.canonical_key], Resolution('not_loaded')
            )
        for hold in self.manifest.held:
            self.assertEqual(reconciled[hold.canonical_key], Resolution('pending'))

    def test_negative_controls_comments_braces_newlines_ids_tampering_and_retired(
        self,
    ) -> None:
        by_idx = {item.index: item for item in self.manifest.approved}

        # 1. Comment line translation rejected (#1358, #2089)
        for bad_idx, bad_val in (
            (1358, '#0:tOff_notFirstTimeCont:继续\ncutCommLinkNoText:继续'),
            (
                2089,
                by_idx[2089].candidate_options.replace(
                    'With my fleet, how can you stop me?', '你要怎样阻止我和我的舰队？'
                ),
            ),
        ):
            with self.assertRaises(ValueError):
                verify_cleaned_option_skeleton(
                    by_idx[bad_idx].expected_options, bad_val
                )

        # 2. Stray braces rejected (#2634, #11610, #13112)
        for bad_idx, bad_val in (
            (2634, by_idx[2634].candidate_options.replace('3,000', '{3,000')),
            (11610, by_idx[11610].candidate_options.replace('纳米锻炉', '纳米锻炉}')),
            (13112, by_idx[13112].candidate_options.replace('100,000，', '100,000}，')),
        ):
            with self.assertRaises(ValueError):
                verify_cleaned_option_skeleton(
                    by_idx[bad_idx].expected_options, bad_val
                )

        # 3. Dropped trailing newline rejected (#8062)
        with self.assertRaises(ValueError):
            verify_cleaned_option_skeleton(
                by_idx[8062].expected_options,
                by_idx[8062].candidate_options.rstrip('\n'),
            )

        # 4. Option ID / priority / order mutation rejected
        with self.assertRaises(ValueError):
            verify_cleaned_option_skeleton(
                by_idx[2645].expected_options,
                'lke_mazBarBribe6kOffer:"6,000 星币，然后呢？"',
            )
        with self.assertRaises(ValueError):
            verify_cleaned_option_skeleton(
                by_idx[8062].expected_options,
                'gaTJ_NN:"我们用不着这个。"\ngaTJ_takeChip:接过数据芯片\n',
            )

        # 5. Tampered #13112 Highlight script or receiver rejected
        bad_script = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_script[ELEK_100K_RULE_ID]['script'] = 'Highlight "100,000"'
        with self.assertRaises(ValueError):
            verify_review20_options_overlay(
                self.inventory,
                self.stock_rows,
                bad_script,
                self.receipts,
                manifest=self.manifest,
            )

        bad_receiver = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_receiver[ELEK_100K_RECEIVER_ID]['script'] = ''
        with self.assertRaises(ValueError):
            verify_review20_options_overlay(
                self.inventory,
                self.stock_rows,
                bad_receiver,
                self.receipts,
                manifest=self.manifest,
            )

        # 6. Partial receipts or unexpected held edit rejected
        one = next(iter(self.receipts))
        with self.assertRaises(ValueError):
            verify_review20_options_overlay(
                self.inventory,
                self.stock_rows,
                self.overlay_rows,
                self.receipts - {one},
                manifest=self.manifest,
            )

        bad_held = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_held['RACA_force']['options'] = 'edited'
        with self.assertRaises(ValueError):
            verify_rule_receipts(self.stock_rows, bad_held, self.receipts)

        # 7. Re-applying without allow_already_applied fails
        with self.assertRaises(ValueError):
            apply_options_batch(self.patch.patched_csv, self.stock_raw, self.manifest)

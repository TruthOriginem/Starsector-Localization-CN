"""Isolated unit tests for the 40-item same-source rules.csv $text batch."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate
from para_tranz.temporary_scripts.rc9_rules_display_batch.manifest import (
    load_manifest as load_74_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from .guards import verify_text40_overlay
from .manifest import EXPECTED_INDEXES, load_text40_manifest
from .patcher import apply_text40_subset


class Rc9RulesDisplayText40Tests(unittest.TestCase):
    def test_manifest_counts_indexes_and_exclusions(self) -> None:
        manifest = load_text40_manifest()
        self.assertEqual(len(manifest.approved), 9)
        self.assertEqual(len(manifest.held), 31)
        all_indexes = tuple(
            sorted(
                [
                    *(a.index for a in manifest.approved),
                    *(h.index for h in manifest.held),
                ]
            )
        )
        self.assertEqual(all_indexes, EXPECTED_INDEXES)
        for forbidden in (498, 871, 1736, 1737, 1738, 4551, 12908, 13089):
            self.assertNotIn(forbidden, all_indexes)
        batch74 = load_74_manifest()
        self.assertTrue(manifest.approved_keys.isdisjoint(batch74.approved_keys))
        self.assertTrue(manifest.approved_keys.isdisjoint(batch74.held_keys))
        self.assertTrue(manifest.held_keys.isdisjoint(batch74.approved_keys))

    def test_manifest_rejects_forbidden_index_or_dirty_brace(self) -> None:
        manifest_file = Path(__file__).with_name('adjudication_40.json')
        doc = json.loads(manifest_file.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as td:
            bad_path = Path(td) / 'bad.json'
            bad_doc = json.loads(json.dumps(doc))
            bad_doc['rows'][0]['canonical_index_zero_based'] = 498
            bad_path.write_text(
                json.dumps(bad_doc, ensure_ascii=False), encoding='utf-8'
            )
            with self.assertRaises(ValueError):
                load_text40_manifest(bad_path)

            bad_doc2 = json.loads(json.dumps(doc))
            for r in bad_doc2['rows']:
                if r['canonical_index_zero_based'] == 806:
                    r['approved_value'] = r['approved_value'] + '}'
            bad_path.write_text(
                json.dumps(bad_doc2, ensure_ascii=False), encoding='utf-8'
            )
            with self.assertRaises(ValueError):
                load_text40_manifest(bad_path)

    def test_patcher_exact_delta_reversibility_and_control_guard(self) -> None:
        manifest = load_text40_manifest()
        header = 'id,trigger,conditions,script,text,options,notes\r\n'
        rows_csv = [header]
        for item in manifest.approved:
            src_esc = item.rc9_target.replace('"', '""')
            rows_csv.append(
                f'{item.rule_id},DialogOptionSelected,'
                f'$option == x,Highlight x,"{src_esc}",opt:Label,\r\n'
            )
        rows_csv.append(
            'abyssalLight_dwellerContSel,DialogOptionSelected,'
            '$option == x,,Untouched stock,opt:L,\r\n'
        )
        stock_raw = ''.join(rows_csv)
        res = apply_text40_subset(stock_raw, stock_raw, manifest)
        self.assertEqual(len(res.added_receipts), 9)
        self.assertEqual(len(res.sites_tsv_rows), 9)
        patched = rule_rows(res.patched_csv)
        stock = rule_rows(stock_raw)
        for item in manifest.approved:
            self.assertEqual(patched[item.rule_id]['text'], item.approved_value)
            for col in ('trigger', 'conditions', 'script', 'options', 'notes'):
                self.assertEqual(patched[item.rule_id][col], stock[item.rule_id][col])
        self.assertEqual(
            patched['abyssalLight_dwellerContSel'],
            stock['abyssalLight_dwellerContSel'],
        )
        self.assertEqual(
            [r[:3] for r in res.added_receipts],
            [['csv', RULES, item.key] for item in manifest.approved],
        )

        # Negative control: control-field drift between baseline and stock fails.
        bad_base = stock_raw.replace(',Highlight x,', ',Highlight y,', 1)
        with self.assertRaises(ValueError):
            apply_text40_subset(bad_base, stock_raw, manifest)

        # Replay idempotency guard: applying again on already-patched CSV fails.
        with self.assertRaises(ValueError):
            apply_text40_subset(res.patched_csv, stock_raw, manifest)

    def test_audit_guard_accepts_empty_or_full_and_rejects_partial_or_drift(
        self,
    ) -> None:
        manifest = load_text40_manifest()
        inventory = {
            item.canonical_key: Candidate(
                'csv',
                RULES,
                item.key,
                'same_key_same_source_candidate',
                item.old_source,
                item.old_translation,
                item.rc9_target,
            )
            for item in manifest.approved
        }
        stock = {
            item.rule_id: {
                'id': item.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == x',
                'script': '',
                'text': item.rc9_target,
                'options': '',
                'notes': '',
            }
            for item in manifest.approved
        }
        overlay = {
            item.rule_id: dict(row) | {'text': item.approved_value}
            for item, row in zip(manifest.approved, stock.values(), strict=True)
        }
        receipts = {item.canonical_key for item in manifest.approved}

        # Baseline without any of the 9 keys passes cleanly.
        verify_text40_overlay(inventory, stock, stock, set(), manifest=manifest)
        # Complete 9-key candidate passes cleanly.
        verify_text40_overlay(inventory, stock, overlay, receipts, manifest=manifest)

        # Partial receipts rejected.
        one = next(iter(receipts))
        with self.assertRaises(ValueError):
            verify_text40_overlay(
                inventory, stock, overlay, receipts - {one}, manifest=manifest
            )

        # Unrepaired legacy token case rejected.
        bad_case = {k: dict(v) for k, v in overlay.items()}
        bad_case['TTpatrolWeirdMods6']['text'] = bad_case['TTpatrolWeirdMods6'][
            'text'
        ].replace('$HeOrShe', '$heOrShe')
        with self.assertRaises(ValueError):
            verify_text40_overlay(
                inventory, stock, bad_case, receipts, manifest=manifest
            )

        # Control-field mutation rejected.
        bad_ctrl = {k: dict(v) for k, v in overlay.items()}
        bad_ctrl['abyssalLightAskOpsOutB']['script'] = 'EndConversation'
        with self.assertRaises(ValueError):
            verify_text40_overlay(
                inventory, stock, bad_ctrl, receipts, manifest=manifest
            )


if __name__ == '__main__':
    unittest.main()

"""Unit, negative-control, and isolated replay tests for rc9_new_navigation_reuse."""

from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .export import (
    build_review_checklist,
    build_stage1_strings,
    export_navigation_reuse,
)
from .guards import (
    EXPECTED_APPROVED_COUNT,
    EXPECTED_HOLD_COUNT,
    EXPECTED_LOCKED_COUNT,
    EXPECTED_TOTAL_COUNT,
    HISTORICAL_LOCKED_KEYS,
    Key,
    load_manifest,
    verify_disjoint_and_locks,
    verify_overlay,
    verify_reuse_sources,
)
from .replay import replay

CSV_COLUMNS = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')
STOCK_RULES = Path(
    'F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv'
)
BASE_REUSE_DIR = Path(os.environ.get('RC9_NAVIGATION_ROOT', ''))


def _write_rules_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, lineterminator='\r\n')
        writer.writeheader()
        for row in rows:
            full = dict.fromkeys(CSV_COLUMNS, '')
            full.update(row)
            writer.writerow(full)


class TestNewNavigationReuseUnit(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.stock: dict[str, dict[str, str]] = {}
        self.base: dict[str, dict[str, str]] = {}
        self.receipts: set[Key] = set()

        # Populate all 31 donors with verified main-table receipts
        for entry in self.manifest.approved:
            if entry.donor_rule_id not in self.stock:
                self.stock[entry.donor_rule_id] = {
                    'id': entry.donor_rule_id,
                    'trigger': 'DialogOptionSelected',
                    'conditions': '',
                    'script': '',
                    'text': '',
                    'options': entry.donor_source,
                    'notes': '',
                }
                self.base[entry.donor_rule_id] = dict(self.stock[entry.donor_rule_id])
                self.base[entry.donor_rule_id]['options'] = entry.donor_translation
                self.receipts.add(entry.donor_canonical_key)

        # Populate all 104 approved + 5 locked + 15 hold target rules in stock & base
        for entry in self.manifest.approved:
            self.stock[entry.rule_id] = {
                'id': entry.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '',
                'script': '',
                'text': '',
                'options': entry.expected_source,
                'notes': '',
            }
            self.base[entry.rule_id] = dict(self.stock[entry.rule_id])

        for hold_entry in self.manifest.non_approved:
            self.stock[hold_entry.rule_id] = {
                'id': hold_entry.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '',
                'script': '',
                'text': '',
                'options': hold_entry.expected_source,
                'notes': '',
            }
            self.base[hold_entry.rule_id] = dict(self.stock[hold_entry.rule_id])

        # Build synthetic RC8 inventory containing only the 31 donor keys (not targets)
        self.inv_rows = [
            [
                'csv',
                RULES,
                e.donor_key,
                'same_key_same_source_candidate',
                e.donor_source,
                e.donor_translation,
                e.donor_source,
            ]
            for e in {a.donor_rule_id: a for a in self.manifest.approved}.values()
        ]
        self.inv_path = self.root / 'inventory.json'
        self.inv_path.write_text(
            json.dumps(self.inv_rows, ensure_ascii=False, indent=2), encoding='utf-8'
        )
        self.inventory = read_inventory(self.inv_path)

        self.stock_csv = self.root / 'stock' / RULES
        _write_rules_csv(self.stock_csv, list(self.stock.values()))

        self.base_dir = self.root / 'base'
        self.base_csv = self.base_dir / 'overlay' / RULES
        _write_rules_csv(self.base_csv, list(self.base.values()))
        (self.base_dir / 'overlay/data/other.txt').write_text('keep', encoding='utf-8')
        ledger = [['csv', RULES, k[2], 'verified_write'] for k in sorted(self.receipts)]
        (self.base_dir / 'verified-mapped.json').write_text(
            json.dumps(ledger, ensure_ascii=False, indent=2), encoding='utf-8'
        )
        (self.base_dir / 'changes.json').write_text('[]\n', encoding='utf-8')

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_manifest_counts_and_batches(self) -> None:
        self.assertEqual(len(self.manifest.approved), EXPECTED_APPROVED_COUNT)
        self.assertEqual(len(self.manifest.locked), EXPECTED_LOCKED_COUNT)
        self.assertEqual(len(self.manifest.held), EXPECTED_HOLD_COUNT)
        self.assertEqual(len(self.manifest.all_keys), EXPECTED_TOTAL_COUNT)
        self.assertEqual({e.key for e in self.manifest.locked}, HISTORICAL_LOCKED_KEYS)
        self.assertEqual(
            sum(1 for e in self.manifest.approved if e.source_batch == 'D'), 49
        )
        self.assertEqual(
            sum(1 for e in self.manifest.approved if e.source_batch == 'E'), 55
        )

    def test_stage1_export_and_review_checklist_interfaces(self) -> None:
        strings = build_stage1_strings(
            self.stock_csv,
            overlay_path=self.base_csv,
            receipts=self.receipts,
            inventory_path=self.inv_path,
        )
        self.assertEqual(len(strings), 104)
        self.assertEqual(len(self.receipts), 31)
        self.assertEqual([s.key for s in strings], sorted(s.key for s in strings))
        self.assertTrue(all(s.stage == 1 for s in strings))
        self.assertTrue(
            all(s.context.startswith('版本：0.98.5a-RC9 ') for s in strings)
        )
        self.assertTrue(all(s.key not in HISTORICAL_LOCKED_KEYS for s in strings))

        review_default = build_review_checklist(self.stock_csv)
        self.assertEqual(len(review_default), 17)
        review_all = build_review_checklist(
            self.stock_csv, include_locked_unreachable=True
        )
        self.assertEqual(len(review_all), 20)

        out_export = self.root / 'out_export'
        cand_json, exported, rev, summary = export_navigation_reuse(
            stock_path=self.stock_csv,
            base_dir=self.base_dir,
            output=out_export,
            inventory_path=self.inv_path,
        )
        self.assertTrue(cand_json.is_file())
        self.assertEqual(len(exported), 104)
        self.assertEqual(len(rev), 20)
        self.assertEqual(summary['stage1_exported_count'], 104)
        self.assertEqual(summary['stage0_review_count'], 15)
        reviews = json.loads(
            (out_export / 'review/data/campaign/rules.json').read_text(encoding='utf-8')
        )
        self.assertEqual(
            {e['key'] for e in reviews}, {e.key for e in self.manifest.held}
        )
        self.assertTrue(
            all(e['stage'] == 0 and e['translation'] == '' for e in reviews)
        )

    def test_export_rejects_unreceipted_base_change(self) -> None:
        target = self.manifest.approved[0]
        self.base[target.rule_id]['options'] = target.expected_translation
        _write_rules_csv(self.base_csv, list(self.base.values()))
        with self.assertRaisesRegex(ReviewRequired, '规则字段与回执不符'):
            build_stage1_strings(
                self.stock_csv,
                overlay_path=self.base_csv,
                receipts=self.receipts,
                inventory_path=self.inv_path,
            )

    def test_reject_incomplete_inventory_and_invalid_receipt(self) -> None:
        with self.assertRaises(ReviewRequired):
            replay(
                self.base_dir,
                self.stock_csv,
                self.root / 'incomplete',
                inventory_path=self.inv_path,
            )
        path = self.base_dir / 'verified-mapped.json'
        ledger = json.loads(path.read_text(encoding='utf-8'))
        ledger[0][3] = 'pending'
        path.write_text(json.dumps(ledger), encoding='utf-8')
        with self.assertRaises(ReviewRequired):
            export_navigation_reuse(
                stock_path=self.stock_csv,
                base_dir=self.base_dir,
                output=self.root / 'invalid',
                inventory_path=self.inv_path,
            )

    def test_isolated_replay_and_receipt_preservation(self) -> None:
        out_replay = self.root / 'out_replay'
        with (
            patch(replay.__module__ + '.RELOCATED', {}),
            patch(replay.__module__ + '.EXTENDED', {}),
            patch(replay.__module__ + '.known_closures', return_value={}),
        ):
            cand_dir = replay(
                self.base_dir,
                self.stock_csv,
                out_replay,
                inventory_path=self.inv_path,
            )
        self.assertEqual(
            (cand_dir / 'verified-mapped.json').read_bytes(),
            (self.base_dir / 'verified-mapped.json').read_bytes(),
        )
        self.assertEqual(
            (cand_dir / 'changes.json').read_bytes(),
            (self.base_dir / 'changes.json').read_bytes(),
        )
        self.assertEqual(
            (cand_dir / 'overlay/data/other.txt').read_bytes(),
            (self.base_dir / 'overlay/data/other.txt').read_bytes(),
        )
        res = json.loads(
            (out_replay / 'navigation_reuse_result.json').read_text(encoding='utf-8')
        )
        self.assertTrue(res['csvfile_roundtrip']['csvfile_idempotent'])
        self.assertTrue(res['csvfile_roundtrip']['negative_option_id_rejected'])
        self.assertTrue(res['csvfile_roundtrip']['negative_curly_quote_rejected'])

    def test_negative_missing_donor_receipt(self) -> None:
        bad_receipts = set(self.receipts)
        bad_receipts.remove(self.manifest.approved[0].donor_canonical_key)
        with self.assertRaises(ReviewRequired):
            verify_reuse_sources(self.stock, self.base, bad_receipts)

    def test_negative_donor_not_chinese_or_drift(self) -> None:
        bad_base = deepcopy(self.base)
        sample = self.manifest.approved[0]
        bad_base[sample.donor_rule_id]['options'] = sample.donor_source
        with self.assertRaises(ReviewRequired):
            verify_reuse_sources(self.stock, bad_base, self.receipts)

    def test_negative_priority_option_id_or_variable_tamper(self) -> None:
        # 1. Priority tamper on sal_forceRecoveryOptNo (10:)
        bad_stock = deepcopy(self.stock)
        bad_stock['sal_forceRecoveryOptNo']['options'] = bad_stock[
            'sal_forceRecoveryOptNo'
        ]['options'].replace('10:', '99:', 1)
        with self.assertRaises(ReviewRequired):
            verify_reuse_sources(bad_stock, self.base, self.receipts)

        # 2. Option ID tamper on defaultRaoCommissionWillHelp
        bad_overlay = deepcopy(self.base)
        entry_rao = self.manifest.approved_by_rule['defaultRaoCommissionWillHelp']
        bad_overlay['defaultRaoCommissionWillHelp']['options'] = (
            entry_rao.expected_translation.replace('rao_askCommission', 'rao_wrongId')
        )
        with self.assertRaises(ReviewRequired):
            verify_overlay(self.inventory, self.stock, bad_overlay, self.receipts)

        # 3. Variable $theFaction dropped in overlay
        bad_var = deepcopy(self.base)
        for e in self.manifest.approved:
            bad_var[e.rule_id]['options'] = e.expected_translation
        bad_var['defaultRaoCommissionWillHelp']['options'] = (
            entry_rao.expected_translation.replace('$theFaction', '霸主')
        )
        with self.assertRaises(ReviewRequired):
            verify_overlay(self.inventory, self.stock, bad_var, self.receipts)

    def test_negative_historical_locks_and_held_items_immutable(self) -> None:
        for hold_entry in self.manifest.non_approved:
            tampered = deepcopy(self.base)
            tampered[hold_entry.rule_id]['options'] = 'bad:修改'
            with (
                self.subTest(key=hold_entry.key),
                self.assertRaises(ReviewRequired),
            ):
                verify_reuse_sources(self.stock, tampered, self.receipts)

    def test_negative_double_counting_and_partial_apply(self) -> None:
        # 1. Existing term overlap
        with self.assertRaises(ReviewRequired):
            verify_disjoint_and_locks(
                self.manifest,
                self.receipts,
                existing_term_keys=[self.manifest.approved[0].key],
            )
        # 2. Target key already in receipts
        with self.assertRaises(ReviewRequired):
            verify_disjoint_and_locks(
                self.manifest,
                self.receipts | {self.manifest.approved[0].canonical_key},
            )
        # 3. Relocated / Extended / Closure sanity (must remain disjoint)
        all_target_keys = {('csv', RULES, k) for k in self.manifest.all_keys}
        self.assertFalse(all_target_keys & {t for ts in RELOCATED.values() for t in ts})
        self.assertFalse(all_target_keys & {t for ts in EXTENDED.values() for t in ts})
        self.assertFalse(all_target_keys & set(known_closures()))

        # 4. Partial apply (103 of 104 applied)
        partial = deepcopy(self.base)
        for e in self.manifest.approved[:-1]:
            partial[e.rule_id]['options'] = e.expected_translation
        with self.assertRaises(ReviewRequired):
            verify_overlay(self.inventory, self.stock, partial, self.receipts)

    def test_negative_sibling_field_drift(self) -> None:
        bad_overlay = deepcopy(self.base)
        sample = self.manifest.approved[0]
        bad_overlay[sample.rule_id]['script'] = 'AddText "unauthorized"'
        with self.assertRaises(ReviewRequired):
            verify_overlay(self.inventory, self.stock, bad_overlay, self.receipts)


@unittest.skipUnless(
    os.environ.get('RC9_NAVIGATION_ROOT')
    and STOCK_RULES.is_file()
    and (BASE_REUSE_DIR / 'candidate/overlay' / RULES).is_file()
    and (BASE_REUSE_DIR / 'candidate/verified-mapped.json').is_file(),
    '需要本地 RC9 原版 rules.csv 与只读基底目录',
)
class TestNewNavigationReuseRealData(unittest.TestCase):
    def test_real_base_and_stock_readback(self) -> None:
        base_cand = BASE_REUSE_DIR / 'candidate'
        base_rules = base_cand / 'overlay' / RULES
        receipts_raw = json.loads(
            (base_cand / 'verified-mapped.json').read_text(encoding='utf-8')
        )
        receipts = {(str(r[0]), str(r[1]), str(r[2])) for r in receipts_raw}
        existing_terms = set()
        for sub in ('draft', 'recheck'):
            p = BASE_REUSE_DIR / 'terms' / sub / 'data/campaign/rules.json'
            if p.is_file():
                existing_terms.update(
                    str(x['key']) for x in json.loads(p.read_text(encoding='utf-8'))
                )

        stock_table = rule_rows(read_rules_file(STOCK_RULES))
        base_table = rule_rows(read_rules_file(base_rules))
        mf = verify_reuse_sources(
            stock_table,
            base_table,
            receipts,
            existing_term_keys=existing_terms,
        )
        self.assertEqual(len(mf.approved), 104)

        strings = build_stage1_strings(
            STOCK_RULES,
            overlay_path=base_rules,
            receipts=receipts,
            existing_term_keys=existing_terms,
            manifest=mf,
        )
        self.assertEqual(len(strings), 104)
        self.assertTrue(all(s.stage == 1 for s in strings))
        checklist = build_review_checklist(STOCK_RULES, include_locked_unreachable=True)
        self.assertEqual(len(checklist), 20)


if __name__ == '__main__':
    unittest.main()

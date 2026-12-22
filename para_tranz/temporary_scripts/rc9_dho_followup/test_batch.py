"""Unit tests for gaDHOjustFoundArrayStartDeniedE, 3alt1 and EndElekB."""

from __future__ import annotations

import copy
import csv
import io
import json
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
    Resolution,
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rc9_dho_array import guards as dho_array
from para_tranz.temporary_scripts.rule_data_guards import check_options, check_rule_text

from .guards import (
    END_ELEK_OPTIONS_ZH,
    END_ELEK_TARGET_ID,
    END_ELEK_TEXT_ZH,
    SOURCE_KEYS,
    SPECS,
    START_OPTIONS_ZH,
    START_SCRIPT_ZH,
    START_TARGET_ID,
    TARGET_KEYS,
    WITNESS_CONTROLS,
    verify_legacy_sources,
    verify_overlay,
)
from .replay import replay


def _make_stock_rows() -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    for rid, controls in WITNESS_CONTROLS.items():
        rows[rid] = {
            'id': rid,
            'trigger': controls.get('trigger', ''),
            'conditions': controls.get('conditions', ''),
            'script': controls.get('script', ''),
            'text': controls.get('text', ''),
            'options': controls.get('options', ''),
            'notes': controls.get('notes', ''),
        }
    for rid, cond in dho_array.ROUTES.items():
        rows.setdefault(
            rid,
            {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': cond,
                'script': '',
                'text': '',
                'options': '',
                'notes': '',
            },
        )
        rows[rid]['script'] = dho_array.SOURCE
    for spec in SPECS:
        rows[spec.source_rule_id][spec.field] = spec.source
        rows[spec.target_rule_id][spec.field] = spec.source
    return rows


def _make_rules_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    cols = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer.writerow(cols)
    for row in rows.values():
        writer.writerow([row[c] for c in cols])
    return buf.getvalue()


def _make_inventory() -> dict[tuple[str, str, str], Candidate]:
    ordered: dict[tuple[str, str, str], Candidate] = {}
    idx = 0
    for spec in SPECS:
        while idx < spec.inventory_index:
            dummy = rule_key(f'dummy_{idx}', 'text')
            ordered[dummy] = Candidate(
                *dummy, 'same_key_same_source_candidate', 'A', '甲', 'A'
            )
            idx += 1
        ordered[spec.source_key] = Candidate(
            *spec.source_key,
            spec.inventory_status,
            spec.source,
            spec.translation,
            spec.source,
        )
        idx += 1
    ordered[dho_array.KEYS[0]] = Candidate(
        *dho_array.KEYS[0],
        'changed_source',
        '\n' + dho_array.SOURCE,
        '\n' + dho_array.TRANSLATION,
        dho_array.SOURCE,
    )
    return ordered


class ExtendedReconcileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old_reloc = rule_key('old_reloc', 'text')
        self.new_reloc = rule_key('new_reloc', 'text')
        self.retired = rule_key('retired_rule', 'text')
        self.inventory = {
            self.old_reloc: Candidate(*self.old_reloc, 'missing_key', 'A', '甲', None),
            **{
                spec.source_key: Candidate(
                    *spec.source_key,
                    spec.inventory_status,
                    spec.source,
                    spec.translation,
                    spec.source,
                )
                for spec in SPECS
            },
            self.retired: Candidate(*self.retired, 'missing_key', 'B', '乙', None),
        }
        self.closures = {self.retired: Closure('not_loaded', 'missing_key')}
        self.relocated = {self.old_reloc: (self.new_reloc,)}
        self.extended = {spec.source_key: (spec.target_key,) for spec in SPECS}

    def test_canonical_registry_contains_dho_followup_extensions(self) -> None:
        for spec in SPECS:
            self.assertEqual(EXTENDED[spec.source_key], (spec.target_key,))
            self.assertNotIn(spec.source_key, RELOCATED)

    def test_baseline_and_extended_reconcile_without_double_count(self) -> None:
        base_res = reconcile(
            self.inventory,
            {*SOURCE_KEYS, self.new_reloc},
            self.relocated,
            self.closures,
            self.extended,
        )
        for spec in SPECS:
            self.assertEqual(
                base_res[spec.source_key],
                Resolution('verified_write', spec.source_key),
            )

        ext_res = reconcile(
            self.inventory,
            {*SOURCE_KEYS, *TARGET_KEYS, self.new_reloc},
            self.relocated,
            self.closures,
            self.extended,
        )
        self.assertEqual(set(ext_res), set(self.inventory))
        for spec in SPECS:
            self.assertNotIn(spec.target_key, ext_res)
            self.assertEqual(
                ext_res[spec.source_key],
                Resolution('verified_write', spec.source_key, (spec.target_key,)),
            )

    def test_negative_controls_for_extended_reconcile(self) -> None:
        for spec in SPECS:
            with self.assertRaisesRegex(ValueError, '缺少原键回执'):
                reconcile(
                    self.inventory,
                    (set(SOURCE_KEYS) - {spec.source_key}) | {spec.target_key},
                    self.relocated,
                    self.closures,
                    self.extended,
                )
            with self.assertRaisesRegex(ValueError, '无法对应旧译文'):
                reconcile(
                    self.inventory,
                    {*SOURCE_KEYS, spec.target_key},
                    self.relocated,
                    self.closures,
                    {},
                )


class GuardsAndReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = _make_stock_rows()
        self.orig = {
            k: dict(v)
            for k, v in self.stock.items()
            if k
            not in (
                START_TARGET_ID,
                'gaDHOjustFoundArray3alt1',
                END_ELEK_TARGET_ID,
                dho_array.ALT,
                dho_array.ALT2,
                'gaDHOvisitElekIntroRejected',
            )
        }
        self.orig[dho_array.SOURCE_ID]['script'] = '\n' + dho_array.SOURCE
        self.loc = copy.deepcopy(self.orig)
        self.loc[dho_array.SOURCE_ID]['script'] = '\n' + dho_array.TRANSLATION
        for spec in SPECS:
            self.loc[spec.source_rule_id][spec.field] = spec.translation

        self.base_overlay = copy.deepcopy(self.stock)
        for rid in dho_array.ROUTES:
            self.base_overlay[rid]['script'] = dho_array.TRANSLATION
        for spec in SPECS:
            self.base_overlay[spec.source_rule_id][spec.field] = spec.translation

        self.cand_overlay = copy.deepcopy(self.base_overlay)
        for spec in SPECS:
            self.cand_overlay[spec.target_rule_id][spec.field] = spec.translation

        self.inventory = _make_inventory()
        self.base_receipts = {*SOURCE_KEYS, *dho_array.KEYS}
        self.cand_receipts = self.base_receipts | set(TARGET_KEYS)

    def test_translations_pass_rule_data_guards(self) -> None:
        self.assertIsNone(check_options(SPECS[1].source, START_OPTIONS_ZH))
        self.assertIsNone(check_rule_text(SPECS[3].source, END_ELEK_TEXT_ZH))
        self.assertIsNone(check_options(SPECS[4].source, END_ELEK_OPTIONS_ZH))
        self.assertEqual(
            START_SCRIPT_ZH,
            'ShowDefaultVisual\nPrintDescription 1\n'
            'AddText "常规扫描显示该传感器阵列已被改装。"',
        )

    def test_legacy_and_overlay_guards_positive_and_negative(self) -> None:
        verify_legacy_sources(self.orig, self.loc, self.stock)
        verify_overlay(
            self.inventory, self.stock, self.base_overlay, self.base_receipts
        )
        verify_overlay(
            self.inventory, self.stock, self.cand_overlay, self.cand_receipts
        )

        for n in range(1, len(TARGET_KEYS)):
            for subset in combinations(TARGET_KEYS, n):
                with self.assertRaisesRegex(ReviewRequired, '同时存在或同时缺席'):
                    verify_overlay(
                        self.inventory,
                        self.stock,
                        self.cand_overlay,
                        self.base_receipts | set(subset),
                    )

        with self.assertRaisesRegex(ReviewRequired, '隔离层内容与回执状态不符'):
            verify_overlay(
                self.inventory, self.stock, self.base_overlay, self.cand_receipts
            )
        with self.assertRaisesRegex(ReviewRequired, '隔离层内容与回执状态不符'):
            verify_overlay(
                self.inventory, self.stock, self.cand_overlay, self.base_receipts
            )

        bad_blank_lines = copy.deepcopy(self.cand_overlay)
        bad_blank_lines[START_TARGET_ID]['text'] = '\n\n\n'
        with self.assertRaisesRegex(ReviewRequired, '见证字段发生漂移'):
            verify_overlay(
                self.inventory, self.stock, bad_blank_lines, self.cand_receipts
            )

        bad_unset = copy.deepcopy(self.cand_overlay)
        bad_unset[END_ELEK_TARGET_ID]['script'] = (
            '$global.gaDHO_arrayFirstThenElek = true\n'
            '$global.gaDHO_rejectedOfferChangedMind = true\n'
            'Call $global.gaDHO_ref updateStage'
        )
        with self.assertRaisesRegex(ReviewRequired, '见证字段发生漂移'):
            verify_overlay(self.inventory, self.stock, bad_unset, self.cand_receipts)

        bad_start_cond = copy.deepcopy(self.cand_overlay)
        bad_start_cond[START_TARGET_ID]['conditions'] = (
            '!$global.foundOneslaught\n$oneslaughtSensorArray score:100'
        )
        with self.assertRaisesRegex(ReviewRequired, '见证字段发生漂移'):
            verify_overlay(
                self.inventory, self.stock, bad_start_cond, self.cand_receipts
            )

        extra_script = copy.deepcopy(self.stock)
        extra_script['OtherStart'] = {
            'id': 'OtherStart',
            'trigger': 'OpenInteractionDialog',
            'conditions': '',
            'script': SPECS[0].source,
            'text': '',
            'options': '',
            'notes': '',
        }
        with self.assertRaisesRegex(ReviewRequired, '同文脚本规则集合'):
            verify_legacy_sources(self.orig, self.loc, extra_script)

        extra_text = copy.deepcopy(self.stock)
        extra_text['OtherEndElek'] = {
            'id': 'OtherEndElek',
            'trigger': 'DialogOptionSelected',
            'conditions': '',
            'script': '',
            'text': SPECS[3].source,
            'options': '',
            'notes': '',
        }
        with self.assertRaisesRegex(ReviewRequired, '同文正文规则集合'):
            verify_legacy_sources(self.orig, self.loc, extra_text)

    def test_isolated_replay_and_byte_exact_reverse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stock_csv = root / 'stock.csv'
            stock_csv.write_bytes(_make_rules_csv(self.stock).encode('utf-8'))

            base_dir = root / 'base'
            (base_dir / 'overlay' / 'data' / 'campaign').mkdir(parents=True)
            (base_dir / 'overlay' / 'data' / 'other.txt').write_text(
                'keep-untouched\n', encoding='utf-8'
            )
            (base_dir / 'overlay' / RULES).write_bytes(
                _make_rules_csv(self.base_overlay).encode('utf-8')
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(
                    [
                        [kind, path, key, 'verified_write']
                        for kind, path, key in sorted(self.base_receipts)
                    ]
                ),
                encoding='utf-8',
            )

            out_dir = root / 'out'
            cand_dir = replay(base_dir, stock_csv, out_dir)
            self.assertEqual(
                json.loads((cand_dir / 'result.json').read_text(encoding='utf-8')),
                [
                    ['csv', RULES, spec.target_key_str, 'verified_write']
                    for spec in SPECS
                ],
            )
            receipts = json.loads(
                (cand_dir / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(receipts), len(self.base_receipts) + len(TARGET_KEYS))
            self.assertEqual(
                (cand_dir / 'overlay' / 'data' / 'other.txt').read_text(
                    encoding='utf-8'
                ),
                'keep-untouched\n',
            )

            with self.assertRaisesRegex(ReviewRequired, '已包含目标回执'):
                replay(cand_dir, stock_csv, root / 'out2')


if __name__ == '__main__':
    unittest.main()

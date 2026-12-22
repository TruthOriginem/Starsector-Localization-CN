"""Unit tests for InesisZGRhubTurnIn$options extended-target reconciliation."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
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

from .guards import (
    CHINESE_OPTION,
    DOWNSTREAM_RULE_ID,
    ENGLISH_OPTION,
    SOURCE_KEY,
    SOURCE_RULE_ID,
    TARGET_KEY,
    TARGET_KEY_STR,
    TARGET_RULE_ID,
    WITNESS_CONTROLS,
    verify_legacy_sources,
    verify_overlay,
)
from .replay import replay


def _make_stock_rows() -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    for rid, controls in WITNESS_CONTROLS.items():
        row = {
            'id': rid,
            'trigger': controls.get('trigger', ''),
            'conditions': controls.get('conditions', ''),
            'script': controls.get('script', ''),
            'text': controls.get('text', ''),
            'options': controls.get('options', ''),
            'notes': controls.get('notes', ''),
        }
        rows[rid] = row
    rows[SOURCE_RULE_ID]['options'] = ENGLISH_OPTION
    rows[TARGET_RULE_ID]['options'] = ENGLISH_OPTION
    rows['InesisZGRhubBack']['options'] = 'defaultBackConv:"Maybe later."'
    return rows


def _make_rules_csv(rows: dict[str, dict[str, str]]) -> str:
    import csv
    import io

    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    cols = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer.writerow(cols)
    for row in rows.values():
        writer.writerow([row[c] for c in cols])
    return buf.getvalue()


class ExtendedReconcileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old_reloc = rule_key('old_reloc', 'options')
        self.new_reloc = rule_key('new_reloc', 'options')
        self.ext_src = SOURCE_KEY
        self.ext_dst = TARGET_KEY
        self.ext_dst2 = rule_key('InesisZGRhubTurnInExtra', 'options')
        self.retired = rule_key('retired_rule', 'options')
        self.inventory = {
            self.old_reloc: Candidate(*self.old_reloc, 'missing_key', 'A', '甲', None),
            self.ext_src: Candidate(
                *self.ext_src,
                'review_rule_action_or_markup',
                ENGLISH_OPTION,
                CHINESE_OPTION,
                ENGLISH_OPTION,
            ),
            self.retired: Candidate(*self.retired, 'missing_key', 'B', '乙', None),
        }
        self.closures = {self.retired: Closure('not_loaded', 'missing_key')}
        self.relocated = {self.old_reloc: (self.new_reloc,)}
        self.extended = {self.ext_src: (self.ext_dst,)}

    def test_canonical_registry_contains_inesis_extension(self) -> None:
        self.assertEqual(EXTENDED[SOURCE_KEY], (TARGET_KEY,))
        self.assertNotIn(SOURCE_KEY, RELOCATED)

    def test_baseline_without_extended_receipt_keeps_single_target(self) -> None:
        res = reconcile(
            self.inventory,
            {self.ext_src, self.new_reloc},
            self.relocated,
            self.closures,
            self.extended,
        )
        self.assertEqual(res[self.ext_src], Resolution('verified_write', self.ext_src))
        self.assertEqual(
            res[self.old_reloc], Resolution('verified_write', self.new_reloc)
        )

    def test_extended_receipt_attaches_additional_target_without_double_count(
        self,
    ) -> None:
        res = reconcile(
            self.inventory,
            {self.ext_src, self.ext_dst, self.new_reloc},
            self.relocated,
            self.closures,
            self.extended,
        )
        self.assertEqual(set(res), set(self.inventory))
        self.assertNotIn(self.ext_dst, res)
        self.assertEqual(
            res[self.ext_src],
            Resolution('verified_write', self.ext_src, (self.ext_dst,)),
        )

    def test_negative_controls_for_extended_reconcile(self) -> None:
        # Missing primary old-key receipt
        with self.assertRaisesRegex(ValueError, '缺少原键回执'):
            reconcile(
                self.inventory,
                {self.ext_dst},
                self.relocated,
                self.closures,
                self.extended,
            )
        # Partial multi-target extension
        with self.assertRaisesRegex(ValueError, '扩展目标回执不完整'):
            reconcile(
                self.inventory,
                {self.ext_src, self.ext_dst},
                self.relocated,
                self.closures,
                {self.ext_src: (self.ext_dst, self.ext_dst2)},
            )
        # Unregistered extended target still rejected
        with self.assertRaisesRegex(ValueError, '无法对应旧译文'):
            reconcile(
                self.inventory,
                {self.ext_src, self.ext_dst},
                self.relocated,
                self.closures,
                {},
            )
        # Target collision with inventory or relocated target rejected
        with self.assertRaisesRegex(ValueError, '扩展目标登记'):
            reconcile(
                self.inventory,
                {self.ext_src},
                self.relocated,
                self.closures,
                {self.ext_src: (self.old_reloc,)},
            )
        with self.assertRaisesRegex(ValueError, '扩展目标登记'):
            reconcile(
                self.inventory,
                {self.ext_src},
                self.relocated,
                self.closures,
                {self.ext_src: (self.new_reloc,)},
            )
        # Overlap with closures or relocated rejected
        with self.assertRaisesRegex(ValueError, '扩展目标登记'):
            reconcile(
                self.inventory,
                {self.ext_src},
                self.relocated,
                self.closures,
                {self.retired: (self.ext_dst,)},
            )
        with self.assertRaisesRegex(ValueError, '扩展目标登记'):
            reconcile(
                self.inventory,
                {self.ext_src},
                self.relocated,
                self.closures,
                {self.old_reloc: (self.ext_dst,)},
            )
        # Existing RELOCATED guard remains strict: old key + new key rejected
        with self.assertRaisesRegex(ValueError, '重复写入'):
            reconcile(
                self.inventory,
                {self.old_reloc, self.new_reloc},
                self.relocated,
                self.closures,
                self.extended,
            )


class GuardsAndReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = _make_stock_rows()
        self.orig = {
            k: dict(v) for k, v in self.stock.items() if not k.startswith('Inesis')
        }
        self.loc = copy.deepcopy(self.orig)
        self.loc[SOURCE_RULE_ID]['options'] = CHINESE_OPTION
        self.overlay = copy.deepcopy(self.stock)
        self.overlay[SOURCE_RULE_ID]['options'] = CHINESE_OPTION
        self.overlay[TARGET_RULE_ID]['options'] = CHINESE_OPTION
        self.inventory = {
            SOURCE_KEY: Candidate(
                *SOURCE_KEY,
                'review_rule_action_or_markup',
                ENGLISH_OPTION,
                CHINESE_OPTION,
                ENGLISH_OPTION,
            )
        }

    def test_legacy_and_overlay_guards_positive_and_negative(self) -> None:
        verify_legacy_sources(self.orig, self.loc, self.stock)
        verify_overlay(
            self.inventory, self.stock, self.overlay, {SOURCE_KEY, TARGET_KEY}
        )

        # Baseline state (without target receipt) also passes when target stays English
        base_overlay = copy.deepcopy(self.overlay)
        base_overlay[TARGET_RULE_ID]['options'] = ENGLISH_OPTION
        verify_overlay(self.inventory, self.stock, base_overlay, {SOURCE_KEY})

        # Negative: target receipt without translation or translation without receipt
        with self.assertRaisesRegex(ReviewRequired, '回执状态不符'):
            verify_overlay(
                self.inventory, self.stock, base_overlay, {SOURCE_KEY, TARGET_KEY}
            )
        with self.assertRaisesRegex(ReviewRequired, '回执状态不符'):
            verify_overlay(self.inventory, self.stock, self.overlay, {SOURCE_KEY})

        # Negative: missing old-key receipt
        with self.assertRaisesRegex(ReviewRequired, '缺少既有写入回执'):
            verify_overlay(self.inventory, self.stock, self.overlay, {TARGET_KEY})

        # Negative: control field drift on InesisZGRhubTurnIn
        bad_cond = copy.deepcopy(self.overlay)
        bad_cond[TARGET_RULE_ID]['conditions'] = ''
        with self.assertRaisesRegex(ReviewRequired, '控制字段发生漂移'):
            verify_overlay(
                self.inventory, self.stock, bad_cond, {SOURCE_KEY, TARGET_KEY}
            )

        # Negative: downstream drift
        bad_downstream = copy.deepcopy(self.stock)
        bad_downstream[DOWNSTREAM_RULE_ID]['script'] = 'EndConversation'
        with self.assertRaisesRegex(ReviewRequired, '下游规则'):
            verify_legacy_sources(self.orig, self.loc, bad_downstream)

        # Negative: extra publisher sharing option text
        extra_pub = copy.deepcopy(self.stock)
        extra_pub['OtherRule'] = {
            'id': 'OtherRule',
            'trigger': 'PopulateOptions',
            'conditions': '',
            'script': '',
            'text': '',
            'options': ENGLISH_OPTION,
            'notes': '',
        }
        with self.assertRaisesRegex(ReviewRequired, '同文选项发布者集合'):
            verify_legacy_sources(self.orig, self.loc, extra_pub)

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
            base_rows = copy.deepcopy(self.stock)
            base_rows[SOURCE_RULE_ID]['options'] = CHINESE_OPTION
            (base_dir / 'overlay' / RULES).write_bytes(
                _make_rules_csv(base_rows).encode('utf-8')
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps([['csv', RULES, SOURCE_KEY[2], 'verified_write']]),
                encoding='utf-8',
            )

            out_dir = root / 'out'
            cand_dir = replay(base_dir, stock_csv, out_dir)
            self.assertEqual(
                json.loads((cand_dir / 'result.json').read_text(encoding='utf-8')),
                [['csv', RULES, TARGET_KEY_STR, 'verified_write']],
            )
            self.assertEqual(
                json.loads(
                    (cand_dir / 'verified-mapped.json').read_text(encoding='utf-8')
                ),
                [
                    ['csv', RULES, SOURCE_KEY[2], 'verified_write'],
                    ['csv', RULES, TARGET_KEY_STR, 'verified_write'],
                ],
            )
            self.assertEqual(
                (cand_dir / 'overlay' / 'data' / 'other.txt').read_text(
                    encoding='utf-8'
                ),
                'keep-untouched\n',
            )

            # Negative control: re-running on already patched candidate as base fails
            with self.assertRaisesRegex(ReviewRequired, '已包含目标回执'):
                replay(cand_dir, stock_csv, root / 'out2')


if __name__ == '__main__':
    unittest.main()

"""Unit tests for andradaOfficeBook1sd$text extended-target reconciliation."""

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
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text

from .guards import (
    ANDRADA_REPLIES_BUCKET,
    CHINESE_TEXT,
    ENGLISH_TEXT,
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
        rows[rid] = {
            'id': rid,
            'trigger': controls.get('trigger', ''),
            'conditions': controls.get('conditions', ''),
            'script': controls.get('script', ''),
            'text': controls.get('text', ''),
            'options': controls.get('options', ''),
            'notes': controls.get('notes', ''),
        }
    rows[SOURCE_RULE_ID]['text'] = ENGLISH_TEXT
    rows[TARGET_RULE_ID]['text'] = ENGLISH_TEXT
    for idx, rid in enumerate(ANDRADA_REPLIES_BUCKET, start=1):
        rows[rid]['options'] = f'opt_{idx}:"Option {idx}"'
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
        self.old_reloc = rule_key('old_reloc', 'text')
        self.new_reloc = rule_key('new_reloc', 'text')
        self.ext_src = SOURCE_KEY
        self.ext_dst = TARGET_KEY
        self.ext_dst2 = rule_key('andradaOfficeBook1sdExtra', 'text')
        self.retired = rule_key('retired_rule', 'text')
        self.inventory = {
            self.old_reloc: Candidate(*self.old_reloc, 'missing_key', 'A', '甲', None),
            self.ext_src: Candidate(
                *self.ext_src,
                'same_key_same_source_candidate',
                ENGLISH_TEXT,
                CHINESE_TEXT,
                ENGLISH_TEXT,
            ),
            self.retired: Candidate(*self.retired, 'missing_key', 'B', '乙', None),
        }
        self.closures = {self.retired: Closure('not_loaded', 'missing_key')}
        self.relocated = {self.old_reloc: (self.new_reloc,)}
        self.extended = {self.ext_src: (self.ext_dst,)}

    def test_canonical_registry_contains_andrada_extension(self) -> None:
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
        with self.assertRaisesRegex(ValueError, '缺少原键回执'):
            reconcile(
                self.inventory,
                {self.ext_dst},
                self.relocated,
                self.closures,
                self.extended,
            )
        with self.assertRaisesRegex(ValueError, '扩展目标回执不完整'):
            reconcile(
                self.inventory,
                {self.ext_src, self.ext_dst},
                self.relocated,
                self.closures,
                {self.ext_src: (self.ext_dst, self.ext_dst2)},
            )
        with self.assertRaisesRegex(ValueError, '无法对应旧译文'):
            reconcile(
                self.inventory,
                {self.ext_src, self.ext_dst},
                self.relocated,
                self.closures,
                {},
            )


class GuardsAndReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = _make_stock_rows()
        self.orig = {k: dict(v) for k, v in self.stock.items() if k != TARGET_RULE_ID}
        self.orig['andradaOfficeBook']['script'] = '$askedServeAndrada = true 1'
        self.orig['andradaOfficeBook']['options'] = (
            'andradaOffice_book2:"Uh, thanks."\n'
            'andradaOffice_book1:"I\'ll be sure to study it. Constantly."'
        )
        self.loc = copy.deepcopy(self.orig)
        self.loc[SOURCE_RULE_ID]['text'] = CHINESE_TEXT
        self.overlay = copy.deepcopy(self.stock)
        self.overlay[SOURCE_RULE_ID]['text'] = CHINESE_TEXT
        self.overlay[TARGET_RULE_ID]['text'] = CHINESE_TEXT
        self.inventory = {
            SOURCE_KEY: Candidate(
                *SOURCE_KEY,
                'same_key_same_source_candidate',
                ENGLISH_TEXT,
                CHINESE_TEXT,
                ENGLISH_TEXT,
            )
        }

    def test_token_before_hanzi_passes_strict_guard(self) -> None:
        self.assertIsNone(check_rule_text(ENGLISH_TEXT, CHINESE_TEXT))
        self.assertIsNotNone(check_rule_text(ENGLISH_TEXT, '"很好。" $heOrSheX坚定。'))

    def test_legacy_and_overlay_guards_positive_and_negative(self) -> None:
        verify_legacy_sources(self.orig, self.loc, self.stock)
        verify_overlay(
            self.inventory, self.stock, self.overlay, {SOURCE_KEY, TARGET_KEY}
        )

        base_overlay = copy.deepcopy(self.overlay)
        base_overlay[TARGET_RULE_ID]['text'] = ENGLISH_TEXT
        verify_overlay(self.inventory, self.stock, base_overlay, {SOURCE_KEY})

        with self.assertRaisesRegex(ReviewRequired, '回执状态不符'):
            verify_overlay(
                self.inventory, self.stock, base_overlay, {SOURCE_KEY, TARGET_KEY}
            )
        with self.assertRaisesRegex(ReviewRequired, '回执状态不符'):
            verify_overlay(self.inventory, self.stock, self.overlay, {SOURCE_KEY})
        with self.assertRaisesRegex(ReviewRequired, '缺少既有写入回执'):
            verify_overlay(self.inventory, self.stock, self.overlay, {TARGET_KEY})

        bad_cond = copy.deepcopy(self.overlay)
        bad_cond[TARGET_RULE_ID]['script'] = 'FireAll AndradaOfficeReplies'
        with self.assertRaisesRegex(ReviewRequired, '控制字段发生漂移'):
            verify_overlay(
                self.inventory, self.stock, bad_cond, {SOURCE_KEY, TARGET_KEY}
            )

        bad_replies = copy.deepcopy(self.stock)
        bad_replies['defaultAndradaOfficeReplies1']['conditions'] = ''
        with self.assertRaisesRegex(ReviewRequired, '下游规则'):
            verify_legacy_sources(self.orig, self.loc, bad_replies)

        extra_pub = copy.deepcopy(self.stock)
        extra_pub['OtherRule'] = {
            'id': 'OtherRule',
            'trigger': 'DialogOptionSelected',
            'conditions': '',
            'script': '',
            'text': ENGLISH_TEXT,
            'options': '',
            'notes': '',
        }
        with self.assertRaisesRegex(ReviewRequired, '同文正文规则集合'):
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
            base_rows[SOURCE_RULE_ID]['text'] = CHINESE_TEXT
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

            with self.assertRaisesRegex(ReviewRequired, '已包含目标回执'):
                replay(cand_dir, stock_csv, root / 'out2')


if __name__ == '__main__':
    unittest.main()

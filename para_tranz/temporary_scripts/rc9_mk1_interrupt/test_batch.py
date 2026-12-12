"""Unit tests for mk1_wreckDetails$text and gaDHO_mk1explore8interruptD/Calt."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    known_closures,
    reconcile,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)

from . import guards
from .replay import replay

REPLAY_INPUTS = ('RC9_MK1_BASE', 'RC9_INVENTORY', 'RC9_STOCK_RULES')


def _rc8_rows(*, translated: bool) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(values)
        | {
            'text': values.get('text', ''),
            'options': values.get('options', ''),
            'notes': values.get('notes', ''),
        }
        for rid, values in guards.WITNESS_CONTROLS.items()
        if rid not in (guards.INTERRUPT_D_RULE, guards.INTERRUPT_CALT_RULE)
    }
    rows[guards.MK1_WRECK_RULE]['text'] = (
        guards.MK1_WRECK_ZH if translated else guards.MK1_WRECK_RC8_EN
    )
    rows[guards.INTERRUPT_C_RULE]['text'] = (
        guards.INTERRUPT_RC8_TEXT_ZH if translated else guards.INTERRUPT_RC8_TEXT_EN
    )
    rows[guards.INTERRUPT_C_RULE]['options'] = (
        guards.INTERRUPT_ZH_OPT if translated else guards.INTERRUPT_STOCK_OPT
    )
    return rows


def _rc9_rows(
    *, written: bool, base_c_opt_written: bool = True
) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(values)
        | {
            'text': values.get('text', ''),
            'options': values.get('options', ''),
            'notes': values.get('notes', ''),
        }
        for rid, values in guards.WITNESS_CONTROLS.items()
    }
    rows[guards.MK1_WRECK_RULE]['text'] = (
        guards.MK1_WRECK_ZH if written else guards.MK1_WRECK_RC9_EN
    )
    rows[guards.INTERRUPT_C_RULE]['text'] = guards.INTERRUPT_RC9_TEXT_EN
    rows[guards.INTERRUPT_C_RULE]['options'] = (
        guards.INTERRUPT_ZH_OPT if base_c_opt_written else guards.INTERRUPT_STOCK_OPT
    )
    rows[guards.INTERRUPT_D_RULE]['text'] = guards.INTERRUPT_RC9_TEXT_EN
    rows[guards.INTERRUPT_D_RULE]['options'] = (
        guards.INTERRUPT_ZH_OPT if written else guards.INTERRUPT_STOCK_OPT
    )
    rows[guards.INTERRUPT_CALT_RULE]['text'] = guards.INTERRUPT_RC9_TEXT_EN
    rows[guards.INTERRUPT_CALT_RULE]['options'] = guards.INTERRUPT_STOCK_OPT
    rows['mk1_wreckDetailsFirstTime']['text'] = 'first'
    rows['mk1_explore7']['text'] = 'explore7'
    rows['mk1_explore7']['options'] = 'mk1_continue8:Continue'
    rows['mk1_explore8']['text'] = 'explore8'
    rows['gaDHO_mk1explore8interruptA']['text'] = 'intA'
    rows['gaDHO_mk1explore8interruptA']['options'] = (
        'aDHO_mk1explore8interrupt2:Continue'
    )
    rows['gaDHO_mk1explore8interruptOutB']['text'] = 'outB'
    return rows


def _inventory() -> dict[guards.Key, Candidate]:
    items: list[tuple[guards.Key, Candidate]] = []
    for idx in range(12922):
        k = ('csv', RULES, f'rules.csv#pad{idx}$text')
        items.append(
            (
                k,
                Candidate(
                    'csv', RULES, k[2], 'unchanged', f's{idx}', f't{idx}', f's{idx}'
                ),
            )
        )
    items[guards.MK1_WRECK_INDEX] = (
        guards.MK1_WRECK_KEY,
        Candidate(
            'csv',
            RULES,
            guards.MK1_WRECK_KEY_STR,
            'changed_source',
            guards.MK1_WRECK_RC8_EN,
            guards.MK1_WRECK_ZH,
            guards.MK1_WRECK_RC9_EN,
        ),
    )
    items[guards.INTERRUPT_C_TEXT_INDEX] = (
        guards.INTERRUPT_C_TEXT_KEY,
        Candidate(
            'csv',
            RULES,
            guards.INTERRUPT_C_TEXT_KEY_STR,
            'changed_source',
            guards.INTERRUPT_RC8_TEXT_EN,
            guards.INTERRUPT_RC8_TEXT_ZH,
            guards.INTERRUPT_RC9_TEXT_EN,
        ),
    )
    items[guards.INTERRUPT_C_OPT_INDEX] = (
        guards.INTERRUPT_C_OPT_KEY,
        Candidate(
            'csv',
            RULES,
            guards.INTERRUPT_C_OPT_KEY_STR,
            'review_rule_action_or_markup',
            guards.INTERRUPT_STOCK_OPT,
            guards.INTERRUPT_ZH_OPT,
            guards.INTERRUPT_STOCK_OPT,
        ),
    )
    return dict(items)


class Mk1InterruptUnitTest(unittest.TestCase):
    def test_approvals_and_legacy_sources(self) -> None:
        wreck, d_opt = guards.approvals()
        self.assertEqual(wreck.key, guards.MK1_WRECK_KEY_STR)
        self.assertEqual(wreck.translation, guards.MK1_WRECK_ZH)
        self.assertEqual(d_opt.key, guards.INTERRUPT_D_OPT_KEY_STR)
        self.assertEqual(d_opt.translation, guards.INTERRUPT_ZH_OPT)

        stock = _rc9_rows(written=False, base_c_opt_written=False)
        guards.verify_legacy_sources(
            _rc8_rows(translated=False),
            _rc8_rows(translated=True),
            stock,
        )

        bad_rc8 = _rc8_rows(translated=False)
        bad_rc8[guards.INTERRUPT_D_RULE] = stock[guards.INTERRUPT_D_RULE]
        with self.assertRaisesRegex(ReviewRequired, '不应存在 RC9 新增规则'):
            guards.verify_legacy_sources(bad_rc8, _rc8_rows(translated=True), stock)

        bad_stock = _rc9_rows(written=False, base_c_opt_written=False)
        bad_stock[guards.INTERRUPT_CALT_RULE]['text'] = 'changed'
        with self.assertRaisesRegex(ReviewRequired, '同源 C 规则见证不符'):
            guards.verify_legacy_sources(
                _rc8_rows(translated=False), _rc8_rows(translated=True), bad_stock
            )

    def test_overlay_guard_accepts_pair_and_rejects_held_or_partial(self) -> None:
        inv = _inventory()
        stock = _rc9_rows(written=False, base_c_opt_written=False)
        base = _rc9_rows(written=False, base_c_opt_written=True)
        cand = _rc9_rows(written=True, base_c_opt_written=True)

        base_receipts = {guards.INTERRUPT_C_OPT_KEY}
        cand_receipts = base_receipts | set(guards.WRITE_TARGET_KEYS)

        guards.verify_overlay(inv, stock, base, base_receipts)
        guards.verify_overlay(inv, stock, cand, cand_receipts)

        # Missing prerequisite C$options receipt rejected.
        with self.assertRaisesRegex(ReviewRequired, '前置回执'):
            guards.verify_overlay(inv, stock, cand, set(guards.WRITE_TARGET_KEYS))

        # Partial write (only one of the two keys) rejected.
        for single in guards.WRITE_TARGET_KEYS:
            with self.assertRaisesRegex(ReviewRequired, '成对写入或同时留空'):
                guards.verify_overlay(inv, stock, cand, base_receipts | {single})

        # Unreachable Calt receipts rejected.
        for held in guards.HELD_RECEIPT_KEYS:
            with self.subTest(held=held[2]):
                with self.assertRaisesRegex(ReviewRequired, '不得写入回执'):
                    guards.verify_overlay(inv, stock, cand, cand_receipts | {held})

        # Reject any modification to Calt fields.
        for rid, field, _ in guards.HELD_TARGET_FIELDS:
            with self.subTest(drifted=f'{rid}.{field}'):
                drifted = _rc9_rows(written=True, base_c_opt_written=True)
                drifted[rid][field] = 'modified'
                with self.assertRaisesRegex(ReviewRequired, '必须保持 RC9 原版不变'):
                    guards.verify_overlay(inv, stock, drifted, cand_receipts)

        # Control/notes drift rejected.
        bad_ctrl = _rc9_rows(written=True, base_c_opt_written=True)
        bad_ctrl[guards.INTERRUPT_D_RULE]['conditions'] = '$option == mk1_continue8'
        with self.assertRaisesRegex(ReviewRequired, '控制或留审字段发生漂移'):
            guards.verify_overlay(inv, stock, bad_ctrl, cand_receipts)

    def test_reconcile_resolves_wreck_and_extended_d_options(self) -> None:
        inv = _inventory()
        subset_ext = {
            guards.INTERRUPT_C_OPT_KEY: EXTENDED[guards.INTERRUPT_C_OPT_KEY],
        }
        receipts = {guards.INTERRUPT_C_OPT_KEY, *guards.WRITE_TARGET_KEYS}
        res = reconcile(inv, receipts, {}, {}, subset_ext)
        self.assertEqual(res[guards.MK1_WRECK_KEY].status, 'verified_write')
        self.assertEqual(res[guards.MK1_WRECK_KEY].target, guards.MK1_WRECK_KEY)
        self.assertEqual(res[guards.MK1_WRECK_KEY].additional_targets, ())
        self.assertEqual(res[guards.INTERRUPT_C_OPT_KEY].status, 'verified_write')
        self.assertEqual(
            res[guards.INTERRUPT_C_OPT_KEY].target, guards.INTERRUPT_C_OPT_KEY
        )
        self.assertEqual(
            res[guards.INTERRUPT_C_OPT_KEY].additional_targets,
            (guards.INTERRUPT_D_OPT_KEY,),
        )
        self.assertEqual(res[guards.INTERRUPT_C_TEXT_KEY].status, 'pending')

        with self.assertRaisesRegex(ValueError, '无法对应旧译文'):
            reconcile(
                inv,
                receipts | {guards.INTERRUPT_CALT_OPT_KEY},
                {},
                {},
                subset_ext,
            )

    def test_export_terms_check_confirms_zero_new_exports(self) -> None:
        self.assertEqual(guards.EXPORT_FIELDS, {})
        old = _rc8_rows(translated=False)
        localized = _rc8_rows(translated=True)
        stock = _rc9_rows(written=False, base_c_opt_written=False)
        current = _rc9_rows(written=True, base_c_opt_written=True)
        previous = [
            {
                'key': guards.MK1_WRECK_KEY_STR,
                'original': guards.MK1_WRECK_RC8_EN,
                'translation': guards.MK1_WRECK_ZH,
            },
            {
                'key': guards.INTERRUPT_C_TEXT_KEY_STR,
                'original': guards.INTERRUPT_RC8_TEXT_EN,
                'translation': guards.INTERRUPT_RC8_TEXT_ZH,
            },
        ]
        self.assertEqual(
            guards.verify_export_terms(old, localized, stock, current, previous),
            set(),
        )

        # Reject if D$text or Calt$options is already in previous project entries.
        for forbidden in (
            guards.INTERRUPT_D_TEXT_KEY_STR,
            guards.INTERRUPT_D_OPT_KEY_STR,
            guards.INTERRUPT_CALT_OPT_KEY_STR,
            guards.INTERRUPT_CALT_TEXT_KEY_STR,
        ):
            with self.assertRaisesRegex(guards.ExportRejected, '不应包含'):
                guards.verify_export_terms(
                    old,
                    localized,
                    stock,
                    current,
                    [
                        *previous,
                        {'key': forbidden, 'original': 'x', 'translation': 'y'},
                    ],
                )

        # Reject if #12920 C$text is missing or drifted in previous project entries.
        with self.assertRaisesRegex(guards.ExportRejected, '缺失或重复'):
            guards.verify_export_terms(old, localized, stock, current, [])

        with self.assertRaisesRegex(guards.ExportRejected, '缺失或重复'):
            guards.verify_export_terms(old, localized, stock, current, previous[:1])
        # Reject a partial migration; accept a complete pair without new terms.
        bad_curr = _rc9_rows(written=True, base_c_opt_written=True)
        bad_curr[guards.INTERRUPT_D_RULE]['text'] = guards.INTERRUPT_RC8_TEXT_ZH
        with self.assertRaisesRegex(guards.ExportRejected, 'C/D 正文'):
            guards.verify_export_terms(old, localized, stock, bad_curr, previous)
        bad_curr[guards.INTERRUPT_C_RULE]['text'] = guards.INTERRUPT_RC8_TEXT_ZH
        self.assertEqual(
            guards.verify_export_terms(old, localized, stock, bad_curr, previous), set()
        )

    def test_interrupt_text_pair(self) -> None:
        inv = _inventory()
        stock = _rc9_rows(written=False, base_c_opt_written=False)
        cand = _rc9_rows(written=True)
        before = {guards.INTERRUPT_C_OPT_KEY, *guards.WRITE_TARGET_KEYS}
        full = before | set(guards.TEXT_PAIR)
        guards.verify_overlay(inv, stock, cand, before)
        for item in guards.text_approvals():
            cand[item.rule_id]['text'] = item.translation
        guards.verify_overlay(inv, stock, cand, full)
        ext = {
            k: EXTENDED[k]
            for k in (guards.INTERRUPT_C_OPT_KEY, guards.INTERRUPT_C_TEXT_KEY)
        }
        result = reconcile(inv, full, {}, {}, ext)[guards.INTERRUPT_C_TEXT_KEY]
        self.assertEqual(result.status, 'verified_write')
        self.assertEqual(result.additional_targets, (guards.INTERRUPT_D_TEXT_KEY,))
        for missing in (
            *guards.TEXT_PAIR,
            guards.INTERRUPT_C_OPT_KEY,
            guards.INTERRUPT_D_OPT_KEY,
        ):
            with self.subTest(missing=missing), self.assertRaises(ReviewRequired):
                guards.verify_overlay(inv, stock, cand, full - {missing})
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inv, stock, cand, before)
        for rid in (
            guards.INTERRUPT_C_RULE,
            guards.INTERRUPT_D_RULE,
            guards.INTERRUPT_CALT_RULE,
        ):
            for value in (
                guards.INTERRUPT_RC9_TEXT_EN
                if rid != guards.INTERRUPT_CALT_RULE
                else guards.INTERRUPT_RC8_TEXT_ZH,
                'drift',
            ):
                changed = cand | {rid: cand[rid] | {'text': value}}
                with self.subTest(rid=rid), self.assertRaises(ReviewRequired):
                    guards.verify_overlay(inv, stock, changed, full)

    @unittest.skipUnless(
        all(os.environ.get(name) for name in REPLAY_INPUTS),
        '需要本地 RC9 基底、盘点与原版 rules.csv',
    )
    def test_isolated_replay_in_temp(self) -> None:
        base, inventory, stock = (Path(os.environ[name]) for name in REPLAY_INPUTS)
        with TemporaryDirectory(prefix='mk1-interrupt-test-') as tmp:
            out = Path(tmp) / 'run'
            cand = replay(
                base,
                stock,
                out,
                inventory_path=inventory,
            )
            result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(
                result,
                [
                    ['csv', RULES, guards.MK1_WRECK_KEY_STR, 'verified_write'],
                    ['csv', RULES, guards.INTERRUPT_D_OPT_KEY_STR, 'verified_write'],
                ],
            )
            nxt = replay(
                cand,
                stock,
                Path(tmp) / 'next',
                inventory_path=inventory,
                interrupt_text=True,
            )
            result = json.loads((nxt / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(
                result, [[*key, 'verified_write'] for key in guards.TEXT_PAIR]
            )
            closures = known_closures()
            self.assertNotIn(guards.MK1_WRECK_KEY, closures)
            self.assertNotIn(guards.INTERRUPT_C_OPT_KEY, closures)


if __name__ == '__main__':
    unittest.main()

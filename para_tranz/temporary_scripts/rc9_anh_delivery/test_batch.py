"""Unit tests for the isolated RC9 ANH delivery script migration."""

from __future__ import annotations

import json
import os
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Resolution,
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

REPLAY_INPUTS = ('RC9_ANH_BASE', 'RC9_INVENTORY', 'RC9_STOCK_RULES')


def _rc8_rows(*, translated: bool) -> dict[str, dict[str, str]]:
    return {
        'anhDiktatPatrolBothEnd': dict(guards.WITNESS_RULES['anhDiktatPatrolBothEnd'])
        | {'text': 'both text', 'options': 'anh_diktatPatrolQuestEnd:Cut'},
        guards.QUEST_END_RULE: {
            'id': guards.QUEST_END_RULE,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == anh_diktatPatrolQuestEnd',
            'script': (
                guards.RC8_QUEST_END_SCRIPT_ZH
                if translated
                else guards.RC8_QUEST_END_SCRIPT_EN
            ),
            'text': 'quest end text',
            'options': 'cutCommLink:Continue',
            'notes': '',
        },
        guards.ONLY_KID_END_RULE: {
            'id': guards.ONLY_KID_END_RULE,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == anh_completeDeliveryOnlyKidDone',
            'script': guards.RC8_DELIVERY_CONTROL_SCRIPT,
            'text': 'kid2 text',
            'options': '',
            'notes': '',
        },
        guards.COMPLETE_DELIVERY_RULE: {
            'id': guards.COMPLETE_DELIVERY_RULE,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == anh_completeDelivery',
            'script': guards.RC8_DELIVERY_CONTROL_SCRIPT,
            'text': 'complete text',
            'options': '',
            'notes': '',
        },
    }


def _rc9_rows(*, translated_quest_end: bool) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(values)
        | {
            'script': values.get('script', ''),
            'text': values.get('text', ''),
            'options': values.get('options', ''),
            'notes': values.get('notes', ''),
        }
        for rid, values in guards.WITNESS_RULES.items()
    }
    rows[guards.SDR_UPDATE_RULE] = dict(guards.SDR_UPDATE_SPEC)
    rows[guards.QUEST_END_RULE]['script'] = (
        guards.RC9_ZH_QUEST_END_SCRIPT
        if translated_quest_end
        else guards.RC9_STOCK_QUEST_END_SCRIPT
    )
    rows[guards.QUEST_END_RULE]['text'] = 'quest end text'
    rows[guards.QUEST_END_RULE]['options'] = 'cutCommLink:Continue'
    return rows


def _inventory() -> dict[guards.Key, Candidate]:
    items: list[tuple[guards.Key, Candidate]] = []
    for idx in range(guards.INVENTORY_INDEX):
        k = ('csv', RULES, f'rules.csv#pad{idx}$text')
        items.append(
            (
                k,
                Candidate(
                    'csv', RULES, k[2], 'unchanged', f's{idx}', f't{idx}', f's{idx}'
                ),
            )
        )
    items.append(
        (
            guards.TARGET_KEY,
            Candidate(
                'csv',
                RULES,
                guards.TARGET_KEY_STR,
                'changed_source',
                guards.RC8_QUEST_END_SCRIPT_EN,
                guards.RC8_QUEST_END_SCRIPT_ZH,
                guards.RC9_STOCK_QUEST_END_SCRIPT,
            ),
        )
    )
    return dict(items)


class AnhDeliveryUnitTest(unittest.TestCase):
    def test_approval_and_script_guard(self) -> None:
        item = guards.approval()
        self.assertEqual(item.key, guards.TARGET_KEY_STR)
        self.assertEqual(item.rule_id, guards.QUEST_END_RULE)
        self.assertEqual(item.source, guards.RC9_STOCK_QUEST_END_SCRIPT)
        self.assertEqual(item.translation, guards.RC9_ZH_QUEST_END_SCRIPT)

        bad_cases = (
            guards.RC8_QUEST_END_SCRIPT_ZH,
            guards.RC9_ZH_QUEST_END_SCRIPT + '\n$extra = true',
            guards.RC9_ZH_QUEST_END_SCRIPT.replace(
                'FireAll ANHcheckSDRupdate', 'FireBest ANHcheckSDRupdate'
            ),
            guards.RC9_ZH_QUEST_END_SCRIPT.replace('AddTextSmall ', 'AddText '),
            guards.RC9_ZH_QUEST_END_SCRIPT.replace(' highlight', ' bad'),
            guards.RC9_ZH_QUEST_END_SCRIPT.replace('辛达强权', '辛达强权 $leak'),
        )
        for bad in bad_cases:
            with self.subTest(bad=bad):
                with self.assertRaises(ReviewRequired):
                    guards.check_quest_end_script(
                        guards.RC9_STOCK_QUEST_END_SCRIPT, bad
                    )

    def test_legacy_sources_and_overlay_guards_and_reconcile(self) -> None:
        orig = _rc8_rows(translated=False)
        loc = _rc8_rows(translated=True)
        stock = _rc9_rows(translated_quest_end=False)
        overlay_unwritten = _rc9_rows(translated_quest_end=False)
        overlay_written = _rc9_rows(translated_quest_end=True)

        guards.verify_legacy_sources(orig, loc, stock)
        inv = _inventory()

        guards.verify_overlay(inv, stock, overlay_unwritten, set())
        guards.verify_overlay(inv, stock, overlay_written, {guards.TARGET_KEY})

        subset_inv = {guards.TARGET_KEY: inv[guards.TARGET_KEY]}
        res_before = reconcile(subset_inv, set(), {}, {})
        self.assertEqual(res_before[guards.TARGET_KEY], Resolution('pending'))
        res_after = reconcile(subset_inv, {guards.TARGET_KEY}, {}, {})
        self.assertEqual(
            res_after[guards.TARGET_KEY],
            Resolution('verified_write', guards.TARGET_KEY),
        )

    def test_rejects_control_drift_and_invented_receipts(self) -> None:
        orig = _rc8_rows(translated=False)
        loc = _rc8_rows(translated=True)
        stock = _rc9_rows(translated_quest_end=False)
        inv = _inventory()

        # Pure control rules must not be localized in RC8 or altered in RC9.
        bad_loc = {k: dict(v) for k, v in loc.items()}
        bad_loc[guards.ONLY_KID_END_RULE]['script'] += '\nAddTextSmall "x" highlight'
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, bad_loc, stock)

        bad_stock = _rc9_rows(translated_quest_end=False)
        bad_stock[guards.SDR_UPDATE_RULE]['conditions'] = '$global.askoniaStandoff'
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, loc, bad_stock)

        # Overlay must reject receipt/text mismatch and pure-control writes/receipts.
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(
                inv, stock, _rc9_rows(translated_quest_end=True), set()
            )
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(
                inv, stock, _rc9_rows(translated_quest_end=False), {guards.TARGET_KEY}
            )

        for ctrl_rid in (*guards.PURE_CONTROL_RULES, guards.SDR_UPDATE_RULE):
            with self.subTest(ctrl_rid=ctrl_rid):
                bad_overlay = _rc9_rows(translated_quest_end=True)
                bad_overlay[ctrl_rid]['script'] = 'AddTextSmall "bad" highlight'
                with self.assertRaises(ReviewRequired):
                    guards.verify_overlay(inv, stock, bad_overlay, {guards.TARGET_KEY})
                bad_receipt = ('csv', RULES, f'rules.csv#{ctrl_rid}$script')
                with self.assertRaises(ReviewRequired):
                    guards.verify_overlay(
                        inv,
                        stock,
                        _rc9_rows(translated_quest_end=True),
                        {guards.TARGET_KEY, bad_receipt},
                    )

        # Synthetic jar consumer check rejects missing SDR_CMD or missing ANH flag.
        with TemporaryDirectory() as tmp:
            core = Path(tmp)
            api_jar = core / 'starfarer.api.jar'
            with zipfile.ZipFile(api_jar, 'w') as zf:
                for cls_path, syms in guards.JAR_CONSUMERS:
                    zf.writestr(cls_path, b'\x00'.join(syms))
            guards.verify_jar_consumers(core)

            with zipfile.ZipFile(api_jar, 'w') as zf:
                for cls_path, syms in guards.JAR_CONSUMERS:
                    if 'SDR_CMD' in cls_path:
                        continue
                    zf.writestr(cls_path, b'\x00'.join(syms))
            with self.assertRaises(ReviewRequired):
                guards.verify_jar_consumers(core)

    @unittest.skipUnless(
        all(os.environ.get(name) for name in REPLAY_INPUTS),
        '需要本地显式 RC9 基底、盘点与原版 rules.csv',
    )
    def test_isolated_replay_in_temp(self) -> None:
        base, inventory, stock = (Path(os.environ[name]) for name in REPLAY_INPUTS)
        with TemporaryDirectory(prefix='rc9-anh-delivery-ut-') as tmp:
            cand = replay(base, stock, Path(tmp) / 'run', inventory_path=inventory)
            result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(
                result,
                [['csv', RULES, guards.TARGET_KEY_STR, 'verified_write']],
            )
            inv_data = json.loads(inventory.read_text(encoding='utf-8'))
            inv_map = {(r[0], r[1], r[2]): Candidate(*r) for r in inv_data}
            ledger = json.loads(
                (cand / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            receipts = {(r[0], r[1], r[2]) for r in ledger}
            res = reconcile(inv_map, receipts, RELOCATED, known_closures(), EXTENDED)
            self.assertEqual(
                res[guards.TARGET_KEY],
                Resolution('verified_write', guards.TARGET_KEY),
            )

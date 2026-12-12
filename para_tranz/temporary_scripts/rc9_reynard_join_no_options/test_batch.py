"""Unit tests for the isolated Reynard Hannan join-rejection option relocations."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    known_closures,
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    ExportRejected,
    verify_reynard_revisions,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)

from . import guards
from .replay import replay

REPLAY_INPUTS = ('RC9_REYNARD_BASE', 'RC9_INVENTORY', 'RC9_STOCK_RULES')


def _rc8_rows(*, translated: bool) -> dict[str, dict[str, str]]:
    return {
        guards.OLD_NO_RULE: {
            'id': guards.OLD_NO_RULE,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == rh_joinLeague\n!HA_CMD canJoinLeague',
            'script': guards.RC8_NO_SCRIPT_ZH
            if translated
            else guards.RC8_NO_SCRIPT_EN,
            'text': guards.RC8_TEXT_ZH if translated else guards.RC8_NO_TEXT_EN,
            'options': (
                guards.ZH_NO_MORE_OPTIONS
                if translated
                else guards.STOCK_NO_MORE_OPTIONS
            ),
            'notes': '',
        },
        guards.OLD_DEV_RULE: {
            'id': guards.OLD_DEV_RULE,
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == rh_joinLeague\n!HA_CMD canJoinLeague\n$global.isDevMode'
            ),
            'script': (
                guards.RC8_DEV_SCRIPT_ZH if translated else guards.RC8_DEV_SCRIPT_EN
            ),
            'text': guards.RC8_TEXT_ZH if translated else guards.RC8_DEV_TEXT_EN,
            'options': (
                guards.RC8_DEV_OPTIONS_ZH if translated else guards.RC8_DEV_OPTIONS_EN
            ),
            'notes': '',
        },
    }


def _rc9_rows(*, translated_options: bool) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(values)
        | {
            'text': values.get('text', ''),
            'options': values.get('options', ''),
            'notes': values.get('notes', ''),
        }
        for rid, values in guards.WITNESS_CONTROLS.items()
    }
    rows['RHannanMsgFollowJoinLeague']['text'] = '"Did you,"'
    rows['plReynardHannanJoinLeague']['options'] = (
        'rh_joinLeague:"I\'d like to talk to you about joining the Persean League."'
    )
    rows['plReynardHannanJoinSelYesDev']['text'] = 'blankly'
    rows['plReynardHannanJoinSelYesDev']['options'] = 'rh_joinLeague2:"Go on..."'
    rows[guards.NEW_NO_MORE_RULE]['options'] = (
        guards.ZH_NO_MORE_OPTIONS
        if translated_options
        else guards.STOCK_NO_MORE_OPTIONS
    )
    rows[guards.NEW_NO_MORE_DEV_RULE]['options'] = (
        guards.ZH_NO_MORE_DEV_OPTIONS
        if translated_options
        else guards.STOCK_NO_MORE_DEV_OPTIONS
    )
    return rows


def _inventory() -> dict[guards.Key, Candidate]:
    items: list[tuple[guards.Key, Candidate]] = []
    for idx in range(11579):
        k = ('csv', RULES, f'rules.csv#pad{idx}$text')
        items.append(
            (
                k,
                Candidate(
                    'csv', RULES, k[2], 'unchanged', f's{idx}', f't{idx}', f's{idx}'
                ),
            )
        )
    items[11578] = (
        ('csv', RULES, 'rules.csv#pad11578$text'),
        Candidate('csv', RULES, 'rules.csv#pad11578$text', 'unchanged', 's', 't', 's'),
    )
    items.extend(
        [
            (
                ('csv', RULES, f'rules.csv#{guards.OLD_NO_RULE}$script'),
                Candidate(
                    'csv',
                    RULES,
                    f'rules.csv#{guards.OLD_NO_RULE}$script',
                    'changed_source',
                    guards.RC8_NO_SCRIPT_EN,
                    guards.RC8_NO_SCRIPT_ZH,
                    '',
                ),
            ),
            (
                ('csv', RULES, f'rules.csv#{guards.OLD_NO_RULE}$text'),
                Candidate(
                    'csv',
                    RULES,
                    f'rules.csv#{guards.OLD_NO_RULE}$text',
                    'changed_source',
                    guards.RC8_NO_TEXT_EN,
                    guards.RC8_TEXT_ZH,
                    guards.RC9_NO_TEXT,
                ),
            ),
            (
                guards.OLD_NO_OPT_KEY,
                Candidate(
                    'csv',
                    RULES,
                    guards.OLD_NO_OPT_KEY_STR,
                    'changed_source',
                    guards.STOCK_NO_MORE_OPTIONS,
                    guards.ZH_NO_MORE_OPTIONS,
                    'rh_joinLeagueNoMore:Continue',
                ),
            ),
            (
                ('csv', RULES, f'rules.csv#{guards.OLD_DEV_RULE}$script'),
                Candidate(
                    'csv',
                    RULES,
                    f'rules.csv#{guards.OLD_DEV_RULE}$script',
                    'missing_key',
                    guards.RC8_DEV_SCRIPT_EN,
                    guards.RC8_DEV_SCRIPT_ZH,
                    None,
                ),
            ),
            (
                ('csv', RULES, f'rules.csv#{guards.OLD_DEV_RULE}$text'),
                Candidate(
                    'csv',
                    RULES,
                    f'rules.csv#{guards.OLD_DEV_RULE}$text',
                    'missing_key',
                    guards.RC8_DEV_TEXT_EN,
                    guards.RC8_TEXT_ZH,
                    None,
                ),
            ),
            (
                guards.OLD_DEV_OPT_KEY,
                Candidate(
                    'csv',
                    RULES,
                    guards.OLD_DEV_OPT_KEY_STR,
                    'missing_key',
                    guards.RC8_DEV_OPTIONS_EN,
                    guards.RC8_DEV_OPTIONS_ZH,
                    None,
                ),
            ),
        ]
    )
    return dict(items)


class ReynardJoinNoOptionsUnitTest(unittest.TestCase):
    def test_approvals_and_legacy_source_checks(self) -> None:
        items = guards.approvals()
        self.assertEqual(len(items), 2)
        self.assertEqual(
            [item.key for item in items],
            [guards.NEW_NO_MORE_OPT_KEY_STR, guards.NEW_NO_MORE_DEV_OPT_KEY_STR],
        )
        self.assertTrue(items[1].translation.startswith('80:devReynardUseBrainWave:'))
        guards.verify_legacy_sources(
            _rc8_rows(translated=False),
            _rc8_rows(translated=True),
            _rc9_rows(translated_options=False),
        )

        bad_stock = _rc9_rows(translated_options=False)
        bad_stock[guards.OLD_DEV_RULE] = _rc8_rows(translated=False)[
            guards.OLD_DEV_RULE
        ]
        with self.assertRaisesRegex(ReviewRequired, '不应再加载'):
            guards.verify_legacy_sources(
                _rc8_rows(translated=False), _rc8_rows(translated=True), bad_stock
            )

    def test_overlay_guard_accepts_pair_and_rejects_held_or_partial_writes(
        self,
    ) -> None:
        inv = _inventory()
        stock = _rc9_rows(translated_options=False)
        untouched = _rc9_rows(translated_options=False)
        translated = _rc9_rows(translated_options=True)

        # Untouched (pre-replay) and paired (post-replay) both pass.
        guards.verify_overlay(inv, stock, untouched, set())
        guards.verify_overlay(inv, stock, translated, set(guards.TARGET_KEYS))

        # Single partial receipt rejected.
        with self.assertRaisesRegex(ReviewRequired, '成对存在或同时留空'):
            guards.verify_overlay(inv, stock, translated, {guards.NEW_NO_MORE_OPT_KEY})

        # Old key double-write rejected.
        with self.assertRaisesRegex(ReviewRequired, '禁止源/目标双写'):
            guards.verify_overlay(
                inv,
                stock,
                translated,
                set(guards.TARGET_KEYS) | {guards.OLD_NO_OPT_KEY},
            )

        # Held #11579/#11580/#11582/#11583 receipts or text/script/Continue rejected.
        for _, key_str, _, _ in guards.HELD_INVENTORY_SPECS:
            with self.subTest(held_receipt=key_str):
                with self.assertRaisesRegex(ReviewRequired, '不得写入回执'):
                    guards.verify_overlay(
                        inv,
                        stock,
                        translated,
                        set(guards.TARGET_KEYS) | {('csv', RULES, key_str)},
                    )

        bad_script = _rc9_rows(translated_options=True)
        bad_script[guards.NEW_NO_MORE_RULE]['script'] = guards.RC8_NO_SCRIPT_ZH
        with self.assertRaisesRegex(ReviewRequired, '控制或留审内容发生漂移'):
            guards.verify_overlay(inv, stock, bad_script, set(guards.TARGET_KEYS))

        bad_continue = _rc9_rows(translated_options=True)
        bad_continue[guards.OLD_NO_RULE]['options'] = 'rh_joinLeagueNoMore:继续'
        with self.assertRaisesRegex(ReviewRequired, '控制或留审内容发生漂移'):
            guards.verify_overlay(inv, stock, bad_continue, set(guards.TARGET_KEYS))

        bad_text = _rc9_rows(translated_options=True)
        bad_text[guards.NEW_NO_MORE_RULE]['text'] = '他关闭了通讯'
        with self.assertRaisesRegex(ReviewRequired, '控制或留审内容发生漂移'):
            guards.verify_overlay(inv, stock, bad_text, set(guards.TARGET_KEYS))

        bad_priority = _rc9_rows(translated_options=True)
        bad_priority[guards.NEW_NO_MORE_DEV_RULE]['options'] = guards.RC8_DEV_OPTIONS_ZH
        with self.assertRaisesRegex(ReviewRequired, '隔离层内容与回执状态不符'):
            guards.verify_overlay(inv, stock, bad_priority, set(guards.TARGET_KEYS))

    def test_reconcile_resolves_both_relocations(self) -> None:
        self.assertEqual(
            RELOCATED[rule_key(guards.OLD_NO_RULE, 'options')],
            (rule_key(guards.NEW_NO_MORE_RULE, 'options'),),
        )
        self.assertEqual(
            RELOCATED[rule_key(guards.OLD_DEV_RULE, 'options')],
            (rule_key(guards.NEW_NO_MORE_DEV_RULE, 'options'),),
        )
        inv = _inventory()
        subset_relocated = {
            guards.OLD_NO_OPT_KEY: RELOCATED[guards.OLD_NO_OPT_KEY],
            guards.OLD_DEV_OPT_KEY: RELOCATED[guards.OLD_DEV_OPT_KEY],
        }
        res = reconcile(inv, set(guards.TARGET_KEYS), subset_relocated, {})
        self.assertEqual(res[guards.OLD_NO_OPT_KEY].status, 'verified_write')
        self.assertEqual(res[guards.OLD_NO_OPT_KEY].target, guards.NEW_NO_MORE_OPT_KEY)
        self.assertEqual(res[guards.OLD_DEV_OPT_KEY].status, 'verified_write')
        self.assertEqual(
            res[guards.OLD_DEV_OPT_KEY].target, guards.NEW_NO_MORE_DEV_OPT_KEY
        )
        for _, key_str, _, _ in guards.HELD_INVENTORY_SPECS:
            self.assertEqual(res[('csv', RULES, key_str)].status, 'pending')

    def test_split_review_excludes_translated_exits_and_empty_script(self) -> None:
        old = _rc8_rows(translated=False)
        localized = _rc8_rows(translated=True)
        stock = _rc9_rows(translated_options=False)
        current = _rc9_rows(translated_options=True)
        first = guards.OLD_NO_RULE
        prior: list[dict[str, object]] = [
            dict(
                key=f'rules.csv#{first}${field}',
                original=old[first][field],
                translation=localized[first][field],
            )
            for field in ('text', 'options')
        ]
        keys = verify_reynard_revisions(old, localized, stock, current, prior)
        self.assertEqual(
            keys,
            {
                'rules.csv#plReynardHannanJoinSelNo$text',
                'rules.csv#plReynardHannanJoinSelNo$options',
                'rules.csv#plReynardHannanJoinSelNoMore$text',
                'rules.csv#plReynardHannanJoinSelNoMore$script',
                'rules.csv#plReynardHannanJoinSelNoMoreDEV$text',
                'rules.csv#plReynardHannanJoinSelNoMoreDEV$script',
            },
        )
        for rows in (
            prior[:1],
            prior + prior,
            prior + [prior[0] | {'key': f'rules.csv#{guards.NEW_NO_MORE_RULE}$text'}],
            [prior[0], prior[1] | {'translation': 'other'}],
        ):
            with self.assertRaises(ExportRejected):
                verify_reynard_revisions(old, localized, stock, current, rows)
        for rid, field in (
            (first, 'options'),
            (guards.NEW_NO_MORE_RULE, 'options'),
            (guards.NEW_NO_MORE_RULE, 'text'),
            (guards.NEW_NO_MORE_DEV_RULE, 'script'),
            ('plReynardHannanJoinLeague', 'options'),
        ):
            drift = _rc9_rows(translated_options=True)
            drift[rid][field] = 'changed'
            with self.assertRaises(ExportRejected):
                verify_reynard_revisions(old, localized, stock, drift, prior)
        old[first]['script'] += ' changed'
        with self.assertRaises(ExportRejected):
            verify_reynard_revisions(old, localized, stock, current, prior)

    @unittest.skipUnless(
        all(os.environ.get(name) for name in REPLAY_INPUTS),
        '需要本地 RC9 基底、盘点与原版 rules.csv',
    )
    def test_isolated_replay_in_temp(self) -> None:
        base, inventory, stock = (Path(os.environ[name]) for name in REPLAY_INPUTS)
        with TemporaryDirectory(prefix='reynard-test-') as tmp:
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
                    ['csv', RULES, guards.NEW_NO_MORE_OPT_KEY_STR, 'verified_write'],
                    [
                        'csv',
                        RULES,
                        guards.NEW_NO_MORE_DEV_OPT_KEY_STR,
                        'verified_write',
                    ],
                ],
            )
            # Confirm known_closures stays compatible with live inventory.
            closures = known_closures()
            self.assertNotIn(guards.OLD_NO_OPT_KEY, closures)
            self.assertNotIn(guards.OLD_DEV_OPT_KEY, closures)


if __name__ == '__main__':
    unittest.main()

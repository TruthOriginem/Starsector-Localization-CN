"""Unit tests for the RC9 Elek comms/intro audit, guards, replay, and export."""

from __future__ import annotations

import csv
import json
import os
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)

from . import guards
from .replay import replay

REPLAY_INPUTS = (
    'RC9_ELEK_COMMS_BASE',
    'RC9_ELEK_COMMS_INVENTORY',
    'RC9_ELEK_COMMS_STOCK',
)


def _blank_row(rid: str, **overrides: str) -> dict[str, str]:
    base = {
        'id': rid,
        'trigger': 'DialogOptionSelected',
        'conditions': '',
        'script': '',
        'text': '',
        'options': '',
        'notes': '',
    }
    return base | overrides


def _rc8_rows(*, translated: bool) -> dict[str, dict[str, str]]:
    return {
        'gaDHOvisitElekIntroz': _blank_row(
            'gaDHOvisitElekIntroz',
            conditions=(
                '$option == gaDHO_visitElekIntro\n$gaDHO_stage == ARRAY_THEN_ELEK'
            ),
            script='$gaDHO_arrayThenElekThenAbyss = true\n$gaDHO_askedForPay = false',
            options=(
                guards.RC8_OLD_INTROZ_ZH if translated else guards.RC8_OLD_INTROZ_EN
            ),
        ),
        guards.RC8_CUT_COMMS_SOURCE_RULE: _blank_row(
            guards.RC8_CUT_COMMS_SOURCE_RULE,
            options=(
                'paPZ_arroyoKeliseCredits:"来点星币"\ncutCommLink:切断通讯'
                if translated
                else 'paPZ_arroyoKeliseCredits:"Credits"\ncutCommLink:Cut the comms'
            ),
        ),
    }


def _rc9_rows(*, translated_array_first: bool) -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    for rid, values in guards.STOCK_RULES.items():
        rows[rid] = dict(values)
    for rid, values in guards.WITNESS_CONTROLS.items():
        rows[rid] = _blank_row(rid) | values
    rows['gaDHOvisitElekIntroArrayFirst']['options'] = (
        guards.RC8_OLD_INTROZ_ZH if translated_array_first else guards.RC8_OLD_INTROZ_EN
    )
    for rid in guards.OFFICE_ALT_CHAIN_IDS:
        rows.setdefault(rid, _blank_row(rid))
    return rows


def _prior_terms() -> list[dict[str, object]]:
    return [
        {
            'key': 'rules.csv#gaDHOvisitElekIntroz$options',
            'original': guards.RC8_OLD_INTROZ_EN,
            'translation': guards.RC8_OLD_INTROZ_ZH,
            'stage': 1,
        }
    ]


class ElekCommsUnitTest(unittest.TestCase):
    def test_legacy_sources_and_unreachability_guards(self) -> None:
        rc8_en = _rc8_rows(translated=False)
        rc8_zh = _rc8_rows(translated=True)
        stock = _rc9_rows(translated_array_first=False)

        guards.verify_legacy_sources(rc8_en, rc8_zh, stock)

        # Target rule must not appear in RC8.
        bad_rc8 = _rc8_rows(translated=False)
        bad_rc8['gaDHOelekGreeting'] = dict(guards.STOCK_RULES['gaDHOelekGreeting'])
        with self.assertRaisesRegex(ReviewRequired, '不应存在 RC9 新增规则'):
            guards.verify_legacy_sources(bad_rc8, rc8_zh, stock)

        # Extra writer to $gaDHO_arrayThenElekThenAbyss rejected.
        bad_writer = _rc9_rows(translated_array_first=False)
        bad_writer['fakeExtraWriter'] = _blank_row(
            'fakeExtraWriter', script='$gaDHO_arrayThenElekThenAbyss = true'
        )
        with self.assertRaisesRegex(ReviewRequired, '写入点异常'):
            guards.verify_legacy_sources(rc8_en, rc8_zh, bad_writer)

        # Intermediate PopulateOptions or cutCommLink inside office chain rejected.
        bad_chain = _rc9_rows(translated_array_first=False)
        bad_chain['gaDHOvisitElekAltIntro4'] = _blank_row(
            'gaDHOvisitElekAltIntro4', options='cutCommLink:Cut the comms'
        )
        with self.assertRaisesRegex(ReviewRequired, '中途退出选项'):
            guards.verify_legacy_sources(rc8_en, rc8_zh, bad_chain)

    def test_overlay_guard_freezes_all_8_rules_and_rejects_writes_or_receipts(
        self,
    ) -> None:
        stock = _rc9_rows(translated_array_first=False)
        overlay = _rc9_rows(translated_array_first=True)
        array_first_key: guards.Key = (
            'csv',
            RULES,
            'rules.csv#gaDHOvisitElekIntroArrayFirst$options',
        )
        receipts = {array_first_key}
        inventory: dict[guards.Key, Candidate] = {}

        guards.verify_overlay(inventory, stock, overlay, receipts)

        translated = _rc9_rows(translated_array_first=True)
        translated['convDefault']['script'] = (
            'AddText "正在建立连接..." buttonText\nFireBest PickGreeting'
        )
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inventory, stock, translated, receipts)
        later = receipts | {('csv', RULES, 'rules.csv#convDefault$script')}
        guards.verify_overlay(inventory, stock, translated, later)
        translated['convDefault']['script'] += 'Extra'
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inventory, stock, translated, later)

        # Writing cutCommLink:切断通讯 onto unreachable CommsStart2 / 2B rejected.
        for dead_rid in ('gaDHOvisitElekCommsStart2', 'gaDHOvisitElekCommsStart2B'):
            with self.subTest(dead_rid=dead_rid):
                bad_overlay = _rc9_rows(translated_array_first=True)
                bad_overlay[dead_rid]['options'] = 'cutCommLink:切断通讯'
                with self.assertRaisesRegex(ReviewRequired, 'RC9 原版见证不符'):
                    guards.verify_overlay(inventory, stock, bad_overlay, receipts)

        # Writing any receipt on any of the 8 target rules rejected.
        for rid in guards.TARGET_RULE_IDS:
            with self.subTest(receipt_rid=rid):
                bad_receipts = receipts | {('csv', RULES, f'rules.csv#{rid}$options')}
                with self.assertRaisesRegex(ReviewRequired, '不得写入回执'):
                    guards.verify_overlay(inventory, stock, overlay, bad_receipts)

        # Target rule key leaking into RC8 inventory rejected.
        bad_inv = {
            ('csv', RULES, 'rules.csv#gaDHOelekGreeting$text'): Candidate(
                'csv',
                RULES,
                'rules.csv#gaDHOelekGreeting$text',
                'unchanged',
                'a',
                'b',
                None,
            )
        }
        with self.assertRaisesRegex(ReviewRequired, '不得出现在 RC8 盘点中'):
            guards.verify_overlay(bad_inv, stock, overlay, receipts)

    def test_export_spec_returns_exact_3_reachable_fields_and_roundtrips_csv(
        self,
    ) -> None:
        rc8_en = _rc8_rows(translated=False)
        rc8_zh = _rc8_rows(translated=True)
        stock = _rc9_rows(translated_array_first=False)
        current = _rc9_rows(translated_array_first=True)
        prior = _prior_terms()

        keys = guards.verify_elek_comms_new_terms(rc8_en, rc8_zh, stock, current, prior)
        self.assertEqual(
            keys,
            {
                'rules.csv#gaDHOvisitElekIntroRejected$options',
                'rules.csv#gaDHOelekGreeting$text',
                'rules.csv#gaDHOelekGreetingAgain$text',
            },
        )
        for rid in guards.UNREACHABLE_RULE_IDS:
            for field in ('script', 'text', 'options'):
                self.assertNotIn(f'rules.csv#{rid}${field}', keys)

        # Premature translation in current overlay rejected.
        drifted = _rc9_rows(translated_array_first=True)
        drifted['gaDHOelekGreetingAgain']['text'] = '已提前翻译'
        with self.assertRaisesRegex(
            ReviewRequired, '与 RC9 原版见证不符|现行隔离层已偏离'
        ):
            guards.verify_elek_comms_new_terms(rc8_en, rc8_zh, stock, drifted, prior)

        # Existing export key or unreachable key in previous export rejected.
        for bad_key in (
            'rules.csv#gaDHOelekGreeting$text',
            'rules.csv#gaDHOvisitElekCommsStart2$text',
        ):
            with self.subTest(bad_key=bad_key):
                with self.assertRaises(ReviewRequired):
                    guards.verify_elek_comms_new_terms(
                        rc8_en,
                        rc8_zh,
                        stock,
                        current,
                        [*prior, {'key': bad_key, 'original': 'x', 'translation': ''}],
                    )

        # RC8 same-source text sneaking into an exported field rejected.
        cloned_stock = _rc9_rows(translated_array_first=False)
        cloned_current = _rc9_rows(translated_array_first=True)
        rc8_dup = _rc8_rows(translated=False)
        rc8_dup['someOldRule'] = _blank_row(
            'someOldRule', text=cloned_stock['gaDHOelekGreetingAgain']['text']
        )
        with self.assertRaisesRegex(ReviewRequired, '存在 RC8 同源项'):
            guards.verify_elek_comms_new_terms(
                rc8_dup, rc8_zh, cloned_stock, cloned_current, prior
            )

        # Verify CsvFile exports these exact 3 keys cleanly as stage:0 entries.
        with TemporaryDirectory(prefix='elek-csv-export-') as tmp:
            tmp_dir = Path(tmp)
            stock_csv = tmp_dir / 'rules.csv'
            fieldnames = [
                'id',
                'trigger',
                'conditions',
                'script',
                'text',
                'options',
                'notes',
            ]
            with stock_csv.open('w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for rid in guards.TARGET_RULE_IDS:
                    writer.writerow(stock[rid])
            loader = CsvFile(
                Path(RULES),
                'id',
                {'text', 'script', 'options'},
                original_path=stock_csv,
                translation_path=tmp_dir / 'no-trans.csv',
            )
            entries = [e for e in loader.get_strings() if e.key in keys]
            self.assertEqual({e.key for e in entries}, keys)
            for entry in entries:
                self.assertTrue(entry.original)
                self.assertEqual(entry.translation, '')
                self.assertEqual(entry.stage, 0)
                ctx, subs = re.subn(
                    r'^版本：\S+', '版本：0.98.5a-RC9', entry.context, count=1
                )
                self.assertEqual(subs, 1)
                entry.context = ctx
            draft = tmp_dir / 'rules.json'
            loader.write_json_strings(draft, entries)
            self.assertEqual(
                loader.read_json_strings(draft), sorted(entries, key=lambda e: e.key)
            )

    @unittest.skipUnless(
        all(os.environ.get(name) for name in REPLAY_INPUTS),
        '需要本地 RC9 基底、盘点与原版 rules.csv',
    )
    def test_isolated_replay_in_temp(self) -> None:
        base, inventory, stock = (Path(os.environ[name]) for name in REPLAY_INPUTS)
        with TemporaryDirectory(prefix='elek-comms-test-') as tmp:
            out = Path(tmp) / 'run'
            cand = replay(
                base,
                stock,
                out,
                inventory_path=inventory,
            )
            result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(result, [])
            summary = json.loads(
                (cand / 'elek-comms-summary.json').read_text(encoding='utf-8')
            )
            self.assertEqual(summary['safe_verbatim_writes'], 0)
            self.assertEqual(
                summary['export_keys'],
                sorted(guards.EXPORT_KEYS),
            )
            self.assertEqual(
                (cand / 'overlay' / RULES).read_bytes(),
                (base / 'overlay' / RULES).read_bytes(),
            )


if __name__ == '__main__':
    unittest.main()

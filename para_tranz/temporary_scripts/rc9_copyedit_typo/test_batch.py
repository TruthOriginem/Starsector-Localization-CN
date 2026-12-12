"""Isolated unit, successor-base, and negative-control tests for rc9_copyedit_typo."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from . import elek, guards
from .replay import replay

REPO = Path(__file__).resolve().parents[3]

ENV_KEYS = (
    'RC9_COPYEDIT_BASE',
    'RC9_COPYEDIT_STOCK',
    'RC9_COPYEDIT_INVENTORY',
)

SYNTH_VARS: dict[str, tuple[str, ...]] = {
    'abyssalLight_maxSensorsSel': ('$playerSirOrMadam', '$shipOrFleet'),
    'abyssalPlanetoidMiningOp2': ('$playerSirOrMadam',),
    'gh_activateSel': ('$shipOrFleet',),
    'gateHaulerStart4': ('$shipOrFleet', '$entityName', '$shipOrFleet'),
    'mercs_checkLeavingInDebt': ('$HeOrShe',),
    'gaMeetHegLieutenantOnCoatlSel': ('$playerName',),
    'goToGA_barEvent1a': (),
    'goToGA_barEvent1b': (),
    'GAFCSiyavongFikenhildLongEnough': (),
    'GAFCSiyavongFikenhildLongEnoPL': (),
    'pwiOpenComm': ('$HeOrShe', '$shipOrFleet'),
    'ttwiOpenComm': ('$HeOrShe', '$HeOrShe', '$entity.ttwi_credits'),
    'CBPather1Aristo': (
        '$heOrShe',
        '$bcb_systemName',
        '$bcb_dist',
        '$bcb_reward',
        '$bcb_days',
    ),
    'LOCRPimprisonPiratesAristo': ('$Post', '$personLastName', '$HeOrShe'),
    'dhiOfferTextBar': (
        '$Rank',
        '$personName',
        '$HeOrShe',
        '$HeOrShe',
        '$dhi_industry',
        '$dhi_marketOnOrAt',
        '$dhi_marketName',
        '$dhi_disruptDays',
        '$dhi_dist',
        '$dhi_reward',
        '$dhi_marines',
        '$faction',
        '$rank',
    ),
    'dhiOfferTextBarPirate': (
        '$personName',
        '$HeOrShe',
        '$dhi_industry',
        '$dhi_marketOnOrAt',
        '$dhi_marketName',
        '$dhi_disruptDays',
        '$dhi_dist',
        '$dhi_reward',
        '$dhi_marines',
        '$faction',
        '$rank',
    ),
    'hijackOperation3Bar': ('$personName', '$heOrShe'),
    'sdtuPatrolAgainDidWarrantOpen': ('$heOrShe', '$HeOrShe', '$hisOrHer'),
    'plReynardHannanJoinSelYesDev': ('$playerName',),
    'PKGiveToDiktat3': ('$hisOrHer', '$heOrShe', '$heOrShe', '$heOrShe'),
}


def _csv_text(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            'id',
            'trigger',
            'conditions',
            'script',
            'text',
            'options',
            'notes',
        ],
        lineterminator='\n',
    )
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _synth_texts(spec: guards.TypoSpec) -> tuple[str, str, str]:
    rid = spec.rule_id
    tokens = ' '.join(SYNTH_VARS.get(rid, ()))
    orig_txt = f'RC8 source for {rid} {tokens}'.strip()
    stock_txt = f'RC9 source for {rid} {tokens}'.strip()
    loc_txt = f'RC8 译文 {rid} {tokens}'.strip()

    if spec.category == 'dirty_brace_and_highlight':
        loc_txt = f'RC8 译文 {rid}}} {tokens}'.strip()
    elif spec.category == 'amount_changed_and_dirty_brace':
        loc_txt = f'RC8 译文 {rid} {{10,000 {tokens}'.strip()
    elif spec.category == 'extra_person_variable':
        loc_txt = f'RC8 译文 {rid} $heOrShe $HeOrShe'.strip()
    elif spec.category == 'extra_variable_and_wording':
        loc_txt = f'RC8 译文 {rid} $playerName'.strip()
    elif spec.category == 'missing_variable':
        loc_txt = f'RC8 译文 {rid}'.strip()
    elif spec.category == 'punctuation_stray_quote':
        orig_txt = "('Sub-Kay brand, blue-bar special)"
        stock_txt = '(Sub-Kay brand, blue-bar special)'
        loc_txt = "('Sub-Kay 牌，蓝调酒吧特供)"
    return orig_txt, stock_txt, loc_txt


def _build_fixture(root: Path, *, extra_overlay_files: int = 0) -> dict[str, Path]:
    orig_rows: list[dict[str, str]] = []
    stock_rows: list[dict[str, str]] = []
    loc_rows: list[dict[str, str]] = []
    base_rows: list[dict[str, str]] = []
    inventory: list[list[str]] = []

    max_index = max(s.index for s in guards.SPECS)
    by_index = {s.index: s for s in guards.SPECS}

    for idx in range(max_index + 1):
        spec = by_index.get(idx)
        if spec is None:
            rid = f'dummy_rule_{idx}'
            row = {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': f'$option == {rid}',
                'script': '',
                'text': f'Dummy {idx}',
                'options': '',
                'notes': '',
            }
            orig_rows.append(dict(row))
            stock_rows.append(dict(row))
            loc_rows.append(dict(row))
            base_rows.append(dict(row))
            inventory.append(
                [
                    'csv',
                    RULES,
                    f'rules.csv#{rid}$text',
                    'same_key_same_source_candidate',
                    f'Dummy {idx}',
                    f'占位 {idx}',
                    f'Dummy {idx}',
                ]
            )
            continue

        rid = spec.rule_id
        orig_txt, stock_txt, loc_txt = _synth_texts(spec)
        migrations = guards.RC9_CONTROL_MIGRATIONS.get(rid, {})
        orig_cond = migrations.get('conditions', ('', ''))[0]
        stock_cond = migrations.get('conditions', ('', ''))[1]
        orig_script = migrations.get(
            'script',
            ('SetTextHighlights Gargoyle' if rid == 'gaKAArroyoVisit4' else '', ''),
        )[0]
        stock_script = migrations.get(
            'script',
            ('', 'SetTextHighlights Gargoyle' if rid == 'gaKAArroyoVisit4' else ''),
        )[1]

        orig_rows.append(
            {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': orig_cond,
                'script': orig_script,
                'text': orig_txt,
                'options': 'opt:Opt',
                'notes': '',
            }
        )
        stock_rows.append(
            {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': stock_cond,
                'script': stock_script,
                'text': stock_txt,
                'options': 'opt:Opt',
                'notes': '',
            }
        )
        loc_rows.append(
            {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': orig_cond,
                'script': orig_script,
                'text': loc_txt,
                'options': 'opt:选项',
                'notes': '',
            }
        )
        # Simulate successor base with already-localized sibling columns.
        sibling_script = (
            f'{stock_script}#sibling' if rid == 'gaKAArroyoVisit4' else stock_script
        )
        base_rows.append(
            {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': stock_cond,
                'script': sibling_script,
                'text': stock_txt,
                'options': 'opt:已译旁列选项',
                'notes': '',
            }
        )
        inventory.append(
            [
                'csv',
                RULES,
                spec.key_str,
                'changed_source',
                orig_txt,
                loc_txt,
                stock_txt,
            ]
        )

    stock_csv = root / 'stock' / RULES
    orig_csv = root / 'original' / RULES
    loc_csv = root / 'localization' / RULES
    base_dir = root / 'base'
    inv_path = root / 'data-audit.json'

    for path, rows in (
        (stock_csv, stock_rows),
        (orig_csv, orig_rows),
        (loc_csv, loc_rows),
        (base_dir / 'overlay' / RULES, base_rows),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_csv_text(rows).encode('utf-8'))

    for i in range(extra_overlay_files):
        extra = base_dir / 'overlay/data/variants' / f'extra_{i}.variant'
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text(f'{{"id": "extra_{i}"}}\n', encoding='utf-8')

    (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
    sibling_receipts = [
        ['csv', RULES, f'rules.csv#{s.rule_id}$options', 'verified_write']
        for s in guards.SPECS
    ] + [['csv', RULES, 'rules.csv#gaKAArroyoVisit4$script', 'verified_write']]
    for s in guards.SPECS:
        inventory.append(
            [
                'csv',
                RULES,
                f'rules.csv#{s.rule_id}$options',
                'same_key_same_source_candidate',
                'opt:Opt',
                'opt:已译旁列选项',
                'opt:Opt',
            ]
        )
    inventory.append(
        [
            'csv',
            RULES,
            'rules.csv#gaKAArroyoVisit4$script',
            'review_rule_action_or_markup',
            'SetTextHighlights Gargoyle',
            'SetTextHighlights Gargoyle#sibling',
            'SetTextHighlights Gargoyle',
        ]
    )
    (base_dir / 'verified-mapped.json').write_text(
        json.dumps(sibling_receipts, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    inv_path.write_text(json.dumps(inventory, ensure_ascii=False), encoding='utf-8')
    return {
        'stock': stock_csv,
        'original': orig_csv,
        'localization': loc_csv,
        'base': base_dir,
        'inventory': inv_path,
    }


class TestElekSpelling(unittest.TestCase):
    def test_only_spelling_changes(self) -> None:
        old = rule_rows(guards.read_rules_file(REPO / 'original' / RULES))
        stock = {
            rid: {**old[rid], 'text': old[rid]['text'].replace(before, after)}
            for rid, before, after in elek.SPECS.values()
        }
        batch = elek.approvals(stock)
        self.assertEqual([item.key for item in batch], [k[2] for k in elek.KEYS])
        for field in ('conditions', 'text', 'script', 'options'):
            with self.subTest(field=field), self.assertRaises(ReviewRequired):
                row = stock[elek.PAYMENT]
                elek.approvals(
                    {**stock, elek.PAYMENT: {**row, field: row[field] + '!'}}
                )

    def test_array_exit_requires_exact_translation_and_leave_receipt(self) -> None:
        if not all(k in os.environ for k in ('RC9_INVENTORY', 'RC9_STOCK_RULES')):
            self.skipTest('需要 RC9 盘点和主表')
        inventory = elek.read_inventory(Path(os.environ['RC9_INVENTORY']))
        stock = rule_rows(guards.read_rules_file(Path(os.environ['RC9_STOCK_RULES'])))
        item = elek.array_approval(stock)
        rid = item.rule_id
        option = {elek.ARRAY_OPTION}
        both = option | {elek.ARRAY_TEXT}
        base = {**stock[rid], 'options': 'defaultLeave:离开'}
        applied = {**base, 'text': item.translation}

        def verify(row: dict[str, str], keys: set[guards.Key]) -> bool:
            return elek.verify_array_end(inventory, stock, {rid: row}, keys)

        self.assertFalse(verify(stock[rid], set()))
        self.assertFalse(verify(base, option))
        self.assertTrue(verify(applied, both))
        for row, receipts in [
            (applied, option),
            (base, both),
            (applied, {elek.ARRAY_TEXT}),
        ]:
            with self.assertRaises(ReviewRequired):
                verify(row, receipts)
        for field in ('script', 'options', 'text', 'conditions'):
            with self.subTest(field=field), self.assertRaises(ReviewRequired):
                verify({**applied, field: applied[field] + '!'}, both)
        with self.assertRaises(ReviewRequired):
            elek.array_approval(
                {rid: {**stock[rid], 'text': item.source.replace('may', 'can')}}
            )

    def test_complete_receipts_and_controls(self) -> None:
        if not all(k in os.environ for k in ('RC9_INVENTORY', 'RC9_STOCK_RULES')):
            self.skipTest('需要 RC9 盘点和主表')
        inventory = elek.read_inventory(Path(os.environ['RC9_INVENTORY']))
        stock = rule_rows(guards.read_rules_file(Path(os.environ['RC9_STOCK_RULES'])))
        batch = elek.approvals(stock)
        translated = {
            i.rule_id: {**stock[i.rule_id], 'text': i.translation} for i in batch
        }
        keys = set(elek.KEYS)
        self.assertFalse(elek.verify_overlay(inventory, stock, stock, set()))
        self.assertTrue(elek.verify_overlay(inventory, stock, translated, keys))
        for item, key in zip(batch, elek.KEYS, strict=True):
            partial = {**translated, item.rule_id: stock[item.rule_id]}
            for receipts in (keys, keys - {key}):
                with (
                    self.subTest(key=key, count=len(receipts)),
                    self.assertRaises(ReviewRequired),
                ):
                    elek.verify_overlay(inventory, stock, partial, receipts)
        translated[elek.PAYMENT]['script'] = stock[elek.PAYMENT + 'Lie']['script']
        with self.assertRaises(ReviewRequired):
            elek.verify_overlay(inventory, stock, translated, keys)


class TestCopyeditTypoBatch(unittest.TestCase):
    def test_manifest_invariants(self) -> None:
        self.assertEqual(len(guards.SPECS), 52)
        self.assertEqual(len(guards.APPROVED_SPECS), 37)
        self.assertEqual(len(guards.HELD_SPECS), 15)
        self.assertTrue(set(guards.TARGET_KEYS).isdisjoint(set(guards.HELD_KEYS)))
        self.assertEqual(
            set(guards.TARGET_KEYS) | set(guards.HELD_KEYS), set(guards.ALL_KEYS)
        )

    def test_repo_legacy_sources_against_rc9_if_available(self) -> None:
        orig_path = REPO / 'original' / RULES
        loc_path = REPO / 'localization' / RULES
        stock_path = Path(
            'F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv'
        )
        if not (orig_path.is_file() and loc_path.is_file() and stock_path.is_file()):
            self.skipTest('需要本地原版 rules.csv 与仓库 original/localization')
        orig_tbl = rule_rows(guards.read_rules_file(orig_path))
        loc_tbl = rule_rows(guards.read_rules_file(loc_path))
        stock_tbl = rule_rows(guards.read_rules_file(stock_path))
        batch = guards.approvals(orig_tbl, loc_tbl, stock_tbl)
        self.assertEqual(len(batch), 37)

    def test_successor_base_replay_and_sibling_freedom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root, extra_overlay_files=4)
            out_dir = root / 'out'
            with (
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_typo.replay.RELOCATED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_typo.replay.EXTENDED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_typo.replay.known_closures',
                    return_value={},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_typo.guards.known_closures',
                    return_value={},
                ),
            ):
                candidate = replay(
                    paths['base'],
                    paths['stock'],
                    out_dir,
                    inventory_path=paths['inventory'],
                    original_path=paths['original'],
                    localization_path=paths['localization'],
                )
            self.assertTrue((candidate / 'overlay' / RULES).is_file())
            self.assertEqual(
                len(
                    json.loads((candidate / 'result.json').read_text(encoding='utf-8'))
                ),
                37,
            )
            self.assertEqual(
                len(
                    json.loads(
                        (candidate / 'verified-mapped.json').read_text(encoding='utf-8')
                    )
                ),
                len(guards.SPECS) + 1 + 37,
            )
            for i in range(4):
                self.assertTrue(
                    (
                        candidate / 'overlay/data/variants' / f'extra_{i}.variant'
                    ).is_file()
                )

    def test_verify_overlay_negative_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root)
            stock_tbl = rule_rows(guards.read_rules_file(paths['stock']))
            base_tbl = rule_rows(
                guards.read_rules_file(paths['base'] / 'overlay' / RULES)
            )
            inv_rows = json.loads(paths['inventory'].read_text(encoding='utf-8'))
            inventory = {('csv', RULES, r[2]): Candidate(*r) for r in inv_rows}

            # 1. Pre-batch inactive overlay passes and returns False.
            self.assertFalse(
                guards.verify_overlay(inventory, stock_tbl, base_tbl, set())
            )

            # 2. Partial receipts must fail.
            partial_receipts = set(guards.TARGET_KEYS[:-1])
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, base_tbl, partial_receipts)

            # 3. Held key receipted must fail.
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inventory, stock_tbl, base_tbl, {guards.HELD_KEYS[0]}
                )

            # 4. Held cell modified must fail.
            mutated = {k: dict(v) for k, v in base_tbl.items()}
            mutated[guards.HELD_SPECS[0].rule_id]['text'] = '护盾泡'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, mutated, set())

            # 5. Approved cell deviating from canonical translation must fail.
            active_tbl = {k: dict(v) for k, v in base_tbl.items()}
            for spec in guards.APPROVED_SPECS:
                active_tbl[spec.rule_id]['text'] = guards.normalize(
                    inventory[spec.canonical_key].translation
                )
            self.assertTrue(
                guards.verify_overlay(
                    inventory, stock_tbl, active_tbl, set(guards.TARGET_KEYS)
                )
            )
            active_tbl[guards.APPROVED_SPECS[0].rule_id]['text'] = '擅自改写的新译'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inventory, stock_tbl, active_tbl, set(guards.TARGET_KEYS)
                )

            # 6. Control column drift must fail.
            ctrl_tbl = {k: dict(v) for k, v in base_tbl.items()}
            ctrl_tbl[guards.APPROVED_SPECS[0].rule_id]['conditions'] = '$tampered'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, ctrl_tbl, set())

    def test_verify_legacy_sources_rejects_extra_var(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root)
            orig_tbl = rule_rows(guards.read_rules_file(paths['original']))
            loc_tbl = rule_rows(guards.read_rules_file(paths['localization']))
            stock_tbl = rule_rows(guards.read_rules_file(paths['stock']))
            guards.verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl)

            loc_tbl[guards.APPROVED_SPECS[0].rule_id]['text'] += ' $extraVar'
            with self.assertRaises(ReviewRequired):
                guards.verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl)

    def test_env_real_replay_when_configured(self) -> None:
        if not all(k in os.environ for k in ENV_KEYS):
            self.skipTest('未设置 RC9_COPYEDIT_* 环境变量，跳过实库集成测试')
        base = Path(os.environ['RC9_COPYEDIT_BASE'])
        stock = Path(os.environ['RC9_COPYEDIT_STOCK'])
        inventory = Path(os.environ['RC9_COPYEDIT_INVENTORY'])
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / 'out'
            cand = replay(base, stock, out_dir, inventory_path=inventory)
            self.assertTrue((cand / 'verified-mapped.json').is_file())


if __name__ == '__main__':
    unittest.main()

"""Isolated unit, successor-base, lock-handoff, and negative-control tests."""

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
from para_tranz.temporary_scripts.rc9_mk1_interrupt import guards as mk1_guards
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from . import guards
from .replay import replay

REPO = Path(__file__).resolve().parents[3]

ENV_KEYS = (
    'RC9_REVISED_REUSE_BASE',
    'RC9_REVISED_REUSE_STOCK',
    'RC9_REVISED_REUSE_INVENTORY',
)

SYNTH_VARS: dict[str, tuple[str, ...]] = {
    'gaATGdaudMeeting3c': ('$playerName',),
    'sdtuUmbraAskAgentSD': ('$HeOrShe', '$HeOrShe', '$heOrShe', '$heOrShe'),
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


def _synth_texts(spec: guards.ReuseSpec) -> tuple[str, str, str]:
    rid = spec.rule_id
    tokens = ' '.join(SYNTH_VARS.get(rid, ()))
    if spec.disposition == guards.HELD_MARKUP:
        orig_txt = 'Persean commission text with veto.'
        stock_txt = '"Persean commission text with a veto."'
        loc_txt = '"英仙座 [联盟宪章] 旧译。"'
        return orig_txt, stock_txt, loc_txt
    if spec.disposition == guards.HELD_EXISTING_LOCK:
        return (
            mk1_guards.INTERRUPT_RC8_TEXT_EN,
            mk1_guards.INTERRUPT_RC9_TEXT_EN,
            mk1_guards.INTERRUPT_RC8_TEXT_ZH,
        )
    orig_txt = f'RC8 source for {rid} {tokens}'.strip()
    stock_txt = f'RC9 source for {rid} {tokens}'.strip()
    loc_txt = f'RC8 译文 {rid} {tokens}'.strip()
    return orig_txt, stock_txt, loc_txt


def _build_fixture(root: Path, *, extra_overlay_files: int = 0) -> dict[str, Path]:
    orig_rows: list[dict[str, str]] = []
    stock_rows: list[dict[str, str]] = []
    loc_rows: list[dict[str, str]] = []
    base_rows: list[dict[str, str]] = []
    inventory: list[list[str]] = []

    by_index = {s.index: s for s in guards.SPECS}
    max_index = max(by_index)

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
        witness_ctrl = guards.ADJACENT_WITNESS_CONTROLS.get(rid, {})

        orig_trig = witness_ctrl.get('trigger', 'DialogOptionSelected')
        stock_trig = orig_trig
        orig_cond = migrations.get(
            'conditions', (witness_ctrl.get('conditions', ''), '')
        )[0]
        stock_cond = migrations.get(
            'conditions', ('', witness_ctrl.get('conditions', ''))
        )[1]
        if not migrations and 'conditions' in witness_ctrl:
            orig_cond = stock_cond = witness_ctrl['conditions']
        orig_script = migrations.get('script', (witness_ctrl.get('script', ''), ''))[0]
        stock_script = migrations.get('script', ('', witness_ctrl.get('script', '')))[1]
        if not migrations and 'script' in witness_ctrl:
            orig_script = stock_script = witness_ctrl['script']
        notes_val = witness_ctrl.get('notes', '')

        orig_rows.append(
            {
                'id': rid,
                'trigger': orig_trig,
                'conditions': orig_cond,
                'script': orig_script,
                'text': orig_txt,
                'options': 'opt:Opt',
                'notes': notes_val,
            }
        )
        stock_rows.append(
            {
                'id': rid,
                'trigger': stock_trig,
                'conditions': stock_cond,
                'script': stock_script,
                'text': stock_txt,
                'options': 'opt:Opt',
                'notes': notes_val,
            }
        )
        loc_rows.append(
            {
                'id': rid,
                'trigger': orig_trig,
                'conditions': orig_cond,
                'script': orig_script,
                'text': loc_txt,
                'options': 'opt:选项',
                'notes': notes_val,
            }
        )
        # Simulate successor base with already-localized sibling columns.
        base_rows.append(
            {
                'id': rid,
                'trigger': stock_trig,
                'conditions': stock_cond,
                'script': stock_script,
                'text': stock_txt,
                'options': 'opt:已译旁列选项',
                'notes': notes_val,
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

    # Append adjacent RC9-new and control witness rules.
    c_stock_txt = stock_rows[12920]['text']
    for rid, expected in guards.ADJACENT_WITNESS_CONTROLS.items():
        if rid == mk1_guards.INTERRUPT_C_RULE:
            continue
        row = {
            'id': rid,
            'trigger': expected.get('trigger', ''),
            'conditions': expected.get('conditions', ''),
            'script': expected.get('script', ''),
            'text': (
                c_stock_txt
                if rid in (mk1_guards.INTERRUPT_D_RULE, mk1_guards.INTERRUPT_CALT_RULE)
                else expected.get('text', f'Witness {rid}')
            ),
            'options': (
                mk1_guards.INTERRUPT_STOCK_OPT
                if rid in (mk1_guards.INTERRUPT_D_RULE, mk1_guards.INTERRUPT_CALT_RULE)
                else expected.get('options', '')
            ),
            'notes': expected.get('notes', ''),
        }
        stock_rows.append(dict(row))
        base_row = dict(row)
        base_rows.append(base_row)
        if rid not in (mk1_guards.INTERRUPT_D_RULE, mk1_guards.INTERRUPT_CALT_RULE):
            orig_rows.append(dict(row))
            loc_rows.append(dict(row))

    stock_csv = root / 'stock' / RULES
    orig_csv = root / 'original' / RULES
    loc_csv = root / 'localization' / RULES
    base_dir = root / 'base'
    inv_path = root / 'data-audit.json'
    terms_dir = root / 'terms'

    for path, rows in (
        (stock_csv, stock_rows),
        (orig_csv, orig_rows),
        (loc_csv, loc_rows),
        (base_dir / 'overlay' / RULES, base_rows),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_csv_text(rows).encode('utf-8'))

    for sub in ('draft', 'recheck'):
        p = terms_dir / sub / 'data/campaign/rules.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('[{"key": "rules.csv#unrelated$text"}]\n', encoding='utf-8')

    for i in range(extra_overlay_files):
        extra = base_dir / 'overlay/data/variants' / f'extra_{i}.variant'
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text(f'{{"id": "extra_{i}"}}\n', encoding='utf-8')

    (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
    sibling_receipts = [
        ['csv', RULES, f'rules.csv#{s.rule_id}$options', 'verified_write']
        for s in guards.SPECS
    ]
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
        'terms': terms_dir,
    }


class TestRevisedReuseBatch(unittest.TestCase):
    def test_manifest_invariants(self) -> None:
        self.assertEqual(len(guards.SPECS), 9)
        self.assertEqual(len(guards.APPROVED_SPECS), 7)
        self.assertEqual(len(guards.HELD_SPECS), 2)
        self.assertTrue(set(guards.TARGET_KEYS).isdisjoint(set(guards.HELD_KEYS)))
        self.assertEqual(
            set(guards.TARGET_KEYS) | set(guards.HELD_KEYS), set(guards.ALL_KEYS)
        )
        self.assertEqual(len(guards.ADJACENT_MK1_NEW_HELD), 3)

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
        batch = guards.approvals(
            orig_tbl, loc_tbl, stock_tbl, core_dir=stock_path.parents[2]
        )
        self.assertEqual(len(batch), 7)

    def test_successor_base_replay_and_sibling_freedom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root, extra_overlay_files=3)
            out_dir = root / 'out'
            with (
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_revised_reuse.replay.RELOCATED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_revised_reuse.replay.EXTENDED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_revised_reuse.replay.known_closures',
                    return_value={},
                ),
            ):
                candidate = replay(
                    paths['base'],
                    paths['stock'],
                    out_dir,
                    inventory_path=paths['inventory'],
                    terms_dir=paths['terms'],
                    original_path=paths['original'],
                    localization_path=paths['localization'],
                )
            self.assertTrue((candidate / 'overlay' / RULES).is_file())
            self.assertEqual(
                len(
                    json.loads((candidate / 'result.json').read_text(encoding='utf-8'))
                ),
                7,
            )
            self.assertEqual(
                len(
                    json.loads(
                        (candidate / 'verified-mapped.json').read_text(encoding='utf-8')
                    )
                ),
                len(guards.SPECS) + 7,
            )
            for i in range(3):
                self.assertTrue(
                    (
                        candidate / 'overlay/data/variants' / f'extra_{i}.variant'
                    ).is_file()
                )

    def test_verify_overlay_and_lock_handoff_negative_controls(self) -> None:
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
                guards.verify_audit_overlay(inventory, stock_tbl, base_tbl, set())
            )

            # 2. Partial receipts must fail.
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inventory, stock_tbl, base_tbl, set(guards.TARGET_KEYS[:-1])
                )

            # 3. #4551 or a lone #12920 receipt must fail.
            for held_key in guards.HELD_KEYS:
                with self.assertRaises(ReviewRequired):
                    guards.verify_overlay(inventory, stock_tbl, base_tbl, {held_key})

            # 4. Held #4551 modified (attempting to bypass markup guard) must fail.
            mutated = {k: dict(v) for k, v in base_tbl.items()}
            mutated['CMSNTextSuitedPart1_persean']['text'] = (
                '"英仙座 [联盟宪章] 旧译。"'
            )
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, mutated, set())

            # 5. Lock handoff: reject unreceipted D text and unreachable Calt edits.
            mutated_d = {k: dict(v) for k, v in base_tbl.items()}
            mutated_d[mk1_guards.INTERRUPT_D_RULE]['text'] = '别人的项目。'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, mutated_d, set())

            mutated_calt = {k: dict(v) for k, v in base_tbl.items()}
            mutated_calt[mk1_guards.INTERRUPT_CALT_RULE]['options'] = (
                mk1_guards.INTERRUPT_ZH_OPT
            )
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, mutated_calt, set())

            # 6. Active 7-key batch passes, then non-canonical rewrite fails.
            active_tbl = {k: dict(v) for k, v in base_tbl.items()}
            for spec in guards.APPROVED_SPECS:
                active_tbl[spec.rule_id]['text'] = guards.normalize(
                    inventory[spec.canonical_key].translation
                )
            self.assertTrue(
                guards.verify_audit_overlay(
                    inventory, stock_tbl, active_tbl, set(guards.TARGET_KEYS)
                )
            )
            active_tbl[guards.APPROVED_SPECS[0].rule_id]['text'] = '擅自改写的新译'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inventory, stock_tbl, active_tbl, set(guards.TARGET_KEYS)
                )

            # 7. Control column drift must fail.
            ctrl_tbl = {k: dict(v) for k, v in base_tbl.items()}
            ctrl_tbl['sdtuUmbraAskAgentSD']['conditions'] = '$tampered'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(inventory, stock_tbl, ctrl_tbl, set())

    def test_verify_terms_rejects_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root)
            guards.verify_terms_no_overlap(paths['terms'])

            (paths['terms'] / 'draft/data/campaign/rules.json').write_text(
                json.dumps([{'key': 'rules.csv#raoWarHero1$text'}]), encoding='utf-8'
            )
            with self.assertRaises(ReviewRequired):
                guards.verify_terms_no_overlap(paths['terms'])

    def test_verify_legacy_sources_rejects_extra_var(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root)
            orig_tbl = rule_rows(guards.read_rules_file(paths['original']))
            loc_tbl = rule_rows(guards.read_rules_file(paths['localization']))
            stock_tbl = rule_rows(guards.read_rules_file(paths['stock']))
            guards.verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl)

            loc_tbl['sdtuUmbraAskAgentSD']['text'] += ' $extraVar'
            with self.assertRaises(ReviewRequired):
                guards.verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl)

    def test_env_real_replay_when_configured(self) -> None:
        if not all(k in os.environ for k in ENV_KEYS):
            self.skipTest('未设置 RC9_REVISED_REUSE_* 环境变量，跳过实库集成测试')
        base = Path(os.environ['RC9_REVISED_REUSE_BASE'])
        stock = Path(os.environ['RC9_REVISED_REUSE_STOCK'])
        inventory = Path(os.environ['RC9_REVISED_REUSE_INVENTORY'])
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / 'out'
            cand = replay(base, stock, out_dir, inventory_path=inventory)
            self.assertTrue((cand / 'verified-mapped.json').is_file())


if __name__ == '__main__':
    unittest.main()

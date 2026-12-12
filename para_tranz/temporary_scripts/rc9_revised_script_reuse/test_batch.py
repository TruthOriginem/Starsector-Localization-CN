"""Isolated unit tests for rc9_revised_script_reuse guards and replay."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
import uuid
from dataclasses import replace
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from .guards import (
    APPROVED_SPECS,
    EXPECTED_SITES,
    SPECS,
    TARGET_KEYS,
    approvals,
    check_reused_script,
    verify_audit_overlay,
    verify_legacy_sources,
    verify_overlay,
    verify_terms_disjoint,
)
from .replay import replay

CSV_HEADER = 'id,trigger,conditions,script,text,options,notes\n'


def _csv_escape(value: str) -> str:
    if any(c in value for c in ',"\r\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _build_fixture(
    tmp_path: Path,
    *,
    mutate_sibling_text: bool = False,
    add_extra_overlay_file: bool = False,
) -> tuple[Path, Path, Path, Path, Path, Path]:
    """Build synthetic stock, original, localization, base, inventory, and terms."""
    stock_rows: list[str] = [CSV_HEADER]
    base_rows: list[str] = [CSV_HEADER]
    orig_rows: list[str] = [CSV_HEADER]
    loc_rows: list[str] = [CSV_HEADER]
    inv_entries: list[list[object]] = []
    extra_inv_entries: list[list[object]] = []
    extra_receipts: list[list[str]] = [
        ['csv', RULES, 'rules.csv#unrelatedRule$text', 'verified_write'],
        ['csv', RULES, 'rules.csv#unrelatedRule$options', 'verified_write'],
    ]

    max_idx = max(s.index for s in SPECS)
    by_idx = {s.index: s for s in SPECS}

    for idx in range(max_idx + 1):
        if idx in by_idx:
            s = by_idx[idx]
            rid = s.rule_id
            key = s.key_str
            base_text = (
                '已写回旁列中文'
                if (mutate_sibling_text and s.same_row_text_state == 'pending_en')
                else f'Stock text for {rid}'
            )
            base_opt = (
                'opt:已写回选项' if mutate_sibling_text else f'opt:Option for {rid}'
            )
            if mutate_sibling_text and s.same_row_text_state == 'pending_en':
                extra_receipts.append(
                    ['csv', RULES, f'rules.csv#{rid}$text', 'verified_write']
                )
                extra_inv_entries.append(
                    [
                        'csv',
                        RULES,
                        f'rules.csv#{rid}$text',
                        'same_key_same_source_candidate',
                        f'Stock text for {rid}',
                        '已写回旁列中文',
                        f'Stock text for {rid}',
                    ]
                )
            if mutate_sibling_text:
                extra_receipts.append(
                    ['csv', RULES, f'rules.csv#{rid}$options', 'verified_write']
                )
                extra_inv_entries.append(
                    [
                        'csv',
                        RULES,
                        f'rules.csv#{rid}$options',
                        'same_key_same_source_candidate',
                        f'opt:Option for {rid}',
                        'opt:已写回选项',
                        f'opt:Option for {rid}',
                    ]
                )
            stock_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        'DialogOptionSelected',
                        f'$option == {rid}',
                        s.rc9_stock_script,
                        f'Stock text for {rid}',
                        f'opt:Option for {rid}',
                        '',
                    )
                )
                + '\n'
            )
            base_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        'DialogOptionSelected',
                        f'$option == {rid}',
                        s.rc9_stock_script,
                        base_text,
                        base_opt,
                        '',
                    )
                )
                + '\n'
            )
            orig_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        'DialogOptionSelected',
                        f'$option == {rid}',
                        s.rc8_source_script,
                        f'Stock text for {rid}',
                        f'opt:Option for {rid}',
                        '',
                    )
                )
                + '\n'
            )
            loc_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        'DialogOptionSelected',
                        f'$option == {rid}',
                        s.rc8_translation_script,
                        f'旧译正文 {rid}',
                        f'opt:旧译选项 {rid}',
                        '',
                    )
                )
                + '\n'
            )
            inv_entries.append(
                [
                    'csv',
                    RULES,
                    key,
                    'changed_source',
                    s.rc8_source_script,
                    s.rc8_translation_script,
                    s.rc9_stock_script,
                ]
            )
        else:
            inv_entries.append(
                [
                    'csv',
                    RULES,
                    f'rules.csv#pad_{idx}$text',
                    'same_key_same_source_candidate',
                    f'pad {idx}',
                    f'填充 {idx}',
                    f'pad {idx}',
                ]
            )

    # Extra unrelated already-applied rule and sibling entries
    inv_entries.extend(extra_inv_entries)
    inv_entries.extend(
        [
            [
                'csv',
                RULES,
                'rules.csv#unrelatedRule$text',
                'same_key_same_source_candidate',
                'Hello',
                '你好',
                'Hello',
            ],
            [
                'csv',
                RULES,
                'rules.csv#unrelatedRule$options',
                'same_key_same_source_candidate',
                'opt:Leave',
                'opt:离开',
                'opt:Leave',
            ],
        ]
    )

    # Extra unrelated already-applied rule
    stock_rows.append(
        'unrelatedRule,PopulateOptions,true,AddText "hi",Hello,opt:Leave,\n'
    )
    base_rows.append('unrelatedRule,PopulateOptions,true,AddText "hi",你好,opt:离开,\n')
    orig_rows.append(
        'unrelatedRule,PopulateOptions,true,AddText "hi",Hello,opt:Leave,\n'
    )
    loc_rows.append('unrelatedRule,PopulateOptions,true,AddText "hi",你好,opt:离开,\n')

    stock_csv = tmp_path / 'stock' / RULES
    orig_csv = tmp_path / 'orig' / RULES
    loc_csv = tmp_path / 'loc' / RULES
    base_dir = tmp_path / 'base'
    inv_path = tmp_path / 'data-audit.json'
    terms_dir = tmp_path / 'terms'

    for path, content in (
        (stock_csv, ''.join(stock_rows)),
        (orig_csv, ''.join(orig_rows)),
        (loc_csv, ''.join(loc_rows)),
        (base_dir / 'overlay' / RULES, ''.join(base_rows)),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode('utf-8'))

    if add_extra_overlay_file:
        extra = base_dir / 'overlay' / 'data' / 'strings' / 'extra.json'
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text('{"extra": true}\n', encoding='utf-8')

    (base_dir / 'verified-mapped.json').write_text(
        json.dumps(extra_receipts),
        encoding='utf-8',
    )
    (base_dir / 'changes.json').write_text('[]\n', encoding='utf-8')
    inv_path.write_text(json.dumps(inv_entries, ensure_ascii=False), encoding='utf-8')

    for sub in ('draft', 'recheck'):
        p = terms_dir / sub / 'data' / 'campaign' / 'rules.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = (
            [
                {
                    'key': 'rules.csv#gaTJMissionText4$text',
                    'original': 'x',
                    'translation': '',
                    'stage': 0,
                }
            ]
            if sub == 'draft'
            else []
        )
        p.write_text(json.dumps(payload), encoding='utf-8')

    return stock_csv, orig_csv, loc_csv, base_dir, inv_path, terms_dir


class TestRc9RevisedScriptReuse(unittest.TestCase):
    def test_specs_invariants_and_approvals(self) -> None:
        self.assertEqual(len(SPECS), 15)
        self.assertEqual(len(APPROVED_SPECS), 15)
        self.assertEqual(len(EXPECTED_SITES), 15)
        with tempfile.TemporaryDirectory() as tmp:
            stock_csv, orig_csv, loc_csv, _, _, terms_dir = _build_fixture(Path(tmp))
            stock_tbl = rule_rows(stock_csv.read_text(encoding='utf-8'))
            orig_tbl = rule_rows(orig_csv.read_text(encoding='utf-8'))
            loc_tbl = rule_rows(loc_csv.read_text(encoding='utf-8'))
            verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl, terms_dir=terms_dir)
            items = approvals(orig_tbl, loc_tbl, stock_tbl, terms_dir=terms_dir)
            self.assertEqual(len(items), 15)

    def test_check_reused_script_guards_negative_cases(self) -> None:
        # Unchanged script
        s0 = SPECS[0]
        self.assertIsNotNone(
            check_reused_script(s0.kind, s0.rc9_stock_script, s0.rc9_stock_script)
        )
        # Altered dispatch line in ngcMercPicked
        assert s0.proposed_script is not None
        bad_dispatch = s0.proposed_script.replace(
            'FireBest NGCSelectDifficulty', 'FireAll NGCDifficultyOptions'
        )
        err = check_reused_script(s0.kind, s0.rc9_stock_script, bad_dispatch) or ''
        self.assertIn('非授权脚本行', err)

        # Altered AddTextSmall color
        bad_color = s0.proposed_script.replace(' good\n', ' highlight\n')
        err = check_reused_script(s0.kind, s0.rc9_stock_script, bad_color) or ''
        self.assertIn('缩进、色标', err)

        # Unescaped quote in SetTooltip (#3338)
        s_tip = next(s for s in SPECS if s.rule_id == 'BFFImmBornBuyerOptHubD')
        bad_tip = 'SetTooltip bffi_mmBornBuyerLeague "所谓"统领"的话语"'
        self.assertIsNotNone(
            check_reused_script(s_tip.kind, s_tip.rc9_stock_script, bad_tip)
        )

        # Modified comment line in #5666
        s_scav = next(s for s in SPECS if s.rule_id == 'gaFCScavengerWait3')
        assert s_scav.proposed_script is not None
        bad_comment = s_scav.proposed_script.replace(
            '#Call $global.gaFC_ref updateStage', '#Call $global.gaFC_ref modified'
        )
        err = (
            check_reused_script(s_scav.kind, s_scav.rc9_stock_script, bad_comment) or ''
        )
        self.assertIn('禁止修改注释', err)

        # Altered AddPopGrowth numbers in #8790
        s_pop = next(s for s in SPECS if s.rule_id == 'LOCRPremoveBecauseColony2')
        assert s_pop.proposed_script is not None
        bad_pop = s_pop.proposed_script.replace(
            'AddPopGrowth 2 90', 'AddPopGrowth 3 90'
        )
        err = check_reused_script(s_pop.kind, s_pop.rc9_stock_script, bad_pop) or ''
        self.assertIn('AddPopGrowth', err)

        # Extra colon or bad prefix in showMap (#8037)
        s_map = next(s for s in SPECS if s.rule_id == 'gaTJMissionText4')
        assert s_map.proposed_script is not None
        bad_prefix = s_map.proposed_script.replace('目标：', '目的地：')
        err = check_reused_script(s_map.kind, s_map.rc9_stock_script, bad_prefix) or ''
        self.assertIn('前缀', err)
        bad_colon = s_map.proposed_script.replace(
            '目标：$gaTJ_planetName ', '目标：$gaTJ_planetName:extra'
        )
        err = check_reused_script(s_map.kind, s_map.rc9_stock_script, bad_colon) or ''
        self.assertIn('冒号', err)

        # Curly brace in script
        bad_brace = s_map.proposed_script.replace(
            '目标：$gaTJ_planetName', '目标：{$gaTJ_planetName}'
        )
        err = check_reused_script(s_map.kind, s_map.rc9_stock_script, bad_brace) or ''
        self.assertIn('花括号', err)

    def test_terms_disjoint_rejects_script_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            terms = Path(tmp) / 'terms'
            for sub in ('draft', 'recheck'):
                p = terms / sub / 'data' / 'campaign' / 'rules.json'
                p.parent.mkdir(parents=True, exist_ok=True)
                data = (
                    [{'key': 'rules.csv#gaTJMissionText4$script'}]
                    if sub == 'draft'
                    else []
                )
                p.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ReviewRequired):
                verify_terms_disjoint(terms)

    def test_verify_overlay_and_tunable_held_support(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stock_csv, _, _, base_dir, inv_path, _ = _build_fixture(Path(tmp))
            stock_tbl = rule_rows(stock_csv.read_text(encoding='utf-8'))
            overlay_tbl = rule_rows(
                (base_dir / 'overlay' / RULES).read_text(encoding='utf-8')
            )
            inv_list = json.loads(inv_path.read_text(encoding='utf-8'))
            inventory = {('csv', RULES, row[2]): Candidate(*row) for row in inv_list}

            self.assertFalse(
                verify_audit_overlay(inventory, stock_tbl, overlay_tbl, set())
            )

            for s in APPROVED_SPECS:
                assert s.proposed_script is not None
                overlay_tbl[s.rule_id]['script'] = s.proposed_script
            receipts = set(TARGET_KEYS)
            self.assertTrue(
                verify_audit_overlay(inventory, stock_tbl, overlay_tbl, receipts)
            )

            # Incomplete receipts must fail
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(
                    inventory, stock_tbl, overlay_tbl, receipts - {TARGET_KEYS[0]}
                )

            # Control field drift must fail
            bad_ctrl = {k: dict(v) for k, v in overlay_tbl.items()}
            bad_ctrl['ngcMercPicked']['conditions'] = '$option == mutated'
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(inventory, stock_tbl, bad_ctrl, receipts)

            # Synthetic held spec enforcement (rejects mutation or receipt on held item)
            held_spec = replace(
                SPECS[0],
                disposition='held',
                proposed_script=None,
                hold_reason='synthetic hold test',
            )
            custom_specs = (held_spec, *SPECS[1:])
            custom_receipts = receipts - {SPECS[0].canonical_key}
            bad_held_tbl = {k: dict(v) for k, v in overlay_tbl.items()}
            # Still mutated in bad_held_tbl -> must raise
            with self.assertRaises(ReviewRequired):
                verify_overlay(
                    inventory,
                    stock_tbl,
                    bad_held_tbl,
                    custom_receipts,
                    specs=custom_specs,
                )
            bad_held_tbl[held_spec.rule_id]['script'] = stock_tbl[held_spec.rule_id][
                'script'
            ]
            self.assertTrue(
                verify_overlay(
                    inventory,
                    stock_tbl,
                    bad_held_tbl,
                    custom_receipts,
                    specs=custom_specs,
                )
            )
            with self.assertRaises(ReviewRequired):
                verify_overlay(
                    inventory,
                    stock_tbl,
                    bad_held_tbl,
                    custom_receipts | {held_spec.canonical_key},
                    specs=custom_specs,
                )

    def test_synthetic_replay_successor_compatible_and_reversible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stock_csv, orig_csv, loc_csv, base_dir, inv_path, terms_dir = (
                _build_fixture(
                    tmp_path, mutate_sibling_text=True, add_extra_overlay_file=True
                )
            )
            out_dir = (
                Path(tempfile.gettempdir()) / f'rc9-reuse-ut-{uuid.uuid4().hex[:8]}'
            )
            try:
                cand_dir = replay(
                    base_dir,
                    stock_csv,
                    out_dir,
                    inventory_path=inv_path,
                    terms_dir=terms_dir,
                    original_path=orig_csv,
                    localization_path=loc_csv,
                    relocated={},
                    closures={},
                    extended={},
                )
                extra_file = cand_dir / 'overlay' / 'data/strings/extra.json'
                self.assertTrue(extra_file.is_file())
                cand_rows = rule_rows(
                    (cand_dir / 'overlay' / RULES).read_text(encoding='utf-8')
                )
                self.assertEqual(
                    cand_rows['gaTJMissionText4']['text'], '已写回旁列中文'
                )
                self.assertEqual(
                    cand_rows['gaTJMissionText4']['options'], 'opt:已写回选项'
                )
                result = json.loads(
                    (cand_dir / 'result.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(result), 15)
                # Existing output directory must be rejected
                with self.assertRaises(ReviewRequired):
                    replay(
                        base_dir,
                        stock_csv,
                        out_dir,
                        inventory_path=inv_path,
                        terms_dir=terms_dir,
                        original_path=orig_csv,
                        localization_path=loc_csv,
                        relocated={},
                        closures={},
                        extended={},
                    )
            finally:
                shutil.rmtree(out_dir, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()

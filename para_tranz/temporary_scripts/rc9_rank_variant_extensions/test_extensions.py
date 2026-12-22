"""Unit tests for rc9_rank_variant_extensions guards, patcher, replay, and audit."""

from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED as SHARED_EXTENDED,
)
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    reconcile,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    Candidate,
    ReviewRequired,
)

from .guards import (
    COMMODITIES_PATH,
    DEFAULT_RANKS_PATH,
    DEFAULT_RANKS_UNTRANSLATED_NEW,
    EXTENDED,
    NEW_VARIANT_PATHS,
    SOURCE_KEYS,
    SPECS,
    TARGET_KEYS,
    verify_legacy_sources,
    verify_overlay,
)
from .patcher import apply_json_specs, reverse_json_specs
from .replay import replay

STOCK_RANKS = (
    '{\r\n'
    '\t"ranks":{\r\n'
    '\t\t"citizen":{"name":"Citizen"},\r\n'
    '\t\t"artificialIntelligence":{"name":"Artificial Intelligence"},\r\n'
    '\t\t"criminal":{name:"Criminal"},\r\n'
    '\t\t"fugitive":{"name":"Fugitive"}\r\n'
    '\t},\r\n'
    '\t"posts":{\r\n'
    '\t\t"criminal":{"name":"Criminal"},\r\n'
    '\t\t"personnelOfficer":{"name":"Personnel Officer"},\r\n'
    '\t\t"underworldBoss":{"name":"Underworld Boss"},\r\n'
    '\t\t"associate_academician":{"name":"Associate Academician"},\r\n'
    '\t\t"assistant_academician":{"name":"Assistant Academician"},\r\n'
    '\t\t"exile":{"name":"Exile"},\r\n'
    '\t\t"gammaCore":{"name":"Gamma Core"},\r\n'
    '\t\t"betaCore":{"name":"Beta Core"},\r\n'
    '\t\t"alphaCore":{"name":"Alpha Core"}\r\n'
    '\t}\r\n'
    '}\r\n'
)

RC8_ORIG_RANKS = (
    '{\r\n'
    '\t"ranks":{\r\n'
    '\t\t"citizen":{"name":"Citizen"}\r\n'
    '\t},\r\n'
    '\t"posts":{\r\n'
    '\t\t"criminal":{"name":"Criminal"}\r\n'
    '\t}\r\n'
    '}\r\n'
)

RC8_LOC_RANKS = (
    '{\r\n'
    '\t"ranks":{\r\n'
    '\t\t"citizen":{"name":"公民"}\r\n'
    '\t},\r\n'
    '\t"posts":{\r\n'
    '\t\t"criminal":{"name":"罪犯"}\r\n'
    '\t}\r\n'
    '}\r\n'
)

BASE_OVERLAY_RANKS = (
    '{\r\n'
    '\t"ranks":{\r\n'
    '\t\t"citizen":{"name":"公民"},\r\n'
    '\t\t"artificialIntelligence":{"name":"Artificial Intelligence"},\r\n'
    '\t\t"criminal":{name:"Criminal"},\r\n'
    '\t\t"fugitive":{"name":"Fugitive"}\r\n'
    '\t},\r\n'
    '\t"posts":{\r\n'
    '\t\t"criminal":{"name":"罪犯"},\r\n'
    '\t\t"personnelOfficer":{"name":"Personnel Officer"},\r\n'
    '\t\t"underworldBoss":{"name":"Underworld Boss"},\r\n'
    '\t\t"associate_academician":{"name":"Associate Academician"},\r\n'
    '\t\t"assistant_academician":{"name":"Assistant Academician"},\r\n'
    '\t\t"exile":{"name":"Exile"},\r\n'
    '\t\t"gammaCore":{"name":"Gamma Core"},\r\n'
    '\t\t"betaCore":{"name":"Beta Core"},\r\n'
    '\t\t"alphaCore":{"name":"Alpha Core"}\r\n'
    '\t}\r\n'
    '}\r\n'
)

COMMODITIES_EN = (
    'name,id,base price\n'
    'Alpha Core,alpha_core,150000\n'
    'Beta Core,beta_core,40000\n'
    'Gamma Core,gamma_core,10000\n'
)

COMMODITIES_ZH = (
    'name,id,base price\n'
    'Alpha 核心,alpha_core,150000\n'
    'Beta 核心,beta_core,40000\n'
    'Gamma 核心,gamma_core,10000\n'
)


def _variant_json(
    variant_id: str,
    hull_id: str,
    display_name: str,
    *,
    goal: bool | None = None,
) -> str:
    goal_line = (
        f'    "goalVariant": {"true" if goal else "false"},\n'
        if goal is not None
        else ''
    )
    return (
        '{\n'
        f'    "displayName": "{display_name}",\n'
        '    "fluxCapacitors": 10,\n'
        '    "fluxVents": 10,\n'
        f'{goal_line}'
        f'    "hullId": "{hull_id}",\n'
        f'    "variantId": "{variant_id}"\n'
        '}'
    )


def _write_bytes(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode('utf-8'))


def _build_fixture(root: Path) -> tuple[Path, Path, Path, Path, Path]:
    orig = root / 'orig'
    loc = root / 'loc'
    stock = root / 'stock'
    base = root / 'base'
    base_ov = base / 'overlay'

    _write_bytes(orig / DEFAULT_RANKS_PATH, RC8_ORIG_RANKS)
    _write_bytes(loc / DEFAULT_RANKS_PATH, RC8_LOC_RANKS)
    _write_bytes(stock / DEFAULT_RANKS_PATH, STOCK_RANKS)
    _write_bytes(base_ov / DEFAULT_RANKS_PATH, BASE_OVERLAY_RANKS)

    for tree, comm in (
        (orig, COMMODITIES_EN),
        (stock, COMMODITIES_EN),
        (loc, COMMODITIES_ZH),
        (base_ov, COMMODITIES_ZH),
    ):
        _write_bytes(tree / COMMODITIES_PATH, comm)

    source_variants = (
        (
            'data/variants/aurora/aurora_Assault.variant',
            'aurora_Assault',
            'aurora',
            'Assault',
            '突击',
            True,
        ),
        (
            'data/variants/aurora/aurora_Support.variant',
            'aurora_Support',
            'aurora',
            'Support',
            '支援',
            None,
        ),
        (
            'data/variants/apogee_Starting.variant',
            'apogee_Starting',
            'apogee',
            'Custom',
            '特装',
            None,
        ),
    )
    for rel, vid, hid, en, zh, goal in source_variants:
        _write_bytes(orig / rel, _variant_json(vid, hid, en, goal=goal))
        _write_bytes(stock / rel, _variant_json(vid, hid, en, goal=goal))
        _write_bytes(loc / rel, _variant_json(vid, hid, zh, goal=goal))
        _write_bytes(base_ov / rel, _variant_json(vid, hid, zh, goal=goal))

    for spec in SPECS:
        if spec.group != 'variant_display_name':
            continue
        assert spec.variant_id and spec.hull_id
        _write_bytes(
            stock / spec.target_path,
            _variant_json(
                spec.variant_id, spec.hull_id, spec.source, goal=spec.goal_variant
            ),
        )

    for tree in (orig, loc, stock, base_ov):
        _write_bytes(
            tree / 'data/world/factions/independent.faction',
            '{"id":"independent","displayName":"Independent"}\n',
        )

    receipts_rows = [
        [
            'json',
            DEFAULT_RANKS_PATH,
            f'{DEFAULT_RANKS_PATH}$.ranks.citizen.name',
            'verified_write',
        ],
        [
            'json',
            DEFAULT_RANKS_PATH,
            f'{DEFAULT_RANKS_PATH}$.posts.criminal.name',
            'verified_write',
        ],
        ['csv', COMMODITIES_PATH, 'commodities.csv#alpha_core$name', 'verified_write'],
        ['csv', COMMODITIES_PATH, 'commodities.csv#beta_core$name', 'verified_write'],
        ['csv', COMMODITIES_PATH, 'commodities.csv#gamma_core$name', 'verified_write'],
        [
            'json',
            'data/variants/aurora/aurora_Assault.variant',
            'data/variants/aurora/aurora_Assault.variant$.displayName',
            'verified_write',
        ],
        [
            'json',
            'data/variants/aurora/aurora_Support.variant',
            'data/variants/aurora/aurora_Support.variant$.displayName',
            'verified_write',
        ],
        [
            'json',
            'data/variants/apogee_Starting.variant',
            'data/variants/apogee_Starting.variant$.displayName',
            'verified_write',
        ],
    ]
    _write_bytes(
        base / 'verified-mapped.json',
        json.dumps(receipts_rows, ensure_ascii=False, indent=2) + '\n',
    )
    _write_bytes(
        base / 'changes.json',
        json.dumps({'anchors': [], 'stock': '', 'writes': [], 'held': []}, indent=2)
        + '\n',
    )

    by_idx = {
        0: [
            'json',
            DEFAULT_RANKS_PATH,
            f'{DEFAULT_RANKS_PATH}$.ranks.citizen.name',
            'same_key_same_source_candidate',
            'Citizen',
            '公民',
            'Citizen',
        ]
    }
    for spec in SPECS:
        by_idx[spec.inventory_index] = [
            spec.source_loader,
            spec.source_path,
            spec.source_key_str,
            spec.inventory_status,
            spec.source,
            spec.translation,
            spec.source,
        ]
    max_idx = max(by_idx)
    inv_rows = []
    for idx in range(max_idx + 1):
        if idx in by_idx:
            inv_rows.append(by_idx[idx])
        else:
            inv_rows.append(
                [
                    'txt',
                    f'dummy/item_{idx}.txt',
                    f'dummy/item_{idx}.txt',
                    'same_key_same_source_candidate',
                    f'EN_{idx}',
                    f'ZH_{idx}',
                    f'EN_{idx}',
                ]
            )
    inv_path = root / 'data-audit.json'
    _write_bytes(inv_path, json.dumps(inv_rows, ensure_ascii=False, indent=2) + '\n')
    return orig, loc, stock, base, inv_path


def _load_inv_dict(inv_path: Path) -> dict[tuple[str, str, str], Candidate]:
    rows = json.loads(inv_path.read_text(encoding='utf-8'))
    return {(r[0], r[1], r[2]): Candidate(*r) for r in rows}


class TestRankVariantExtensions(unittest.TestCase):
    def test_specs_and_extended_mapping_shape(self) -> None:
        self.assertEqual(len(SPECS), 8)
        self.assertEqual(len(SOURCE_KEYS), 7)
        self.assertEqual(len(TARGET_KEYS), 8)
        self.assertEqual(len(NEW_VARIANT_PATHS), 4)
        apogee_key = (
            'json',
            'data/variants/apogee_Starting.variant',
            'data/variants/apogee_Starting.variant$.displayName',
        )
        self.assertEqual(
            EXTENDED[apogee_key],
            (
                (
                    'json',
                    'data/variants/hyperion_Starting.variant',
                    'data/variants/hyperion_Starting.variant$.displayName',
                ),
                (
                    'json',
                    'data/variants/mudskipper2_Starting.variant',
                    'data/variants/mudskipper2_Starting.variant$.displayName',
                ),
            ),
        )
        merged = SHARED_EXTENDED
        self.assertGreater(len(merged), len(EXTENDED))
        for k, targets in EXTENDED.items():
            self.assertEqual(merged[k], targets)

    def test_patcher_idempotent_and_byte_reversible(self) -> None:
        rank_specs = [s for s in SPECS if s.group == 'default_ranks']
        patched, edited, already = apply_json_specs(
            BASE_OVERLAY_RANKS, STOCK_RANKS, DEFAULT_RANKS_PATH, rank_specs
        )
        self.assertEqual(len(edited), 4)
        self.assertEqual(already, [])
        self.assertIn('"criminal":{name:"罪犯"}', patched)
        self.assertIn('"gammaCore":{"name":"Gamma 核心"}', patched)
        self.assertIn('"betaCore":{"name":"Beta 核心"}', patched)
        self.assertIn('"alphaCore":{"name":"Alpha 核心"}', patched)
        self.assertIn('\r\n', patched)

        again, edited2, already2 = apply_json_specs(
            patched, STOCK_RANKS, DEFAULT_RANKS_PATH, rank_specs
        )
        self.assertEqual(again, patched)
        self.assertEqual(edited2, [])
        self.assertEqual(already2, [s.target_key for s in rank_specs])

        restored, reverted, rev_already = reverse_json_specs(
            patched, STOCK_RANKS, DEFAULT_RANKS_PATH, rank_specs
        )
        self.assertEqual(len(reverted), 4)
        self.assertEqual(rev_already, [])
        self.assertEqual(restored, BASE_OVERLAY_RANKS)

        var_spec = next(s for s in SPECS if s.variant_id == 'grendel_Assault')
        stock_var = _variant_json('grendel_Assault', 'grendel', 'Assault', goal=True)
        patched_var, v_ed, v_al = apply_json_specs(
            stock_var, stock_var, var_spec.target_path, [var_spec]
        )
        self.assertEqual(v_ed, [var_spec.target_key])
        self.assertEqual(v_al, [])
        self.assertFalse(patched_var.endswith('\n'))
        again_var, v_ed2, v_al2 = apply_json_specs(
            patched_var, stock_var, var_spec.target_path, [var_spec]
        )
        self.assertEqual(again_var, patched_var)
        self.assertEqual(v_ed2, [])
        self.assertEqual(v_al2, [var_spec.target_key])
        restored_var, v_rev, _ = reverse_json_specs(
            patched_var, stock_var, var_spec.target_path, [var_spec]
        )
        self.assertEqual(len(v_rev), 1)
        self.assertEqual(restored_var, stock_var)

    def test_guards_reject_partial_receipts_and_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig, loc, stock, base, inv_path = _build_fixture(root)
            verify_legacy_sources(orig, loc, stock)
            inv = _load_inv_dict(inv_path)
            receipts = {
                (r[0], r[1], r[2])
                for r in json.loads(
                    (base / 'verified-mapped.json').read_text(encoding='utf-8')
                )
            }
            verify_overlay(inv, stock, base / 'overlay', receipts)

            # Partial receipts (7/8 instead of 0 or 8) must fail.
            partial = receipts | set(TARGET_KEYS[:7])
            with self.assertRaises(ReviewRequired):
                verify_overlay(inv, stock, base / 'overlay', partial)

            # Missing source receipt must fail.
            with self.assertRaises(ReviewRequired):
                verify_overlay(
                    inv, stock, base / 'overlay', receipts - {SOURCE_KEYS[1]}
                )

            # Modifying an untranslated new rank key must fail.
            bad_overlay = root / 'bad_overlay'
            shutil.copytree(base / 'overlay', bad_overlay)
            _write_bytes(
                bad_overlay / DEFAULT_RANKS_PATH,
                BASE_OVERLAY_RANKS.replace('"Fugitive"', '"逃犯"'),
            )
            with self.assertRaises(ReviewRequired):
                verify_overlay(inv, stock, bad_overlay, receipts)

            # Faction override of ranks.criminal must fail.
            bad_fac_stock = root / 'bad_fac_stock'
            for p in stock.rglob('*'):
                if p.is_file():
                    _write_bytes(
                        bad_fac_stock / p.relative_to(stock),
                        p.read_text(encoding='utf-8'),
                    )
            _write_bytes(
                bad_fac_stock / 'data/world/factions/pirates.faction',
                '{"id":"pirates","ranks":{"ranks":{"criminal":{"name":"Pirate"}}}}\n',
            )
            with self.assertRaises(ReviewRequired):
                verify_legacy_sources(orig, loc, bad_fac_stock)

    def test_end_to_end_replay_and_audit_on_isolated_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig, loc, stock, base, inv_path = _build_fixture(root)
            out_dir = root / 'replay-out'
            cand = replay(
                base,
                stock,
                out_dir,
                inventory_path=inv_path,
                orig_root=orig,
                loc_root=loc,
                relocated={},
                closures={},
                base_extended={},
            )
            self.assertTrue((cand / 'overlay' / DEFAULT_RANKS_PATH).is_file())
            for rel in NEW_VARIANT_PATHS:
                self.assertTrue((cand / 'overlay' / rel).is_file())
                self.assertFalse((base / 'overlay' / rel).exists())

            added = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(len(added), 8)
            vm = json.loads((cand / 'verified-mapped.json').read_text(encoding='utf-8'))
            self.assertEqual(len(vm), 16)

            # Reconcile before vs after proves zero double-counting.
            inv = _load_inv_dict(inv_path)
            before_receipts = {
                (r[0], r[1], r[2])
                for r in json.loads(
                    (base / 'verified-mapped.json').read_text(encoding='utf-8')
                )
            }
            after_receipts = {(r[0], r[1], r[2]) for r in vm}
            ext = EXTENDED
            res_before = reconcile(inv, before_receipts, {}, {}, ext)
            res_after = reconcile(inv, after_receipts, {}, {}, ext)
            verify_overlay(inv, stock, cand / 'overlay', after_receipts)
            self.assertEqual(
                sum(r.status == 'verified_write' for r in res_after.values()), 8
            )
            self.assertEqual(
                Counter(r.status for r in res_before.values()),
                Counter(r.status for r in res_after.values()),
            )
            self.assertEqual(
                {k for k in inv if res_before[k] != res_after[k]},
                set(SOURCE_KEYS),
            )

            # Reject existing output dir or non-TEMP output dir.
            with self.assertRaises(ReviewRequired):
                replay(
                    base,
                    stock,
                    out_dir,
                    inventory_path=inv_path,
                    orig_root=orig,
                    loc_root=loc,
                )
            with self.assertRaises(ReviewRequired):
                replay(
                    base,
                    stock,
                    Path(__file__).with_name('should_not_exist'),
                    inventory_path=inv_path,
                    orig_root=orig,
                    loc_root=loc,
                )

            # Verify untranslated new keys in default_ranks stayed English.
            cand_ranks = (cand / 'overlay' / DEFAULT_RANKS_PATH).read_text(
                encoding='utf-8'
            )
            for expected_en in DEFAULT_RANKS_UNTRANSLATED_NEW.values():
                self.assertIn(f'"{expected_en}"', cand_ranks)

            # Verify all 4 target variants differ ONLY on displayName.
            for spec in SPECS:
                if spec.group != 'variant_display_name':
                    continue
                s_obj = json.loads(
                    (stock / spec.target_path).read_text(encoding='utf-8')
                )
                c_obj = json.loads(
                    (cand / 'overlay' / spec.target_path).read_text(encoding='utf-8')
                )
                s_copy = copy.deepcopy(s_obj)
                c_copy = copy.deepcopy(c_obj)
                self.assertEqual(s_copy.pop('displayName'), spec.source)
                self.assertEqual(c_copy.pop('displayName'), spec.translation)
                self.assertEqual(s_copy, c_copy)


if __name__ == '__main__':
    unittest.main()

"""Unit and negative-control tests for the 15 RC9 descriptions.csv extensions."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any, cast

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
    Resolution,
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import Candidate, ReviewRequired

from .guards import (
    ASPECT_SHIP,
    CSV_COLUMNS,
    DESCRIPTION_EXTENDED,
    DESCRIPTIONS,
    SHROUDED_ENTITY_EN,
    SHROUDED_ENTITY_ZH,
    SHROUDED_SHIP_IDS,
    SOURCE_KEYS,
    SPECS,
    TARGET_KEYS,
    THREAT_SHIP_IDS,
    UNIDENTIFIED_VESSEL_EN,
    UNIDENTIFIED_VESSEL_ZH,
    UNKNOWN_ENTRY_EN,
    UNKNOWN_ENTRY_ZH,
    VOLTURN_CUSTOM,
    VOLTURN_VARIANT_IDS,
    DescId,
    desc_key,
    description_rows,
    verify_audit_layer,
    verify_descriptions_receipts,
    verify_legacy_sources,
    verify_overlay,
)
from .replay import apply_descriptions_batch, replay, reverse_descriptions_batch


def _make_csv(rows: dict[DescId, dict[str, str]], *, cell_eol: str = '\n') -> str:
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    writer.writerow(CSV_COLUMNS)
    for row in rows.values():
        writer.writerow([row[col].replace('\n', cell_eol) for col in CSV_COLUMNS])
    return buf.getvalue()


def _base_row(row_id: str, row_type: str, **overrides: str) -> dict[str, str]:
    row = {col: '' for col in CSV_COLUMNS}
    row['id'] = row_id
    row['type'] = row_type
    row.update(overrides)
    return row


def _make_rc8_original_and_loc() -> tuple[
    dict[DescId, dict[str, str]], dict[DescId, dict[str, str]]
]:
    orig: dict[DescId, dict[str, str]] = {
        ('unrelated', 'CUSTOM'): _base_row(
            'unrelated', 'CUSTOM', text1='Quote\x93test'
        ),
        ASPECT_SHIP: _base_row(
            'aspect',
            'SHIP',
            text1='Aspect body',
            text2=UNIDENTIFIED_VESSEL_EN,
            text3=SPECS[0].source,
        ),
        VOLTURN_CUSTOM: _base_row(
            'planet_volturn',
            'CUSTOM',
            text1=SPECS[-1].source,
            text3='Original Volturn political history.',
        ),
    }
    loc: dict[DescId, dict[str, str]] = {
        ('unrelated', 'CUSTOM'): _base_row('unrelated', 'CUSTOM', text1='引号测试'),
        ASPECT_SHIP: _base_row(
            'aspect',
            'SHIP',
            text1='星相正文',
            text2=UNIDENTIFIED_VESSEL_ZH,
            text3=SPECS[0].translation,
        ),
        VOLTURN_CUSTOM: _base_row(
            'planet_volturn',
            'CUSTOM',
            text1=SPECS[-1].translation,
            text3='Volturn 原版政治背景。',
        ),
    }
    for ship_id in THREAT_SHIP_IDS:
        rid: DescId = (ship_id, 'SHIP')
        orig[rid] = _base_row(ship_id, 'SHIP', text1=f'{ship_id} lore')
        loc[rid] = _base_row(ship_id, 'SHIP', text1=f'{ship_id} 中文')
    for ship_id in SHROUDED_SHIP_IDS:
        rid = (ship_id, 'SHIP')
        orig[rid] = _base_row(
            ship_id,
            'SHIP',
            text1=f'{ship_id} lore',
            text2=SHROUDED_ENTITY_EN,
        )
        loc[rid] = _base_row(
            ship_id,
            'SHIP',
            text1=f'{ship_id} 中文',
            text2=SHROUDED_ENTITY_ZH,
        )
    return orig, loc


def _make_rc9_stock_and_base() -> tuple[
    dict[DescId, dict[str, str]],
    dict[DescId, dict[str, str]],
    set[tuple[str, str, str]],
]:
    orig, loc = _make_rc8_original_and_loc()
    stock = {k: dict(v) for k, v in orig.items()}
    base = {k: dict(v) for k, v in loc.items()}

    for ship_id in THREAT_SHIP_IDS:
        rid: DescId = (ship_id, 'SHIP')
        stock[rid]['text2'] = UNIDENTIFIED_VESSEL_EN
        stock[rid]['text3'] = UNKNOWN_ENTRY_EN
        base[rid]['text2'] = UNIDENTIFIED_VESSEL_EN
        base[rid]['text3'] = UNKNOWN_ENTRY_EN

    for ship_id in SHROUDED_SHIP_IDS:
        rid = (ship_id, 'SHIP')
        stock[rid]['text3'] = UNKNOWN_ENTRY_EN
        base[rid]['text3'] = UNKNOWN_ENTRY_EN

    for idx, planet_id in enumerate(VOLTURN_VARIANT_IDS):
        rid = (planet_id, 'CUSTOM')
        row = _base_row(
            planet_id,
            'CUSTOM',
            text1=SPECS[-1].source,
            text3=f'Volturn ending {idx}: {planet_id}',
        )
        stock[rid] = dict(row)
        base[rid] = dict(row)

    base_receipts: set[tuple[str, str, str]] = {
        desc_key('unrelated', 'CUSTOM', 'text1'),
        desc_key('aspect', 'SHIP', 'text1'),
        desc_key('aspect', 'SHIP', 'text2'),
        desc_key('aspect', 'SHIP', 'text3'),
        desc_key('planet_volturn', 'CUSTOM', 'text1'),
        desc_key('planet_volturn', 'CUSTOM', 'text3'),
        *(desc_key(s, 'SHIP', 'text1') for s in THREAT_SHIP_IDS),
        *(desc_key(s, 'SHIP', 'text1') for s in SHROUDED_SHIP_IDS),
        *(desc_key(s, 'SHIP', 'text2') for s in SHROUDED_SHIP_IDS),
    }
    return stock, base, base_receipts


def _make_inventory() -> dict[tuple[str, str, str], Candidate]:
    by_idx = {
        spec.inventory_index: (
            spec.source_key,
            spec.inventory_status,
            spec.source,
            spec.translation,
        )
        for spec in SPECS
    }
    by_idx[15289] = (
        desc_key('aspect', 'SHIP', 'text2'),
        'same_key_same_source_candidate',
        UNIDENTIFIED_VESSEL_EN,
        UNIDENTIFIED_VESSEL_ZH,
    )
    max_idx = max(by_idx)
    ordered: dict[tuple[str, str, str], Candidate] = {}
    for idx in range(max_idx + 1):
        if idx in by_idx:
            key, status, src, zh = by_idx[idx]
            ordered[key] = Candidate(*key, status, src, zh, src)
        else:
            dummy = rule_key(f'dummy_{idx}', 'text')
            ordered[dummy] = Candidate(
                *dummy,
                'same_key_same_source_candidate',
                f'en_{idx}',
                f'zh_{idx}',
                f'en_{idx}',
            )
    for k_id, field in (
        ('unrelated', 'text1'),
        ('aspect', 'text1'),
        ('planet_volturn', 'text3'),
    ):
        rtype = 'SHIP' if k_id == 'aspect' else 'CUSTOM'
        key = desc_key(k_id, rtype, cast(Any, field))
        ordered[key] = Candidate(*key, 'same_key_same_source_candidate', 'A', '甲', 'A')
    for s in THREAT_SHIP_IDS:
        key = desc_key(s, 'SHIP', 'text1')
        ordered[key] = Candidate(*key, 'same_key_same_source_candidate', 'A', '甲', 'A')
    for s in SHROUDED_SHIP_IDS:
        for f in ('text1', 'text2'):
            key = desc_key(s, 'SHIP', cast(Any, f))
            ordered[key] = Candidate(
                *key, 'same_key_same_source_candidate', 'A', '甲', 'A'
            )
    return ordered


class MappingAndReconcileTest(unittest.TestCase):
    def test_manifest_counts_and_disjoint_from_rules_maps(self) -> None:
        self.assertEqual(len(SPECS), 15)
        self.assertEqual(len(SOURCE_KEYS), 2)
        self.assertEqual(len(TARGET_KEYS), 15)
        self.assertEqual(len(set(TARGET_KEYS)), 15)
        self.assertEqual(
            {k: len(v) for k, v in DESCRIPTION_EXTENDED.items()},
            {
                desc_key('aspect', 'SHIP', 'text3'): 11,
                desc_key('planet_volturn', 'CUSTOM', 'text1'): 4,
            },
        )
        self.assertLessEqual(DESCRIPTION_EXTENDED.items(), EXTENDED.items())
        self.assertTrue(set(DESCRIPTION_EXTENDED).isdisjoint(RELOCATED))

    def test_reconcile_prevents_double_count_and_rejects_partial_groups(self) -> None:
        inv = _make_inventory()
        _, _, base_receipts = _make_rc9_stock_and_base()
        full_receipts = base_receipts | {
            k for k in inv if k[1] == 'data/campaign/rules.csv'
        }
        closures: dict[tuple[str, str, str], Closure] = {}

        base_res = reconcile(inv, full_receipts, {}, closures, DESCRIPTION_EXTENDED)
        ext_res = reconcile(
            inv,
            full_receipts | set(TARGET_KEYS),
            {},
            closures,
            DESCRIPTION_EXTENDED,
        )
        self.assertEqual(
            Counter(r.status for r in base_res.values()),
            Counter(r.status for r in ext_res.values()),
        )
        self.assertEqual(
            set(k for k in inv if base_res[k] != ext_res[k]), set(SOURCE_KEYS)
        )
        for src_key in SOURCE_KEYS:
            self.assertEqual(
                ext_res[src_key],
                Resolution('verified_write', src_key, DESCRIPTION_EXTENDED[src_key]),
            )

        for src_key, tgts in DESCRIPTION_EXTENDED.items():
            for subset_size in range(1, len(tgts)):
                for subset in combinations(tgts, subset_size):
                    with self.subTest(src=src_key[2], subset_size=subset_size):
                        with self.assertRaises(ReviewRequired):
                            reconcile(
                                inv,
                                full_receipts | set(subset),
                                {},
                                closures,
                                DESCRIPTION_EXTENDED,
                            )
                    break


class GuardsTest(unittest.TestCase):
    def test_legacy_sources_guard_and_negative_controls(self) -> None:
        orig, loc = _make_rc8_original_and_loc()
        stock, _, _ = _make_rc9_stock_and_base()
        verify_legacy_sources(orig, loc, stock)

        # RC8 Threat text2 must be empty.
        bad_orig = {k: dict(v) for k, v in orig.items()}
        bad_orig[('skirmish_unit', 'SHIP')]['text2'] = 'Nonempty'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(bad_orig, loc, stock)

        # RC8 must not already have Volturn variants.
        bad_loc = {k: dict(v) for k, v in loc.items()}
        bad_loc[('planet_volturn_achilles', 'CUSTOM')] = dict(
            stock[('planet_volturn_achilles', 'CUSTOM')]
        )
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, bad_loc, stock)

        # Shrouded text2 must stay Unidentified Entity / 不明物体.
        bad_stock = {k: dict(v) for k, v in stock.items()}
        bad_stock[('shrouded_maw', 'SHIP')]['text2'] = 'Unidentified Vessel'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_stock)

    def test_wrong_path_rules_dict_rejected(self) -> None:
        inv = _make_inventory()
        rules_like: Any = {
            'gaDHOjustFoundArrayStart': {
                'id': 'gaDHOjustFoundArrayStart',
                'text': 'x',
            }
        }
        with self.assertRaises(ReviewRequired):
            verify_overlay(inv, rules_like, rules_like, set())

    def test_receipts_and_overlay_guards(self) -> None:
        inv = _make_inventory()
        stock, base, base_receipts = _make_rc9_stock_and_base()
        stock_raw = _make_csv(stock, cell_eol='\n')
        base_raw = _make_csv(base, cell_eol='\n')

        # Baseline (0 of 15 targets) passes.
        verify_descriptions_receipts(stock_raw, base_raw, base_receipts)
        verify_overlay(
            inv, stock, base, base_receipts, stock_raw=stock_raw, overlay_raw=base_raw
        )

        altered = {k: dict(v) for k, v in base.items()}
        altered[('skirmish_unit', 'SHIP')]['text2'] = UNIDENTIFIED_VESSEL_ZH
        with self.assertRaises(ReviewRequired):
            verify_overlay(inv, stock, altered, base_receipts)

        # Partial group (e.g. only the 11 text3 receipts) fails.
        threat_only = DESCRIPTION_EXTENDED[desc_key('aspect', 'SHIP', 'text3')]
        with self.assertRaises(ReviewRequired):
            verify_overlay(inv, stock, base, base_receipts | set(threat_only))

        # Unreceipted edit fails.
        tampered = {k: dict(v) for k, v in base.items()}
        tampered[('planet_volturn_achilles', 'CUSTOM')]['text1'] = SPECS[-1].translation
        tampered_raw = _make_csv(tampered)
        with self.assertRaises(ReviewRequired):
            verify_descriptions_receipts(stock_raw, tampered_raw, base_receipts)

        # Phantom receipt fails.
        with self.assertRaises(ReviewRequired):
            verify_descriptions_receipts(
                stock_raw, base_raw, base_receipts | {TARGET_KEYS[0]}
            )

        # Shrouded text2 overwritten by 不明舰船 fails witness check.
        patched_raw, applied, already = apply_descriptions_batch(
            base_raw, stock_raw, SPECS
        )
        self.assertEqual(len(applied), 15)
        self.assertEqual(already, [])
        patched_rows = description_rows(patched_raw)
        bad_shrouded = {k: dict(v) for k, v in patched_rows.items()}
        bad_shrouded[('shrouded_eye', 'SHIP')]['text2'] = '不明舰船'
        with self.assertRaises(ReviewRequired):
            verify_overlay(inv, stock, bad_shrouded, base_receipts | set(TARGET_KEYS))

        # Volturn text3 tampered fails non-target field check.
        bad_volturn = {k: dict(v) for k, v in patched_rows.items()}
        bad_volturn[('planet_volturn_church', 'CUSTOM')]['text3'] = '篡改文本'
        with self.assertRaises(ReviewRequired):
            verify_overlay(inv, stock, bad_volturn, base_receipts | set(TARGET_KEYS))

    def test_verify_audit_layer_end_to_end(self) -> None:
        inv = _make_inventory()
        stock, base, base_receipts = _make_rc9_stock_and_base()
        stock_raw = _make_csv(stock, cell_eol='\n')
        base_raw = _make_csv(base, cell_eol='\n')
        patched_raw, _, _ = apply_descriptions_batch(base_raw, stock_raw, SPECS)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_dir = root / 'core'
            layer_dir = root / 'layer'
            (core_dir / DESCRIPTIONS).parent.mkdir(parents=True)
            (layer_dir / 'overlay' / DESCRIPTIONS).parent.mkdir(parents=True)
            (core_dir / DESCRIPTIONS).write_bytes(stock_raw.encode('utf-8'))
            (layer_dir / 'overlay' / DESCRIPTIONS).write_bytes(
                patched_raw.encode('utf-8')
            )

            verify_audit_layer(
                inv,
                layer_dir=layer_dir,
                stock_core_dir=core_dir,
                receipts=base_receipts | set(TARGET_KEYS),
            )
            with self.assertRaises(ReviewRequired):
                verify_audit_layer(
                    inv,
                    layer_dir=layer_dir,
                    stock_core_dir=core_dir,
                    receipts=base_receipts,
                )


class ReplayEndToEndTest(unittest.TestCase):
    def test_idempotent_reversible_replay_on_isolated_temp_dir(self) -> None:
        orig, loc = _make_rc8_original_and_loc()
        stock, base, base_receipts = _make_rc9_stock_and_base()
        inv = _make_inventory()

        orig_raw = _make_csv(orig, cell_eol='\r\n')
        loc_raw = _make_csv(loc, cell_eol='\r\n')
        stock_raw = _make_csv(stock, cell_eol='\n')
        base_raw = _make_csv(base, cell_eol='\n')

        # Direct batch idempotency and byte-for-byte reversibility.
        patched, applied, already = apply_descriptions_batch(base_raw, stock_raw, SPECS)
        self.assertEqual(len(applied), 15)
        self.assertEqual(already, [])
        again, applied2, already2 = apply_descriptions_batch(patched, stock_raw, SPECS)
        self.assertEqual(again, patched)
        self.assertEqual(applied2, [])
        self.assertEqual(len(already2), 15)
        restored, reverted = reverse_descriptions_batch(patched, stock_raw, SPECS)
        self.assertEqual(len(reverted), 15)
        self.assertEqual(restored, base_raw)

        with tempfile.TemporaryDirectory() as sandbox_str:
            sandbox = Path(sandbox_str)
            orig_path = sandbox / 'orig' / DESCRIPTIONS
            loc_path = sandbox / 'loc' / DESCRIPTIONS
            stock_path = sandbox / 'stock' / DESCRIPTIONS
            base_dir = sandbox / 'base'
            inv_path = sandbox / 'data-audit.json'
            untouched_rel = 'data/strings/other.txt'

            for p, content in (
                (orig_path, orig_raw),
                (loc_path, loc_raw),
                (stock_path, stock_raw),
                (base_dir / 'overlay' / DESCRIPTIONS, base_raw),
                (base_dir / 'overlay' / untouched_rel, 'untouched\n'),
            ):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(content.encode('utf-8', errors='surrogateescape'))

            (base_dir / 'changes.json').write_text('[]\n', encoding='utf-8')
            full_base_receipts = sorted(
                base_receipts | {k for k in inv if k[1] == 'data/campaign/rules.csv'}
            )
            ledger_rows = [
                [k, p, key, 'verified_write'] for k, p, key in full_base_receipts
            ]
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(ledger_rows, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
            )
            inv_rows = [
                [c.kind, c.path, c.key, c.status, c.source, c.translation, c.target]
                for c in inv.values()
            ]
            inv_path.write_text(
                json.dumps(inv_rows, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
            )

            out_root = Path(tempfile.mkdtemp(prefix='rc9-desc-ext-test-')).resolve()
            # replay requires non-existent directory under TEMP.
            out_root.rmdir()
            try:
                cand = replay(
                    base_dir,
                    stock_path,
                    out_root,
                    inventory_path=inv_path,
                    original_path=orig_path,
                    localization_path=loc_path,
                    relocated_map={},
                    closures_map={},
                    base_extended_map={},
                )
                self.assertEqual(cand, out_root / 'candidate')
                self.assertEqual(
                    (cand / 'overlay' / untouched_rel).read_text(encoding='utf-8'),
                    'untouched\n',
                )
                result_rows = json.loads(
                    (cand / 'result.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(result_rows), 15)
                merged_rows = json.loads(
                    (cand / 'verified-mapped.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(merged_rows), len(ledger_rows) + 15)

                cand_rows = description_rows(
                    (cand / 'overlay' / DESCRIPTIONS).read_text(encoding='utf-8')
                )
                for ship_id in THREAT_SHIP_IDS:
                    self.assertEqual(
                        cand_rows[(ship_id, 'SHIP')]['text2'], UNIDENTIFIED_VESSEL_EN
                    )
                    self.assertEqual(
                        cand_rows[(ship_id, 'SHIP')]['text3'], UNKNOWN_ENTRY_ZH
                    )
                for ship_id in SHROUDED_SHIP_IDS:
                    self.assertEqual(
                        cand_rows[(ship_id, 'SHIP')]['text2'], SHROUDED_ENTITY_ZH
                    )
                    self.assertEqual(
                        cand_rows[(ship_id, 'SHIP')]['text3'], UNKNOWN_ENTRY_ZH
                    )
                for planet_id in VOLTURN_VARIANT_IDS:
                    self.assertEqual(
                        cand_rows[(planet_id, 'CUSTOM')]['text1'],
                        cand_rows[VOLTURN_CUSTOM]['text1'],
                    )
                    self.assertEqual(
                        cand_rows[(planet_id, 'CUSTOM')]['text3'],
                        stock[(planet_id, 'CUSTOM')]['text3'],
                    )

                # Re-running replay onto already-patched candidate as base must fail.
                out_root2 = Path(
                    tempfile.mkdtemp(prefix='rc9-desc-ext-test2-')
                ).resolve()
                out_root2.rmdir()
                with self.assertRaises(ReviewRequired):
                    replay(
                        cand,
                        stock_path,
                        out_root2,
                        inventory_path=inv_path,
                        original_path=orig_path,
                        localization_path=loc_path,
                    )
            finally:
                if out_root.exists():
                    import shutil

                    shutil.rmtree(out_root, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()

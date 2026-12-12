"""Unit and negative-control tests for rc9_unmapped_skill_skin19."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19 import replay
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.guards import (
    CANONICAL_LEDGER_COUNT,
    EXPECTED_JAR_DISPOSITION_COUNT,
    build_independent_ledger,
    verify_not_in_main_ledgers,
    verify_semantic_and_nontarget_diff,
    verify_venture_p_and_rc9_structures,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.manifest import (
    SKILL_SCOPE_COUNT,
    SKIN_DESIGNATION_COUNT,
    TARGETS,
    TOTAL_TARGET_COUNT,
    VENTURE_P_REL,
    approved_targets,
    held_targets,
    targets_by_file,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.patcher import (
    patch_file_text,
    reverse_patch_file_text,
)


def _dummy_main_ledger_inputs() -> tuple[list[list[str]], list[dict], set[str]]:
    verified: list[list[str]] = []
    skin_files = [
        'data/hulls/skins/cerberus_luddic_path.skin',
        'data/hulls/skins/hound_luddic_path.skin',
        'data/hulls/skins/mudskipper2.skin',
        'data/hulls/skins/venture_p.skin',
        'data/hulls/skins/venture_pather.skin',
    ]
    mapped_dicts: list[dict] = []
    for rel in skin_files:
        for field in ('hullName', 'tech', 'descriptionPrefix'):
            key = f'{rel}$.{field}'
            verified.append(['json', rel, key, 'verified_write'])
            mapped_dicts.append(
                {
                    'path': rel,
                    'key': key,
                    'status': 'same_key_same_source_candidate',
                    'resolution': {'status': 'verified_write'},
                }
            )
    while len(mapped_dicts) < CANONICAL_LEDGER_COUNT:
        idx = len(mapped_dicts)
        mapped_dicts.append(
            {
                'path': 'data/campaign/rules.csv',
                'key': f'rules.csv#dummy_{idx}$text',
                'status': 'pending',
                'resolution': {'status': 'pending'},
            }
        )
    jar_keys = {
        f'starfarer.api.jar#{i:06d}' for i in range(EXPECTED_JAR_DISPOSITION_COUNT)
    }
    return verified, mapped_dicts, jar_keys


class SkillSkin19Tests(unittest.TestCase):
    def test_no_hardcoded_user_paths(self) -> None:
        pkg_dir = Path(replay.__file__).resolve().parent
        this_file = Path(__file__).resolve()
        for path in pkg_dir.iterdir():
            if (
                path.is_file()
                and path.resolve() != this_file
                and path.suffix in ('.py', '.java')
            ):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('AppData\\Local\\Temp', text)
                self.assertNotIn('AppData/Local/Temp', text)
                self.assertNotIn('C:\\Users\\', text)

    def test_manifest_counts_and_dispositions(self) -> None:
        self.assertEqual(len(TARGETS), TOTAL_TARGET_COUNT)
        self.assertEqual(TOTAL_TARGET_COUNT, 19)
        self.assertEqual(
            sum(1 for t in TARGETS if t.kind == 'skill_scope'), SKILL_SCOPE_COUNT
        )
        self.assertEqual(
            sum(1 for t in TARGETS if t.kind == 'skin_designation'),
            SKIN_DESIGNATION_COUNT,
        )
        self.assertEqual(len({t.key for t in TARGETS}), 19)
        self.assertEqual(len(approved_targets()), 18)
        held = held_targets()
        self.assertEqual(len(held), 1)
        self.assertEqual(
            held[0].key, 'data/characters/skills/neural_link.skill$.scopeStr'
        )

    def test_positive_point_patch_reverse_and_idempotency_with_comments(self) -> None:
        carrier = targets_by_file(only_approved=True)[
            'data/characters/skills/carrier_group.skill'
        ]
        stock = (
            '{\r\n'
            '\t"id":"carrier_group",\r\n'
            '\t"governingAptitude":"leadership",\r\n'
            '\t"compressHullmods":false,\r\n'
            '\t#"scope":ALL_CARRIERS,\r\n'
            '\t"scope":CUSTOM,\r\n'
            '\t"scopeStr":"all ships with fighter bays",\r\n'
            '\t"scope2":CUSTOM,\r\n'
            '\t"scopeStr2":"grants increased effect to ships with officers, including flagship",\r\n'  # noqa: E501
            '\t#"scopeStr":"all ships with non-built-in fighter bays",\r\n'
            '\t"effectGroups":[\r\n'
            '\t\t{"requiredSkillLevel":1,"effects":[{"type":"ALL_FIGHTERS_IN_FLEET","script":"com.fs.starfarer.api.impl.campaign.skills.CarrierGroup$Level2"}]}\r\n'
            '\t],\r\n'
            '}\r\n'
        )
        loc = stock.replace(
            '"scopeStr":"all ships with fighter bays"',
            '"scopeStr":"所有带飞行甲板的舰船"',
        ).replace(
            '"scopeStr2":"grants increased effect to ships with officers, including flagship"',  # noqa: E501
            '"scopeStr2":"配备军官的舰船，包括座舰 (效果更佳)"',
        )
        patched, recs, changed = patch_file_text(
            base_text=stock,
            loc_text=loc,
            orig_text=stock,
            stock_text=stock,
            rel_path='data/characters/skills/carrier_group.skill',
            targets=carrier,
        )
        self.assertTrue(changed)
        self.assertEqual(len(recs), 2)
        self.assertEqual(patched, loc)
        self.assertIn('\r\n', patched)
        self.assertIn(
            '#"scopeStr":"all ships with non-built-in fighter bays",', patched
        )

        diff = verify_semantic_and_nontarget_diff(
            rel_path='data/characters/skills/carrier_group.skill',
            base_text=stock,
            candidate_text=patched,
            stock_text=stock,
            targets=carrier,
        )
        self.assertEqual(diff['changed_fields'], ['scopeStr', 'scopeStr2'])
        self.assertEqual(diff['comment_line_count'], 2)

        restored = reverse_patch_file_text(
            patched_text=patched,
            stock_text=stock,
            rel_path='data/characters/skills/carrier_group.skill',
            targets=carrier,
        )
        self.assertEqual(restored, stock)

        idem, idem_recs, idem_changed = patch_file_text(
            base_text=patched,
            loc_text=loc,
            orig_text=stock,
            stock_text=stock,
            rel_path='data/characters/skills/carrier_group.skill',
            targets=carrier,
        )
        self.assertFalse(idem_changed)
        self.assertEqual(idem_recs, [])
        self.assertEqual(idem, patched)

    def test_venture_p_preserves_slots_comments_and_mapped_fields(self) -> None:
        vp_targets = targets_by_file(only_approved=True)[VENTURE_P_REL]
        stock = (
            '{\n'
            '\t"baseHullId":"venture",\n'
            '\t"skinHullId":"venture_p",\n'
            '\t"hullName":"Venture Mk.II",\n'
            '\t"hullDesignation":"Cruiser",\n'
            '\t"descriptionPrefix":"Pirate refit.",\n'
            '\t"tech":"Pirate",\n'
            '\t"removeWeaponSlots":["WS 008"], \t# ids\n'
            '\t"removeEngineSlots":[], \t\t\t# indices\n'
            '}\n'
        )
        base_overlay = (
            '{\n'
            '\t"baseHullId":"venture",\n'
            '\t"skinHullId":"venture_p",\n'
            '\t"hullName":"历险 Mk.II",\n'
            '\t"hullDesignation":"Cruiser",\n'
            '\t"descriptionPrefix":"海盗改装。",\n'
            '\t"tech":"海盗",\n'
            '\t"removeWeaponSlots":["WS 008"], \t# ids\n'
            '\t"removeEngineSlots":[], \t\t\t# indices\n'
            '}\n'
        )
        loc_bad = (
            '{\n'
            '\t"baseHullId":"venture",\n'
            '\t"skinHullId":"venture_p",\n'
            '\t"hullName":"历险 Mk.II",\n'
            '\t"hullDesignation":"巡洋舰",\n'
            '\t"descriptionPrefix":"海盗改装。",\n'
            '\t"tech":"海盗",\n'
            '}\n'
        )
        patched, recs, changed = patch_file_text(
            base_text=base_overlay,
            loc_text=loc_bad,
            orig_text=stock,
            stock_text=stock,
            rel_path=VENTURE_P_REL,
            targets=vp_targets,
        )
        self.assertTrue(changed)
        self.assertEqual(len(recs), 1)
        self.assertIn('"removeWeaponSlots":["WS 008"], \t# ids', patched)
        self.assertIn('"removeEngineSlots":[], \t\t\t# indices', patched)
        self.assertIn('"hullName":"历险 Mk.II"', patched)
        self.assertIn('"hullDesignation":"巡洋舰"', patched)

        verify_semantic_and_nontarget_diff(
            rel_path=VENTURE_P_REL,
            base_text=base_overlay,
            candidate_text=patched,
            stock_text=stock,
            targets=vp_targets,
        )

    def test_negative_rejects_held_neural_link_patch(self) -> None:
        held = held_targets()[0]
        stock = '{"id":"neural_link","scope":CUSTOM,"scopeStr":"ships with the Neural Interface hullmod"}'  # noqa: E501
        loc = '{"id":"neural_link","scope":CUSTOM,"scopeStr":"配备了 神经接口 船插的舰船"}'  # noqa: E501
        with self.assertRaisesRegex(ValueError, '未批准试写'):
            patch_file_text(
                base_text=stock,
                loc_text=loc,
                orig_text=stock,
                stock_text=stock,
                rel_path=held.rel_path,
                targets=[held],
            )

    def test_negative_rejects_venture_p_slot_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            for sub in ('stock', 'base', 'loc'):
                (tpath / sub / 'data/hulls/skins').mkdir(parents=True)
                (tpath / sub / 'data/characters/skills').mkdir(parents=True)

            vp_stock = '{"baseHullId":"venture","skinHullId":"venture_p","removeWeaponSlots":["WS 008"],"removeEngineSlots":[]}'  # noqa: E501
            vp_base_bad = '{"baseHullId":"venture","skinHullId":"venture_p"}'
            vp_loc_bad = '{"baseHullId":"venture","skinHullId":"venture_p"}'
            for sub, txt in (
                ('stock', vp_stock),
                ('base', vp_base_bad),
                ('loc', vp_loc_bad),
            ):
                (tpath / sub / VENTURE_P_REL).write_text(txt, encoding='utf-8')
            for rel in (
                'data/hulls/skins/cerberus_luddic_path.skin',
                'data/hulls/skins/hound_luddic_path.skin',
            ):
                (tpath / 'stock' / rel).write_text('{"parts/dmod":2}', encoding='utf-8')
                (tpath / 'base' / rel).write_text('{"parts/dmod":2}', encoding='utf-8')
            (tpath / 'stock/data/characters/skills/carrier_group.skill').write_text(
                '{"effectGroups":[{"effects":[{"script":"com.fs.starfarer.api.impl.campaign.skills.CarrierGroup$Level2"}]}]}',
                encoding='utf-8',
            )

            with self.assertRaisesRegex(ValueError, 'removeWeaponSlots'):
                verify_venture_p_and_rc9_structures(
                    stock_root=tpath / 'stock',
                    base_overlay_root=tpath / 'base',
                    loc_root=tpath / 'loc',
                )

    def test_negative_rejects_nontarget_field_or_comment_drift(self) -> None:
        vp_targets = targets_by_file(only_approved=True)[VENTURE_P_REL]
        stock = '{"hullName":"Venture Mk.II","hullDesignation":"Cruiser","removeWeaponSlots":["WS 008"]}'  # noqa: E501
        base = '{"hullName":"历险 Mk.II","hullDesignation":"Cruiser","removeWeaponSlots":["WS 008"]}'  # noqa: E501
        bad_cand = '{"hullName":"被篡改","hullDesignation":"巡洋舰","removeWeaponSlots":["WS 008"]}'  # noqa: E501
        with self.assertRaisesRegex(ValueError, '非目标字段发生变化'):
            verify_semantic_and_nontarget_diff(
                rel_path=VENTURE_P_REL,
                base_text=base,
                candidate_text=bad_cand,
                stock_text=stock,
                targets=vp_targets,
            )

    def test_negative_rejects_17847_ledger_overlap(self) -> None:
        verified, mapped_dicts, jar_keys = _dummy_main_ledger_inputs()
        check = verify_not_in_main_ledgers(
            verified_mapped=verified,
            mapped_dispositions=mapped_dicts,
            jar_disposition_keys=jar_keys,
        )
        self.assertEqual(check['target_overlap_count'], 0)

        bad_verified = [
            *verified,
            [
                'json',
                VENTURE_P_REL,
                f'{VENTURE_P_REL}$.hullDesignation',
                'verified_write',
            ],
        ]
        with self.assertRaisesRegex(ValueError, 'verified-mapped.json'):
            verify_not_in_main_ledgers(
                verified_mapped=bad_verified,
                mapped_dispositions=mapped_dicts,
                jar_disposition_keys=jar_keys,
            )

    def test_independent_ledger_zero_main_receipts(self) -> None:
        verified, mapped_dicts, jar_keys = _dummy_main_ledger_inputs()
        check = verify_not_in_main_ledgers(
            verified_mapped=verified,
            mapped_dispositions=mapped_dicts,
            jar_disposition_keys=jar_keys,
        )
        writes = {
            t.key: {'key': t.key, 'after': t.candidate_value}
            for t in approved_targets()
        }
        summary, entries = build_independent_ledger(
            write_records_by_key=writes, main_ledger_check=check
        )
        self.assertEqual(summary['total'], 19)
        self.assertEqual(summary['approved_isolated_write'], 18)
        self.assertEqual(summary['held_for_review'], 1)
        self.assertEqual(summary['main_ledger_receipts_added'], 0)
        self.assertTrue(all(e['main_ledger_17847'] is False for e in entries))

    def test_sealed_base_rejects_renames_and_byte_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layer = root / 'candidate'
            overlay = layer / 'overlay'
            overlay.mkdir(parents=True)
            path = overlay / 'one'
            path.write_bytes(b'one')
            (root / 'sealed.json').write_text(
                json.dumps(
                    {
                        'candidate/overlay/one': hashlib.sha256(b'one').hexdigest(),
                        'audit/summary.json': 'not-an-overlay',
                    }
                ),
                encoding='utf-8',
            )
            replay._verify_baseline(layer, replay._files_in(overlay))
            path.write_bytes(b'two')
            with self.assertRaisesRegex(ValueError, '文件与封签不符'):
                replay._verify_baseline(layer, replay._files_in(overlay))
            path.rename(overlay / 'two')
            with self.assertRaisesRegex(ValueError, '集合与封签不符'):
                replay._verify_baseline(layer, replay._files_in(overlay))

    def test_single_root_replaces_whole_files_and_preserves_unrelated_data(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stock, overlay = root / 'stock', root / 'overlay'
            for base in (stock, overlay):
                (base / 'data').mkdir(parents=True)
            (stock / 'data/other').write_bytes(b'keep')
            (stock / 'data/test.skill').write_bytes(b'{"effectGroups":[1]}')
            full = b'{"effectGroups":[1],"scopeStr":"display"}'
            (overlay / 'data/test.skill').write_bytes(full)
            result = replay._stage_single_root(stock, overlay, root / 'stage')
            self.assertEqual((result / 'data/test.skill').read_bytes(), full)
            self.assertEqual((result / 'data/other').read_bytes(), b'keep')
            with self.assertRaises(FileExistsError):
                replay._stage_single_root(stock, overlay, result)

    def test_review_is_one_empty_draft_outside_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            replay._write_review_draft(root)
            path = root / 'review/data/characters/skills/skills_combined.json'
            [row] = json.loads(path.read_text(encoding='utf-8'))
            [held] = held_targets()
            self.assertEqual(row['key'], held.key)
            self.assertEqual(row['original'], held.rc9_stock)
            self.assertEqual((row['translation'], row['stage']), ('', 0))
            self.assertFalse((root / 'overlay').exists())

    def test_variant_guard_rejects_gameplay_or_non_target_drift(self) -> None:
        base = {'variants': {str(i): {'hullId': 'other'} for i in range(724)}}
        cand = {'variants': dict(base['variants'])}
        cand['variants']['1'] = {'hullId': 'unexpected'}
        with self.assertRaisesRegex(ValueError, '原生装配结构'):
            replay._check_variants(base, cand)

    def test_validate_output_dir_boundaries(self) -> None:
        with self.assertRaisesRegex(ValueError, '不得位于仓库内'):
            replay._validate_output_dir(replay.ROOT / 'tmp_bad_out')
        existing = Path(os.environ['TEMP']).resolve()
        with self.assertRaises(FileExistsError):
            replay._validate_output_dir(existing)


if __name__ == '__main__':
    unittest.main()

from __future__ import annotations

import base64
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

PARA_TRANZ_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PARA_TRANZ_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from para_tranz.jar_loader import v3_catalog  # noqa: E402
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot  # noqa: E402

GROUP_ID = 'player-xp-bonus-max-mult'
# RC10 post-display: all 13 targets moved six instructions earlier than in
# RC9 post-display. Text pairs are stable originals/drafts, not release readback.
EXPECTED_GROUP_B: dict[str, tuple[int, str, str]] = {
    'starfarer_obf.jar#003077': (278, 'triples', '三倍'),
    'starfarer_obf.jar#003078': (284, 'quadruples', '四倍'),
    'starfarer_obf.jar#003079': (
        290,
        'After reaching the maximum level, bonus experience %s your experience '
        'gains instead.',
        '到达最高等级后，额外经验会将您的经验获得提高至原来的 %s 。',
    ),
    'starfarer_obf.jar#003080': (
        303,
        'After reaching the maximum level, bonus experience increases your '
        'experience gains by %s instead.',
        '到达最高等级后，额外经验会将您的经验获取量提高至 %s 。',
    ),
}
PENDING_A_KEYS = [
    'starfarer_obf.jar#003074',
    'starfarer_obf.jar#003075',
    'starfarer_obf.jar#003076',
]
PENDING_C_KEYS = [
    'starfarer_obf.jar#003081',
    'starfarer_obf.jar#003082',
    'starfarer_obf.jar#003083',
    'starfarer_obf.jar#003084',
    'starfarer_obf.jar#003085',
    'starfarer_obf.jar#003086',
]
REVIEWED_ALL_13 = sorted([*PENDING_A_KEYS, *EXPECTED_GROUP_B, *PENDING_C_KEYS])
PRESERVED_OO0O_KEYS = [
    'starfarer_obf.jar#003060',
    'starfarer_obf.jar#003061',
    'starfarer_obf.jar#003062',
    'starfarer_obf.jar#003063',
    'starfarer_obf.jar#003064',
    'starfarer_obf.jar#003065',
    'starfarer_obf.jar#003066',
    'starfarer_obf.jar#003067',
    'starfarer_obf.jar#003073',
]
PRESERVED_MTF8_KEYS = [
    'starfarer_obf.jar#000579',
    'starfarer_obf.jar#000580',
    'starfarer_obf.jar#000581',
    'starfarer_obf.jar#000582',
    'starfarer_obf.jar#000585',
    'starfarer_obf.jar#000587',
    'starfarer_obf.jar#000588',
    'starfarer_obf.jar#000589',
    'starfarer_obf.jar#000590',
    'starfarer_obf.jar#000592',
    'starfarer_obf.jar#000593',
    'starfarer_obf.jar#000594',
    'starfarer_obf.jar#000595',
]


def _read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open('r', encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle, delimiter='\t', quoting=csv.QUOTE_NONE))


def _read_manifest_rows(path: Path) -> dict[str, list[str]]:
    with path.open('r', encoding='utf-8', newline='') as handle:
        return {
            row[0]: row
            for row in csv.reader(handle, delimiter='\t', quoting=csv.QUOTE_NONE)
            if row
        }


class TestJarV3ObfPlayerXpBonusMaxMult(unittest.TestCase):
    def test_four_group_b_keys_present_sorted_and_aligned(self) -> None:
        stable_path = PARA_TRANZ_DIR / 'jar_v3' / 'stable' / 'starfarer_obf.jar.tsv'
        bindings_path = (
            PARA_TRANZ_DIR
            / 'jar_v3'
            / 'bindings'
            / '0.98.5a-RC10'
            / 'windows'
            / 'post-display'
            / 'starfarer_obf.jar.tsv'
        )
        groups_path = (
            PARA_TRANZ_DIR / 'jar_v3' / 'review_groups' / 'starfarer_obf.jar.tsv'
        )

        stable_rows = _read_tsv(stable_path)
        binding_rows = _read_tsv(bindings_path)
        group_rows = _read_tsv(groups_path)

        stable_keys = [row['key'] for row in stable_rows]
        binding_keys = [row['key'] for row in binding_rows]
        self.assertEqual(stable_keys, sorted(stable_keys))
        self.assertEqual(binding_keys, sorted(binding_keys))
        self.assertTrue(set(EXPECTED_GROUP_B).issubset(binding_keys))

        stable_by_key = {row['key']: row for row in stable_rows}
        binding_by_key = {row['key']: row for row in binding_rows}

        for key, (ordinal, orig, cand) in EXPECTED_GROUP_B.items():
            s_row = stable_by_key[key]
            b_row = binding_by_key[key]
            self.assertEqual(s_row['owner'], 'shadow/starfarer_obf/class_000327')
            self.assertEqual(s_row['method'], 'method_000559')
            self.assertEqual(s_row['descriptor'], '(Z)V')
            self.assertEqual(json.loads(s_row['original_json']), orig)
            self.assertEqual(json.loads(s_row['draft_json']), cand)
            self.assertEqual(b_row['owner'], 'shadow/starfarer_obf/class_000327')
            self.assertEqual(b_row['method'], 'method_000559')
            self.assertEqual(b_row['descriptor'], '(Z)V')
            self.assertEqual(int(b_row['ordinal']), ordinal)
            self.assertEqual(json.loads(b_row['expected_original_json']), orig)

        # The formerly pending groups now have formal bindings and review groups.
        for group, keys, ordinals in (
            ('bonus-xp-balance', PENDING_A_KEYS, (225, 229, 252)),
            ('max-level-bonus-xp', PENDING_C_KEYS, (341, 346, 351, 355, 357, 365)),
        ):
            self.assertEqual(
                [row['key'] for row in group_rows if row['group'] == group], keys
            )
            for key, ordinal in zip(keys, ordinals, strict=True):
                stable = stable_by_key[key]
                binding = binding_by_key[key]
                self.assertEqual(stable['owner'], 'shadow/starfarer_obf/class_000327')
                self.assertEqual(stable['method'], 'method_000559')
                self.assertEqual(stable['descriptor'], '(Z)V')
                self.assertEqual(
                    [binding['owner'], binding['method'], binding['descriptor']],
                    [stable['owner'], stable['method'], stable['descriptor']],
                )
                self.assertEqual(int(binding['ordinal']), ordinal)
                self.assertEqual(
                    binding['expected_original_json'], stable['original_json']
                )
                self.assertTrue(json.loads(stable['draft_json']))

        group_keys = [row['key'] for row in group_rows if row['group'] == GROUP_ID]
        self.assertEqual(group_keys, sorted(EXPECTED_GROUP_B))

    def test_preserves_oo0o_mtf8_pending_list_and_evidence_status(self) -> None:
        stable_path = PARA_TRANZ_DIR / 'jar_v3' / 'stable' / 'starfarer_obf.jar.tsv'
        stable_by_key = {row['key']: row for row in _read_tsv(stable_path)}

        for key in PRESERVED_OO0O_KEYS:
            row = stable_by_key[key]
            self.assertEqual(row['owner'], 'shadow/starfarer_obf/class_000327')
            self.assertEqual(row['method'], 'method_000559')
            self.assertTrue(json.loads(row['draft_json']))

        for key in PRESERVED_MTF8_KEYS:
            row = stable_by_key[key]
            self.assertEqual(row['owner'], 'shadow/starfarer_obf/class_000057')
            self.assertTrue(json.loads(row['draft_json']))

        # The pending index and evidence record a historical review snapshot.
        pending_path = REPO_ROOT / 'docs' / 'paratranz' / 'jar_v3_pending_locations.tsv'
        pending_keys = {row['key'] for row in _read_tsv(pending_path)}
        self.assertEqual(
            set(REVIEWED_ALL_13) & pending_keys, set(PENDING_A_KEYS + PENDING_C_KEYS)
        )

        evidence_path = (
            REPO_ROOT
            / 'docs'
            / 'paratranz'
            / 'jar_v3_obf_player_xp_bonus13_evidence.tsv'
        )
        evidence_rows = _read_tsv(evidence_path)
        self.assertEqual([row['key'] for row in evidence_rows], REVIEWED_ALL_13)
        for row in evidence_rows:
            if row['key'] in EXPECTED_GROUP_B:
                self.assertEqual(row['classification'], 'ordinary')
                old = json.loads(row['rc8_localized_json'])
                tested = EXPECTED_GROUP_B[row['key']][2]
                self.assertEqual(old.replace(' {%s}', ' %s '), tested)
                self.assertEqual(json.loads(row['candidate_or_projected_json']), tested)
            else:
                self.assertIn('pending_locations', row['pending_and_formal_status'])
                self.assertEqual(row['classification'], 'needs_display_asm')

    def test_v3_catalog_and_snapshot_roundtrip_and_negative_controls(self) -> None:
        stable_path = PARA_TRANZ_DIR / 'jar_v3' / 'stable' / 'starfarer_obf.jar.tsv'
        bindings_path = (
            PARA_TRANZ_DIR
            / 'jar_v3'
            / 'bindings'
            / '0.98.5a-RC10'
            / 'windows'
            / 'post-display'
            / 'starfarer_obf.jar.tsv'
        )
        groups_path = (
            PARA_TRANZ_DIR / 'jar_v3' / 'review_groups' / 'starfarer_obf.jar.tsv'
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / 'manifest.tsv'
            snapshot_path = tmp_path / 'snapshot.json'
            imported_path = tmp_path / 'imported.tsv'

            v3_catalog.merge_manifest(stable_path, bindings_path, manifest_path)
            manifest_rows = _read_manifest_rows(manifest_path)
            self.assertEqual(
                base64.b64decode(manifest_rows['starfarer_obf.jar#003077'][6]).decode(
                    'utf-8'
                ),
                '三倍',
            )

            v3_snapshot.export_snapshot(
                manifest_path,
                snapshot_path,
                reference_version='0.98.5a-RC10',
                include_drafts=True,
            )
            snapshot_items = json.loads(snapshot_path.read_text(encoding='utf-8'))
            self.assertEqual(
                v3_snapshot.import_snapshot(
                    manifest_path,
                    snapshot_path,
                    tmp_path / 'stage0.tsv',
                    review_groups=groups_path,
                ),
                0,
            )

            for item in snapshot_items:
                if item['key'] in EXPECTED_GROUP_B:
                    item['stage'] = 1
            reviewed_path = tmp_path / 'reviewed.json'
            reviewed_path.write_text(
                json.dumps(snapshot_items, ensure_ascii=False), encoding='utf-8'
            )

            imported = v3_snapshot.import_snapshot(
                manifest_path,
                reviewed_path,
                imported_path,
                review_groups=groups_path,
            )
            self.assertEqual(imported, 4)
            imported_rows = _read_manifest_rows(imported_path)
            for key, (ordinal, orig, cand) in EXPECTED_GROUP_B.items():
                cols = imported_rows[key]
                self.assertEqual(int(cols[4]), ordinal)
                self.assertEqual(base64.b64decode(cols[5]).decode('utf-8'), orig)
                self.assertEqual(base64.b64decode(cols[6]).decode('utf-8'), cand)

            # Negative 1: missing any single member of player-xp-bonus-max-mult
            for missing_key in EXPECTED_GROUP_B:
                bad_partial = json.loads(json.dumps(snapshot_items))
                for item in bad_partial:
                    if item['key'] == missing_key:
                        item['stage'] = 0
                bad_partial_path = tmp_path / f'bad_partial_{missing_key[-6:]}.json'
                bad_partial_path.write_text(
                    json.dumps(bad_partial, ensure_ascii=False), encoding='utf-8'
                )
                with self.assertRaisesRegex(ValueError, GROUP_ID):
                    v3_snapshot.import_snapshot(
                        manifest_path,
                        bad_partial_path,
                        tmp_path / f'bad_partial_{missing_key[-6:]}.tsv',
                        review_groups=groups_path,
                    )

            # Negative 2: literal {%s} braces rejected
            bad_braces = json.loads(json.dumps(snapshot_items))
            for item in bad_braces:
                if item['key'] == 'starfarer_obf.jar#003079':
                    item['translation'] = (
                        '到达最高等级后，额外经验会将您的经验获得提高至原来的 {%s} 。'
                    )
            bad_braces_path = tmp_path / 'bad_braces.json'
            bad_braces_path.write_text(
                json.dumps(bad_braces, ensure_ascii=False), encoding='utf-8'
            )
            with self.assertRaises(ValueError):
                v3_snapshot.import_snapshot(
                    manifest_path,
                    bad_braces_path,
                    tmp_path / 'bad_braces.tsv',
                    review_groups=groups_path,
                )

            # Negative 3: placeholder specifier drift (%d instead of %s) rejected
            bad_spec = json.loads(json.dumps(snapshot_items))
            for item in bad_spec:
                if item['key'] == 'starfarer_obf.jar#003080':
                    item['translation'] = (
                        '到达最高等级后，额外经验会将您的经验获取量提高至 %d 。'
                    )
            bad_spec_path = tmp_path / 'bad_spec.json'
            bad_spec_path.write_text(
                json.dumps(bad_spec, ensure_ascii=False), encoding='utf-8'
            )
            with self.assertRaises(ValueError):
                v3_snapshot.import_snapshot(
                    manifest_path,
                    bad_spec_path,
                    tmp_path / 'bad_spec.tsv',
                    review_groups=groups_path,
                )


if __name__ == '__main__':
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot

ROOT = Path(__file__).resolve().parents[2]
TINY_API = (
    ROOT
    / 'jar_pre_processing/mappings/0.98.5a-RC9/windows/display/starfarer.api.jar.tiny'
)
STABLE_API = ROOT / 'para_tranz/jar_v3/stable/starfarer.api.jar.tsv'
POST_DISPLAY_API = (
    ROOT
    / 'para_tranz/jar_v3/bindings/0.98.5a-RC9'
    / 'windows/post-display/starfarer.api.jar.tsv'
)
LITERAL_PERCENT_API = (
    ROOT
    / 'para_tranz/jar_v3/bindings/0.98.5a-RC9'
    / 'windows/post-display/starfarer.api.jar.literal-percent.tsv'
)
REVIEW_GROUPS_API = ROOT / 'para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv'
PENDING = ROOT / 'docs/paratranz/jar_v3_pending_locations.tsv'

OWNER = 'shadow/starfarer_api/class_000053'
METHOD = 'method_000088'
DESCRIPTOR = '(Ljava/lang/String;Ljava/lang/Object;Ljava/util/Map;)Ljava/util/Map;'

TARGET_SITES = {
    'starfarer.api.jar#000492': ('brother', '兄弟', 851),
    'starfarer.api.jar#000495': ('Sir', '先生', 866),
    'starfarer.api.jar#000506': ('sister', '姐妹', 922),
    'starfarer.api.jar#000509': ("Ma'am", '女士', 937),
}
PAIR_GROUPS = {
    'corerule-active-brother-or-sister': (
        'starfarer.api.jar#000492',
        'starfarer.api.jar#000506',
    ),
    'corerule-active-sir-or-madam': (
        'starfarer.api.jar#000495',
        'starfarer.api.jar#000509',
    ),
}
REMAINING_51_KEYS = {f'starfarer.api.jar#{idx:06d}' for idx in range(455, 510)} - set(
    TARGET_SITES
)


class JarV3CoreRulePersonHonorific4Test(unittest.TestCase):
    def test_tiny_catalog_bindings_review_groups_pending_and_snapshot(self) -> None:
        tiny_lines = TINY_API.read_text(encoding='utf-8').splitlines()
        cls_idx = tiny_lines.index(
            'c\tcom/fs/starfarer/api/impl/campaign/CoreRuleTokenReplacementGeneratorImpl\t'
            f'{OWNER}'
        )
        self.assertEqual(
            tiny_lines[cls_idx + 1],
            f'\tm\t{DESCRIPTOR}\tgetTokenReplacements\t{METHOD}',
        )

        stable_rows = {
            cols[0]: cols
            for line in STABLE_API.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
        }
        binding_rows = {
            cols[0]: cols
            for line in POST_DISPLAY_API.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
        }
        for key, (original, translation, ordinal) in TARGET_SITES.items():
            s_row = stable_rows[key]
            b_row = binding_rows[key]
            self.assertEqual(s_row[1:4], [OWNER, METHOD, DESCRIPTOR])
            self.assertEqual(json.loads(s_row[4]), original)
            self.assertEqual(json.loads(s_row[5]), translation)
            self.assertFalse(translation.startswith('$'))
            self.assertEqual(b_row[1:4], s_row[1:4])
            self.assertEqual(int(b_row[4]), ordinal)
            self.assertEqual(json.loads(b_row[5]), original)

        # Remaining 51 keys in class_000053/method_000088 must NOT be promoted.
        self.assertTrue(REMAINING_51_KEYS.isdisjoint(stable_rows))
        self.assertTrue(REMAINING_51_KEYS.isdisjoint(binding_rows))

        group_map: dict[str, list[str]] = {}
        for line in REVIEW_GROUPS_API.read_text(encoding='utf-8').splitlines()[1:]:
            group_id, key = line.split('\t')
            group_map.setdefault(group_id, []).append(key)
        for group_id, members in PAIR_GROUPS.items():
            self.assertEqual(group_map[group_id], sorted(members))

        pending_rows = [
            line.split('\t')
            for line in PENDING.read_text(encoding='utf-8').splitlines()[1:]
        ]
        pending_keys = {cols[0] for cols in pending_rows}
        self.assertTrue(pending_keys.isdisjoint(TARGET_SITES))
        self.assertTrue(REMAINING_51_KEYS.issubset(pending_keys))
        self.assertEqual(len(pending_rows), 662)
        self.assertEqual(
            sum(1 for cols in pending_rows if cols[0].startswith('starfarer.api.jar#')),
            321,
        )
        self.assertEqual(
            sum(1 for cols in pending_rows if cols[0].startswith('starfarer_obf.jar#')),
            341,
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            manifest = tmp_dir / 'starfarer.api.jar.tsv'
            draft = tmp_dir / 'starfarer.api.jar.draft.json'
            reviewed = tmp_dir / 'starfarer.api.jar.reviewed.json'
            writes = tmp_dir / 'starfarer.api.jar.writes.tsv'

            count = merge_manifest(STABLE_API, POST_DISPLAY_API, manifest)
            self.assertEqual(count, 7096)
            export_snapshot(
                manifest,
                draft,
                reference_version='0.98.5a-RC9',
                include_drafts=True,
            )
            self.assertEqual(
                import_snapshot(
                    manifest,
                    draft,
                    writes,
                    literal_percent_sites=LITERAL_PERCENT_API,
                    review_groups=REVIEW_GROUPS_API,
                ),
                0,
            )

            base_rows = json.loads(draft.read_text(encoding='utf-8'))

            # Each paired atomic group can be enabled independently (2 writes each).
            for group_id, members in PAIR_GROUPS.items():
                pair_rows = [dict(row) for row in base_rows]
                for row in pair_rows:
                    if row['key'] in members:
                        row['stage'] = 3
                reviewed.write_text(
                    json.dumps(pair_rows, ensure_ascii=False), encoding='utf-8'
                )
                self.assertEqual(
                    import_snapshot(
                        manifest,
                        reviewed,
                        writes,
                        literal_percent_sites=LITERAL_PERCENT_API,
                        review_groups=REVIEW_GROUPS_API,
                    ),
                    2,
                )

                for missing_key in members:
                    partial = [dict(row) for row in pair_rows]
                    for row in partial:
                        if row['key'] == missing_key:
                            row['stage'] = 0
                    partial_path = tmp_dir / f'partial-{missing_key[-6:]}.json'
                    partial_path.write_text(
                        json.dumps(partial, ensure_ascii=False), encoding='utf-8'
                    )
                    with self.assertRaisesRegex(ValueError, group_id):
                        import_snapshot(
                            manifest,
                            partial_path,
                            tmp_dir / 'partial.writes.tsv',
                            literal_percent_sites=LITERAL_PERCENT_API,
                            review_groups=REVIEW_GROUPS_API,
                        )

            # All four M1a keys enabled together.
            all4 = [dict(row) for row in base_rows]
            for row in all4:
                if row['key'] in TARGET_SITES:
                    row['stage'] = 3
            reviewed.write_text(json.dumps(all4, ensure_ascii=False), encoding='utf-8')
            self.assertEqual(
                import_snapshot(
                    manifest,
                    reviewed,
                    writes,
                    literal_percent_sites=LITERAL_PERCENT_API,
                    review_groups=REVIEW_GROUPS_API,
                ),
                4,
            )

            # Duplicate ordinal negative control
            # (colliding #000492 onto #000495 ordinal 866).
            bad_bindings = tmp_dir / 'bad_bindings.tsv'
            b_lines = POST_DISPLAY_API.read_text(encoding='utf-8').splitlines()
            bad_lines = [
                line.replace('\t851\t', '\t866\t')
                if line.startswith('starfarer.api.jar#000492\t')
                else line
                for line in b_lines
            ]
            bad_bindings.write_text('\n'.join(bad_lines) + '\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate use site'):
                merge_manifest(STABLE_API, bad_bindings, tmp_dir / 'bad_manifest.tsv')


if __name__ == '__main__':
    unittest.main()

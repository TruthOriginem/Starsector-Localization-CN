import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot

ROOT = Path(__file__).resolve().parents[2]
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

GROUP_ID = 'commodity-bar-show-total'

TARGET_ENTRIES = {
    'starfarer.api.jar#002265': (
        "Your fleet's fuel tanks can hold an additional %s units of fuel.",
        '你的舰队还能储存 %s 单位的燃料。',
        47,
    ),
    'starfarer.api.jar#002267': (
        "Your fleet's crew quarters can accommodate an additional %s personnel.",
        '你的舰队船员宿舍还能容纳 %s 名船员。',
        76,
    ),
    'starfarer.api.jar#002269': (
        "Your fleet's holds can accommodate an additional %s units of cargo.",
        '你的舰队还能储存 %s 单位的货物。',
        103,
    ),
    'starfarer.api.jar#002271': (
        'The total price is %s. You have %s available.',
        '总价为 %s 。你有 %s 可用。',
        145,
    ),
}

ADJACENT_UNCHANGED = {
    'starfarer.api.jar#002254': (
        "You don't have enough credits.",
        '没有足够的星币。',
        0,
        'method_000578',
        '()Ljava/lang/String;',
    ),
    'starfarer.api.jar#002266': (
        "Your fleet's fuel tanks are currently full.",
        '你的舰队油罐已经满了。',
        57,
        'method_000584',
        '()V',
    ),
    'starfarer.api.jar#002268': (
        "Your fleet's crew berths are currently full.",
        '你的舰队船员宿舍已经满了。',
        86,
        'method_000584',
        '()V',
    ),
    'starfarer.api.jar#002270': (
        "Your fleet's cargo holds are currently full.",
        '你的舰队货舱已经满了。',
        113,
        'method_000584',
        '()V',
    ),
}


class JarV3CommodityShowTotalTest(unittest.TestCase):
    def test_catalog_bindings_group_and_snapshot_guards(self) -> None:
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

        for key, (original, translation, ordinal) in TARGET_ENTRIES.items():
            s_row = stable_rows[key]
            b_row = binding_rows[key]
            self.assertEqual(
                s_row[1:4],
                ['shadow/starfarer_api/class_000229', 'method_000584', '()V'],
            )
            self.assertEqual(json.loads(s_row[4]), original)
            self.assertEqual(json.loads(s_row[5]), translation)
            self.assertEqual(b_row[1:4], s_row[1:4])
            self.assertEqual(int(b_row[4]), ordinal)
            self.assertEqual(json.loads(b_row[5]), original)

        # #002271 keeps a single ASCII space between first %s and '。'.
        t_2271 = json.loads(stable_rows['starfarer.api.jar#002271'][5])
        first_slot = t_2271.index('%s')
        self.assertTrue(t_2271.startswith('%s 。', first_slot))

        for key, (
            original,
            translation,
            ordinal,
            method,
            desc,
        ) in ADJACENT_UNCHANGED.items():
            s_row = stable_rows[key]
            b_row = binding_rows[key]
            self.assertEqual(
                s_row[1:4], ['shadow/starfarer_api/class_000229', method, desc]
            )
            self.assertEqual(json.loads(s_row[4]), original)
            self.assertEqual(json.loads(s_row[5]), translation)
            self.assertEqual(int(b_row[4]), ordinal)

        group_members = [
            cols[1]
            for line in REVIEW_GROUPS_API.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
            if cols[0] == GROUP_ID
        ]
        self.assertEqual(group_members, sorted(TARGET_ENTRIES))

        pending_rows = [
            line.split('\t')
            for line in PENDING.read_text(encoding='utf-8').splitlines()[1:]
        ]
        pending_keys = {cols[0] for cols in pending_rows}
        self.assertTrue(pending_keys.isdisjoint(TARGET_ENTRIES))
        self.assertEqual(len(pending_rows), 684)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            manifest = tmp_dir / 'starfarer.api.jar.tsv'
            draft = tmp_dir / 'starfarer.api.jar.draft.json'
            reviewed = tmp_dir / 'starfarer.api.jar.reviewed.json'
            writes = tmp_dir / 'starfarer.api.jar.writes.tsv'

            count = merge_manifest(STABLE_API, POST_DISPLAY_API, manifest)
            self.assertEqual(count, len(binding_rows))
            export_snapshot(
                manifest, draft, reference_version='0.98.5a-RC9', include_drafts=True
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

            rows = json.loads(draft.read_text(encoding='utf-8'))
            for row in rows:
                if row['key'] in TARGET_ENTRIES:
                    row['stage'] = 3
            reviewed.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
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

            # Removing any single member must fail group validation.
            for missing_key in sorted(TARGET_ENTRIES):
                partial = [dict(row) for row in rows]
                for row in partial:
                    if row['key'] == missing_key:
                        row['stage'] = 0
                partial_path = tmp_dir / f'partial-{missing_key[-6:]}.json'
                partial_path.write_text(
                    json.dumps(partial, ensure_ascii=False), encoding='utf-8'
                )
                with self.assertRaisesRegex(ValueError, GROUP_ID):
                    import_snapshot(
                        manifest,
                        partial_path,
                        tmp_dir / 'partial.writes.tsv',
                        literal_percent_sites=LITERAL_PERCENT_API,
                        review_groups=REVIEW_GROUPS_API,
                    )

            # Invalid formats (control braces or wrong placeholders) must fail.
            bad_cases = [
                (
                    'starfarer.api.jar#002265',
                    '你的舰队还能储存 {%s} 单位的燃料。',
                    'unsupported control marker',
                ),
                (
                    'starfarer.api.jar#002271',
                    '总价为 {%s} 。你有 {%s} 可用。',
                    'unsupported control marker',
                ),
                (
                    'starfarer.api.jar#002271',
                    '总价为 %s 。你有 %d 可用。',
                    'ordered percent placeholders differ',
                ),
                (
                    'starfarer.api.jar#002267',
                    '你的舰队船员宿舍还能容纳 %d 名船员。',
                    'ordered percent placeholders differ',
                ),
            ]
            for bad_key, bad_tr, err in bad_cases:
                bad_rows = [dict(row) for row in rows]
                for row in bad_rows:
                    if row['key'] == bad_key:
                        row['translation'] = bad_tr
                bad_path = tmp_dir / f'bad-{bad_key[-6:]}.json'
                bad_path.write_text(
                    json.dumps(bad_rows, ensure_ascii=False), encoding='utf-8'
                )
                with self.assertRaisesRegex(ValueError, err):
                    import_snapshot(
                        manifest,
                        bad_path,
                        tmp_dir / 'bad.writes.tsv',
                        literal_percent_sites=LITERAL_PERCENT_API,
                        review_groups=REVIEW_GROUPS_API,
                    )


if __name__ == '__main__':
    unittest.main()

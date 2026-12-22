import base64
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot

ROOT = Path(__file__).resolve().parents[2]
TINY_API = (
    ROOT
    / 'jar_pre_processing/mappings/0.98.5a-RC10/windows/display/starfarer.api.jar.tiny'
)
STABLE_API = ROOT / 'para_tranz/jar_v3/stable/starfarer.api.jar.tsv'
POST_DISPLAY_API = (
    ROOT
    / 'para_tranz/jar_v3/bindings/0.98.5a-RC10'
    / 'windows/post-display/starfarer.api.jar.tsv'
)
LITERAL_PERCENT_API = (
    ROOT
    / 'para_tranz/jar_v3/bindings/0.98.5a-RC10'
    / 'windows/post-display/starfarer.api.jar.literal-percent.tsv'
)
REVIEW_GROUPS_API = ROOT / 'para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv'
PENDING = ROOT / 'docs/paratranz/jar_v3_pending_locations.tsv'

NEW_TARGET_KEY = 'starfarer.api.jar#007472'
TARGET_SITES = {
    'starfarer.api.jar#001996': (' Commission', ' 雇佣协议', 8),
    'starfarer.api.jar#001997': (' - Annulled', ' - 已废除', 30),
    'starfarer.api.jar#001998': (' - Annulled', ' - 已废除', 39),
    'starfarer.api.jar#001999': (' - Resigned', ' - 已解除', 48),
    'starfarer.api.jar#002000': (' - Accepted', ' - 已接受', 64),
    NEW_TARGET_KEY: (' - Annulled', ' - 已废除', 80),
}
GROUP_ID = 'faction-commission-name'


class JarV3FactionCommissionTest(unittest.TestCase):
    def test_tiny_catalog_bindings_review_group_and_snapshot_roundtrip(self) -> None:
        tiny_lines = TINY_API.read_text(encoding='utf-8').splitlines()
        fci_idx = tiny_lines.index(
            'c\tcom/fs/starfarer/api/impl/campaign/intel/FactionCommissionIntel\tshadow/starfarer_api/class_000212'
        )
        self.assertIn(
            '\tm\t()Ljava/lang/String;\tgetName\tmethod_000500',
            tiny_lines[fci_idx + 1 : fci_idx + 6],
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
            self.assertEqual(
                s_row[1:4],
                [
                    'shadow/starfarer_api/class_000212',
                    'method_000500',
                    '()Ljava/lang/String;',
                ],
            )
            self.assertEqual(json.loads(s_row[4]), original)
            expected_draft = '' if key == NEW_TARGET_KEY else translation
            self.assertEqual(json.loads(s_row[5]), expected_draft)
            self.assertTrue(translation.startswith(' '))
            self.assertEqual(b_row[1:4], s_row[1:4])
            self.assertEqual(int(b_row[4]), ordinal)
            self.assertEqual(json.loads(b_row[5]), original)

        # Preserve #002002 monthly report site unchanged.
        self.assertEqual(
            stable_rows['starfarer.api.jar#002002'][1:6],
            [
                'shadow/starfarer_api/class_000212',
                'method_000501',
                '(I)V',
                '" Commission"',
                '" 雇佣协议"',
            ],
        )
        self.assertEqual(
            int(binding_rows['starfarer.api.jar#002002'][4]),
            70,
        )

        # Verify #007472 replaced temporary #900xxx keys in catalog and bindings.
        self.assertEqual(
            [k for k in stable_rows if k.startswith('starfarer.api.jar#900')],
            [],
        )
        self.assertEqual(
            [k for k in binding_rows if k.startswith('starfarer.api.jar#900')],
            [],
        )
        self.assertIn(NEW_TARGET_KEY, stable_rows)
        self.assertIn(NEW_TARGET_KEY, binding_rows)

        group_members = [
            cols[1]
            for line in REVIEW_GROUPS_API.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
            if cols[0] == GROUP_ID
        ]
        self.assertEqual(group_members, sorted(TARGET_SITES))

        pending_keys = {
            line.split('\t', 1)[0]
            for line in PENDING.read_text(encoding='utf-8').splitlines()[1:]
        }
        self.assertTrue(pending_keys.isdisjoint(TARGET_SITES))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            manifest = tmp_dir / 'starfarer.api.jar.tsv'
            draft = tmp_dir / 'starfarer.api.jar.draft.json'
            reviewed = tmp_dir / 'starfarer.api.jar.reviewed.json'
            writes = tmp_dir / 'starfarer.api.jar.writes.tsv'

            count = merge_manifest(STABLE_API, POST_DISPLAY_API, manifest)
            self.assertEqual(count, len(binding_rows))
            export_snapshot(
                manifest,
                draft,
                reference_version='0.98.5a-RC10',
                include_drafts=False,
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
            self.assertEqual(writes.read_text(encoding='utf-8'), '')

            rows = json.loads(draft.read_text(encoding='utf-8'))
            for row in rows:
                if row['key'] in TARGET_SITES:
                    row['translation'] = TARGET_SITES[row['key']][1]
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
                6,
            )
            saved_writes = writes.read_bytes()
            decoded_writes = {
                cols[0]: (
                    int(cols[4]),
                    base64.b64decode(cols[5]).decode('utf-8'),
                    base64.b64decode(cols[6]).decode('utf-8'),
                )
                for line in saved_writes.decode('utf-8').splitlines()
                for cols in [line.split('\t')]
            }
            self.assertEqual(
                decoded_writes,
                {
                    key: (ordinal, original, translation)
                    for key, (original, translation, ordinal) in TARGET_SITES.items()
                },
            )

            for missing_key in sorted(TARGET_SITES):
                partial = [dict(row) for row in rows]
                for row in partial:
                    if row['key'] == missing_key:
                        row['translation'] = ''
                        row['stage'] = 0
                partial_path = tmp_dir / f'partial-{missing_key[-6:]}.json'
                partial_path.write_text(
                    json.dumps(partial, ensure_ascii=False), encoding='utf-8'
                )
                with self.assertRaisesRegex(ValueError, GROUP_ID):
                    import_snapshot(
                        manifest,
                        partial_path,
                        writes,
                        literal_percent_sites=LITERAL_PERCENT_API,
                        review_groups=REVIEW_GROUPS_API,
                    )
                self.assertEqual(writes.read_bytes(), saved_writes)

            # CP mis-anchor negative control: duplicate ordinal in bindings
            # must be rejected by merge_manifest.
            bad_bindings = tmp_dir / 'bad_bindings.tsv'
            b_lines = POST_DISPLAY_API.read_text(encoding='utf-8').splitlines()
            bad_lines = [
                line.replace('\t80\t', '\t30\t')
                if line.startswith(f'{NEW_TARGET_KEY}\t')
                else line
                for line in b_lines
            ]
            bad_bindings.write_text('\n'.join(bad_lines) + '\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate use site'):
                merge_manifest(STABLE_API, bad_bindings, tmp_dir / 'bad_manifest.tsv')


if __name__ == '__main__':
    unittest.main()

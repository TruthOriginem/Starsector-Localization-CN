import base64
import json
import tempfile
import unittest
from itertools import takewhile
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
REPORT_INTEL_HOLDS = ROOT / 'docs/paratranz/jar_v3_api_report_intel_holds.tsv'

TARGET_TRANSLATIONS = {
    'starfarer.api.jar#000517': ('Monthly income: ', '每月收益： ', 248),
    'starfarer.api.jar#000518': ('Monthly expenses: ', '每月支出： ', 260),
}
GROUP_ID = 'core-month-end-intel'


class JarV3CoreMonthEndTest(unittest.TestCase):
    def test_tiny_catalog_bindings_review_group_and_snapshot_roundtrip(self) -> None:
        tiny_lines = TINY_API.read_text(encoding='utf-8').splitlines()
        core_idx = tiny_lines.index(
            'c\tcom/fs/starfarer/api/impl/campaign/CoreScript\tshadow/starfarer_api/class_000054'
        )
        core_methods = list(
            takewhile(
                lambda line: not line.startswith('c\t'), tiny_lines[core_idx + 1 :]
            )
        )
        self.assertIn(
            '\tm\t()V\treportEconomyMonthEnd\tmethod_000091',
            core_methods,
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
        for key, (original, translation, ordinal) in TARGET_TRANSLATIONS.items():
            s_row = stable_rows[key]
            b_row = binding_rows[key]
            self.assertEqual(
                s_row[1:4],
                ['shadow/starfarer_api/class_000054', 'method_000091', '()V'],
            )
            self.assertEqual(json.loads(s_row[4]), original)
            self.assertEqual(json.loads(s_row[5]), translation)
            self.assertTrue(
                translation.endswith(' ') and not translation.endswith('  ')
            )
            self.assertEqual(b_row[1:4], s_row[1:4])
            self.assertEqual(int(b_row[4]), ordinal)
            self.assertEqual(json.loads(b_row[5]), original)

        group_members = [
            cols[1]
            for line in REVIEW_GROUPS_API.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
            if cols[0] == GROUP_ID
        ]
        self.assertEqual(group_members, sorted(TARGET_TRANSLATIONS))

        pending_keys = {
            line.split('\t', 1)[0]
            for line in PENDING.read_text(encoding='utf-8').splitlines()[1:]
        }
        self.assertTrue(pending_keys.isdisjoint(TARGET_TRANSLATIONS))

        hold_keys = {
            line.split('\t', 1)[0]
            for line in REPORT_INTEL_HOLDS.read_text(encoding='utf-8').splitlines()[1:]
        }
        self.assertEqual(len(hold_keys), 11)
        self.assertIn('starfarer.api.jar#000510', hold_keys)
        self.assertTrue(hold_keys.isdisjoint(TARGET_TRANSLATIONS))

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
                if row['key'] in TARGET_TRANSLATIONS:
                    row['translation'] = TARGET_TRANSLATIONS[row['key']][1]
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
                2,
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
                    for key, (
                        original,
                        translation,
                        ordinal,
                    ) in TARGET_TRANSLATIONS.items()
                },
            )

            for missing_key in sorted(TARGET_TRANSLATIONS):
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

            # Duplicate ordinal in bindings must be rejected by merge_manifest.
            bad_bindings = tmp_dir / 'bad_bindings.tsv'
            b_lines = POST_DISPLAY_API.read_text(encoding='utf-8').splitlines()
            bad_lines = [
                line.replace('\t248\t', '\t260\t')
                if line.startswith('starfarer.api.jar#000517\t')
                else line
                for line in b_lines
            ]
            bad_bindings.write_text('\n'.join(bad_lines) + '\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate use site'):
                merge_manifest(STABLE_API, bad_bindings, tmp_dir / 'bad_manifest.tsv')


if __name__ == '__main__':
    unittest.main()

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

# RC10 post-display: the eight targets from #000587 moved three instructions
# earlier than in RC9 post-display. Text pairs are stable originals/drafts.
EXPECTED_TARGETS: dict[str, tuple[int, str, str]] = {
    'starfarer_obf.jar#000579': (53, 'in the ', ' '),
    'starfarer_obf.jar#000580': (67, 'in hyperspace', ' 超空间内'),
    'starfarer_obf.jar#000581': (
        79,
        ' is a size %s %s colony located ',
        '是一个规模为 %s 的 %s 殖民地，位于',
    ),
    'starfarer_obf.jar#000582': (
        83,
        '. Its current stability is %s.',
        '。其目前的稳定性为 %s 。',
    ),
    'starfarer_obf.jar#000585': (312, 'Available: %s', '库存量： %s'),
    'starfarer_obf.jar#000587': (530, 'Maximum demand: %s', '最大需求量： %s'),
    'starfarer_obf.jar#000588': (
        656,
        'Excess stockpiles: %s units.',
        '库存过剩： %s 单位。',
    ),
    'starfarer_obf.jar#000589': (
        674,
        'Local deficit: %s units.',
        '库存缺口： %s 单位。',
    ),
    'starfarer_obf.jar#000590': (
        689,
        'Can be bought for %s and sold for %s per unit, '
        'assuming a batch of %s units traded.',
        '能以 %s 的价格买进，或以 %s 的价格卖出，按每批交易 %s 单位计算。',
    ),
    'starfarer_obf.jar#000592': (738, 'Accessibility: %s', '流通性： %s'),
    'starfarer_obf.jar#000593': (
        790,
        'Same-faction imports and exports limited to %s units',
        '势力内部的进出口量被限制为 %s 单位',
    ),
    'starfarer_obf.jar#000594': (
        814,
        'Other imports and exports limited to %s units',
        '其他方向的进出口量被限制为 %s 单位',
    ),
    'starfarer_obf.jar#000595': (
        847,
        'Market share of exports multiplied by %s',
        '出口市场份额乘以 %s',
    ),
}
GROUP_KEYS = [
    'starfarer_obf.jar#000579',
    'starfarer_obf.jar#000580',
    'starfarer_obf.jar#000581',
    'starfarer_obf.jar#000582',
]
NEIGHBOR_KEYS = [
    'starfarer_obf.jar#000583',
    'starfarer_obf.jar#000584',
    'starfarer_obf.jar#000586',
    'starfarer_obf.jar#000591',
    'starfarer_obf.jar#000596',
]
DOLLAR7_KEYS = [
    'starfarer_obf.jar#000575',
    'starfarer_obf.jar#000576',
    'starfarer_obf.jar#000577',
    'starfarer_obf.jar#000578',
]
HELD_OBF_SCORE_KEYS = [
    'starfarer_obf.jar#002579',
    'starfarer_obf.jar#002604',
    'starfarer_obf.jar#004010',
]


def _read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open('r', encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle, delimiter='\t', quoting=csv.QUOTE_NONE))


def _read_csv_tsv(path: Path) -> list[dict[str, str]]:
    with path.open('r', encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle, delimiter='\t'))


def _read_manifest_rows(path: Path) -> dict[str, list[str]]:
    with path.open('r', encoding='utf-8', newline='') as handle:
        return {
            row[0]: row
            for row in csv.reader(handle, delimiter='\t', quoting=csv.QUOTE_NONE)
            if row
        }


class TestJarV3ObfMarketTooltipFactory8(unittest.TestCase):
    def test_thirteen_target_keys_present_sorted_and_aligned(self) -> None:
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
        self.assertTrue(set(EXPECTED_TARGETS).issubset(binding_keys))

        stable_by_key = {row['key']: row for row in stable_rows}
        binding_by_key = {row['key']: row for row in binding_rows}

        for key, (ordinal, orig, cand) in EXPECTED_TARGETS.items():
            s_row = stable_by_key[key]
            b_row = binding_by_key[key]
            self.assertEqual(s_row['owner'], 'shadow/starfarer_obf/class_000057')
            self.assertEqual(s_row['method'], 'method_000126')
            self.assertEqual(s_row['descriptor'], '(Z)V')
            self.assertEqual(json.loads(s_row['original_json']), orig)
            self.assertEqual(json.loads(s_row['draft_json']), cand)
            self.assertEqual(b_row['owner'], 'shadow/starfarer_obf/class_000057')
            self.assertEqual(b_row['method'], 'method_000126')
            self.assertEqual(b_row['descriptor'], '(Z)V')
            self.assertEqual(int(b_row['ordinal']), ordinal)
            self.assertEqual(json.loads(b_row['expected_original_json']), orig)

        header_group_keys = [
            row['key'] for row in group_rows if row['group'] == 'colony-header-location'
        ]
        self.assertEqual(header_group_keys, GROUP_KEYS)

    def test_preserves_neighbors_dollar7_score_holds_and_evidence_status(self) -> None:
        stable_path = PARA_TRANZ_DIR / 'jar_v3' / 'stable' / 'starfarer_obf.jar.tsv'
        stable_by_key = {row['key']: row for row in _read_tsv(stable_path)}

        for key in NEIGHBOR_KEYS:
            row = stable_by_key[key]
            self.assertEqual(row['owner'], 'shadow/starfarer_obf/class_000057')
            self.assertEqual(row['method'], 'method_000126')
            self.assertTrue(json.loads(row['draft_json']))

        for key in DOLLAR7_KEYS:
            row = stable_by_key[key]
            self.assertEqual(row['owner'], 'shadow/starfarer_obf/class_000056')
            self.assertTrue(json.loads(row['draft_json']))

        for key in HELD_OBF_SCORE_KEYS:
            row = stable_by_key[key]
            self.assertIn('{', json.loads(row['draft_json']))

        pending_path = REPO_ROOT / 'docs' / 'paratranz' / 'jar_v3_pending_locations.tsv'
        pending_keys = {row['key'] for row in _read_tsv(pending_path)}
        self.assertTrue(pending_keys.isdisjoint(EXPECTED_TARGETS))

        evidence_path = (
            REPO_ROOT
            / 'docs'
            / 'paratranz'
            / 'jar_v3_obf_market_tooltip_factory8_evidence.tsv'
        )
        evidence_rows = _read_csv_tsv(evidence_path)
        self.assertEqual(
            [row['key'] for row in evidence_rows], sorted(EXPECTED_TARGETS)
        )
        for row in evidence_rows:
            self.assertIn('FORMAL=ordinary', row['pending_and_formal_disposition'])
            self.assertTrue(
                row['candidate_disposition'].startswith(
                    'ordinary（已并入正式目录与 FORMAL'
                )
            )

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
            self.assertEqual(manifest_rows['starfarer_obf.jar#000579'][6], 'IA==')

            v3_snapshot.export_snapshot(
                manifest_path,
                snapshot_path,
                reference_version='0.98.5a-RC10',
                include_drafts=True,
            )
            snapshot_items = json.loads(snapshot_path.read_text(encoding='utf-8'))
            by_key = {item['key']: item for item in snapshot_items}
            self.assertEqual(by_key['starfarer_obf.jar#000579']['translation'], ' ')

            for item in snapshot_items:
                if item['key'] in EXPECTED_TARGETS:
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
            self.assertEqual(imported, 13)
            imported_rows = _read_manifest_rows(imported_path)
            for key, (ordinal, orig, cand) in EXPECTED_TARGETS.items():
                cols = imported_rows[key]
                self.assertEqual(int(cols[4]), ordinal)
                self.assertEqual(base64.b64decode(cols[5]).decode('utf-8'), orig)
                self.assertEqual(base64.b64decode(cols[6]).decode('utf-8'), cand)

            # Negative 1: empty #000579 triggers group rejection
            bad_partial = json.loads(json.dumps(snapshot_items))
            for item in bad_partial:
                if item['key'] == 'starfarer_obf.jar#000579':
                    item['translation'] = ''
                    item['stage'] = 0
            bad_partial_path = tmp_path / 'bad_partial.json'
            bad_partial_path.write_text(
                json.dumps(bad_partial, ensure_ascii=False), encoding='utf-8'
            )
            with self.assertRaises(ValueError):
                v3_snapshot.import_snapshot(
                    manifest_path,
                    bad_partial_path,
                    tmp_path / 'bad_partial.tsv',
                    review_groups=groups_path,
                )

            # Negative 2: literal {%s} braces rejected
            bad_braces = json.loads(json.dumps(snapshot_items))
            for item in bad_braces:
                if item['key'] == 'starfarer_obf.jar#000585':
                    item['translation'] = '库存量：{%s}'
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
                if item['key'] == 'starfarer_obf.jar#000581':
                    item['translation'] = '是一个规模为 %d 的 %s 殖民地，位于'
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

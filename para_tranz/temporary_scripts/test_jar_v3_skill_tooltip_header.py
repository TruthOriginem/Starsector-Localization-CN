import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import merge_manifest

ROOT = Path(__file__).resolve().parents[2]
STABLE_OBF = ROOT / 'para_tranz/jar_v3/stable/starfarer_obf.jar.tsv'
POST_DISPLAY_OBF = (
    ROOT
    / 'para_tranz/jar_v3/bindings/0.98.5a-RC10'
    / 'windows/post-display/starfarer_obf.jar.tsv'
)
PENDING = ROOT / 'docs/paratranz/jar_v3_pending_locations.tsv'
CLOSED = ROOT / 'docs/paratranz/jar_v3_closed_without_ordinary.tsv'
HOLDS = ROOT / 'docs/paratranz/jar_v3_obf_skill_tooltip_holds.tsv'
EVIDENCE_5KEYS = ROOT / 'docs/paratranz/jar_v3_obf_skill_tooltip_5keys_evidence.tsv'


class JarV3SkillTooltipHeaderTest(unittest.TestCase):
    def test_post_display_ordinals_and_5keys_closure(self) -> None:
        expected_ordinary = {
            'starfarer_obf.jar#004713': 336,
            'starfarer_obf.jar#004714': 354,
            'starfarer_obf.jar#004724': 1241,
            'starfarer_obf.jar#004725': 1250,
            'starfarer_obf.jar#004727': 1487,
            'starfarer_obf.jar#004728': 1496,
            'starfarer_obf.jar#004740': 2581,
            'starfarer_obf.jar#004741': 2741,
            'starfarer_obf.jar#004742': 2758,
            'starfarer_obf.jar#004743': 2780,
        }
        expected_closed = {
            'starfarer_obf.jar#004715': 'asm',
            'starfarer_obf.jar#004716': 'internal_control',
            'starfarer_obf.jar#004717': 'asm',
            'starfarer_obf.jar#004726': 'internal_control',
            'starfarer_obf.jar#004729': 'internal_control',
        }
        expected_16_holds = {
            f'starfarer_obf.jar#00{n}' for n in (*range(4718, 4724), *range(4730, 4740))
        }

        bindings = {
            cols[0]: int(cols[4])
            for line in POST_DISPLAY_OBF.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
        }
        for key, ordinal in expected_ordinary.items():
            self.assertEqual(bindings.get(key), ordinal, key)
        for key in expected_closed:
            self.assertNotIn(key, bindings)

        with tempfile.TemporaryDirectory() as tmp:
            merged = Path(tmp) / 'starfarer_obf.jar.tsv'
            count = merge_manifest(STABLE_OBF, POST_DISPLAY_OBF, merged)
            self.assertEqual(count, len(bindings))

        pending_keys = {
            line.split('\t', 1)[0]
            for line in PENDING.read_text(encoding='utf-8').splitlines()[1:]
        }
        self.assertTrue(pending_keys.isdisjoint(expected_closed))
        self.assertTrue(expected_16_holds <= pending_keys)

        closed_map = {
            cols[0]: cols[1]
            for line in CLOSED.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
        }
        for key, status in expected_closed.items():
            self.assertEqual(closed_map.get(key), status, key)

        holds_keys = {
            line.split('\t', 1)[0]
            for line in HOLDS.read_text(encoding='utf-8').splitlines()[1:]
        }
        self.assertEqual(holds_keys, expected_16_holds)

        ev_map = {
            cols[0]: cols[4]
            for line in EVIDENCE_5KEYS.read_text(encoding='utf-8').splitlines()[1:]
            for cols in [line.split('\t')]
        }
        self.assertEqual(ev_map, expected_closed)


if __name__ == '__main__':
    unittest.main()

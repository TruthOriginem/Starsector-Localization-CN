"""Targeted guards for rank migration and duplicate English values."""

import unittest

from para_tranz.temporary_scripts.rc9_faction_display63.replay import patch

REL = 'data/world/factions/luddic_path.faction'
BASE = (
    '{"ranks":{"posts":{"baseCommander":{"name":"Shepherd-militant"},'
    '"stationCommander":{"name":"Shepherd-militant"}}},"other":"unchanged"}'
)
OLD = (
    '{"ranks":{"posts":{"baseCommander":{"name":"牧师-斗士"},'
    '"stationCommander":{"name":"牧羊人-斗士"}}},"other":"unchanged"}'
)
ROWS = [
    {
        'key': f'{REL}$.ranks.posts.baseCommander.name',
        'source': 'Shepherd-militant',
        'rc8_translation': '牧师-斗士',
    },
    {
        'key': f'{REL}$.ranks.posts.stationCommander.name',
        'source': 'Shepherd-militant',
        'rc8_translation': '牧羊人-斗士',
    },
]


class RankPatchTest(unittest.TestCase):
    def test_duplicate_source_uses_distinct_keys_and_preserves_other_fields(self):
        self.assertEqual(patch(BASE, BASE, OLD, BASE, REL, ROWS), OLD)

    def test_drift_and_blank_translation_are_rejected(self):
        with self.assertRaises(ValueError):
            patch(
                BASE.replace('Shepherd-militant', 'changed', 1),
                BASE,
                OLD,
                BASE,
                REL,
                ROWS,
            )
        with self.assertRaises(ValueError):
            patch(BASE, BASE, OLD, BASE, REL, [dict(ROWS[0], rc8_translation='')])

    def test_unselected_same_source_does_not_change(self):
        result = patch(BASE, BASE, OLD, BASE, REL, ROWS[:1])
        self.assertIn('"stationCommander":{"name":"Shepherd-militant"}', result)


if __name__ == '__main__':
    unittest.main()

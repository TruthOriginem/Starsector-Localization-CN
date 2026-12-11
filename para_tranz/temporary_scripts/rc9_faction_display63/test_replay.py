"""Targeted guards for rank migration and duplicate English values."""

import unittest

from para_tranz.temporary_scripts.rc9_faction_display63.replay import (
    fleet_cohort,
    patch,
)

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

    def test_cross_faction_reuses_only_same_path_and_same_source(self):
        target = 'data/world/factions/new_faction.faction'
        target_rows = [dict(row, key=target + row['key'][len(REL) :]) for row in ROWS]
        stock = BASE.replace('unchanged', 'target-only')
        translated = patch(stock, BASE, OLD, stock, target, target_rows, source_rel=REL)
        self.assertEqual(translated, OLD.replace('unchanged', 'target-only'))
        with self.assertRaisesRegex(ValueError, '原文或基线发生变化'):
            patch(
                stock,
                BASE.replace('Shepherd-militant', 'other'),
                OLD,
                stock,
                target,
                target_rows,
                source_rel=REL,
            )
        with self.assertRaisesRegex(ValueError, '旧译为空或发生变化'):
            patch(
                stock,
                BASE,
                OLD.replace('牧羊人-斗士', ''),
                stock,
                target,
                target_rows,
                source_rel=REL,
            )

    def test_rank_and_fleet_name_are_both_written_to_same_file(self):
        stock = BASE[:-1] + ',"fleetTypeNames":{"patrolSmall":"Patrol"}}'
        old = OLD[:-1] + ',"fleetTypeNames":{"patrolSmall":"巡逻队"}}'
        fleet = dict(
            key=f'{REL}$.fleetTypeNames.patrolSmall',
            source='Patrol',
            rc8_translation='巡逻队',
        )
        self.assertEqual(patch(stock, stock, old, stock, REL, [*ROWS, fleet]), old)

    def test_combined_uses_only_adjudicated_fleet_writes(self):
        writes, checks = fleet_cohort()
        written_keys = {row['key'] for row in writes}
        self.assertEqual(len(written_keys), 46)
        self.assertEqual(len(checks), 96)
        self.assertEqual(
            {row['key'] for row in checks if row['baseline'] != row['candidate']},
            written_keys,
        )


if __name__ == '__main__':
    unittest.main()

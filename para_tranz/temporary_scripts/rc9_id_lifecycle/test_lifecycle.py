"""Exercise multiple Windows revisions, including deliberate counterexamples."""

import unittest

from para_tranz.temporary_scripts.audit_rc9_jar_transition import JARS
from para_tranz.temporary_scripts.rc9_id_lifecycle.lifecycle import ShadowChain

API, OBF = JARS
A = API + '#000001'
B = OBF + '#000001'
SOURCE = dict(key=A, original='Command', translation='指挥', stage=5)


def seed(jar=API, **overrides):
    return (
        dict(
            jar=jar,
            schema=1,
            platform='windows',
            target='0.98a-RC8',
            status='provisional_shadow_only',
            nextEntryId=2,
            sites={'000001': {}},
        )
        | overrides
    )


class LifecycleTest(unittest.TestCase):
    def test_seed_restrictions(self):
        for overrides in (
            {'jar': 'other.jar'},
            {'schema': True},
            {'target': '0.97a'},
            {'platform': 'linux'},
            {'platform': 'macos'},
            {'status': 'approved'},
            {'sites': {'000000': {}}},
            {'sites': {'０００００１': {}}},
            {'sites': {B: {}}},
            *({'nextEntryId': x} for x in (True, 1, 0, 2.0, 1_000_001)),
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                ShadowChain(seed(**overrides))

    def test_tombstones_and_read_only_prior_revision(self):
        chain = ShadowChain(seed())
        first = chain.head
        (issued,) = chain.advance(first, {A: 'ordinary'}, 1)
        self.assertEqual(issued, API + '#000002')
        second = chain.head
        retired = {A: 'pending_locations', issued: 'retired_use'}
        chain.advance(second, retired, 0)
        third = chain.head
        third.check_bindings(set())
        second.check_bindings({A, issued})
        for invalid in ({A}, {issued}, {B}):
            with self.assertRaises(ValueError):
                third.check_bindings(invalid)
        for previous, states in (
            (first, dict(first.states)),
            (second, retired),
            (third, {A: 'ordinary'}),
            (third, retired | {issued: 'ordinary'}),
            (third, retired | {A: 'unknown'}),
            (third, retired | {B: 'ordinary'}),
        ):
            with self.assertRaises(ValueError):
                chain.advance(previous, states, 1)
            self.assertIs(chain.head, third)
        self.assertEqual(
            chain.advance(third, retired | {A: 'ordinary'}, 1), (API + '#000003',)
        )
        self.assertEqual(chain.head.states[issued], 'retired_use')
        self.assertEqual(first.next_id, 2)

    def test_high_water_mark_and_exhaustion(self):
        for counter, expected in ((900004, '900004'), (999999, '999999')):
            chain = ShadowChain(
                seed(OBF, nextEntryId=counter, sites={'900002': {}, '900003': {}})
            )
            before = chain.head
            for count in (True, -1, 1_000_001 - counter):
                with self.assertRaises(ValueError):
                    chain.advance(before, dict(before.states), count)
                self.assertIs(chain.head, before)
            self.assertEqual(
                chain.advance(before, dict(before.states), 1), (OBF + '#' + expected,)
            )
            if counter == 999999:
                last = chain.head
                with self.assertRaisesRegex(ValueError, 'exhausted'):
                    chain.advance(last, dict(last.states), 1)
                self.assertIs(chain.head, last)

    def test_equal_revision_value_cannot_authorize_a_fork(self):
        chain = ShadowChain(seed())
        stale = chain.head
        chain.advance(stale, {A: 'ordinary'}, 0)
        for head in (stale, ShadowChain(seed()).head):
            with self.assertRaisesRegex(ValueError, 'Stale'):
                chain.advance(head, {A: 'ordinary'}, 1)

    def test_cross_jar_same_number_starts_empty_and_keeps_old_history(self):
        origin = ShadowChain(seed())
        destination = ShadowChain(seed(OBF, nextEntryId=1, sites={}))
        prior = origin.head
        row = origin.move_to(prior, SOURCE, destination, destination.head, 'Command')
        self.assertEqual(
            row,
            dict(key=B, original='Command', translation='', stage=0, decision='fresh'),
        )
        prior.check_bindings({A})
        origin.head.check_bindings(set())
        self.assertEqual(origin.head.states[A], 'absent')
        destination.head.check_bindings({B})
        self.assertEqual(SOURCE['stage'], 5)
        self.assertEqual(origin.head.next_id, 2)
        self.assertEqual(destination.head.next_id, 2)

    def test_move_rejection_preserves_both_heads(self):
        origin = ShadowChain(seed())
        for catalog, source in (
            (seed(OBF, nextEntryId=1_000_000), SOURCE),
            (seed(), SOURCE),
            (seed(OBF), SOURCE | {'stage': True}),
            (seed(OBF), SOURCE | {'key': B}),
        ):
            destination = ShadowChain(catalog)
            left, right = origin.head, destination.head
            with self.assertRaises(ValueError):
                origin.move_to(left, source, destination, right, 'Command')
            self.assertIs(origin.head, left)
            self.assertIs(destination.head, right)

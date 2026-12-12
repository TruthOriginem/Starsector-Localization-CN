"""Regression checks for RC8 #13033 and its two RC9-only targets."""

from copy import deepcopy
from dataclasses import replace
from itertools import combinations
from unittest import TestCase

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import EXTENDED, reconcile
from para_tranz.temporary_scripts.migrate_data_batch import Candidate, ReviewRequired

from . import guards as g


class TestArray(TestCase):
    def setUp(self) -> None:
        self.stock = {
            rid: dict(
                id=rid,
                trigger='DialogOptionSelected',
                conditions=cond,
                script=g.SOURCE,
                notes='',
            )
            for rid, cond in g.ROUTES.items()
        }
        self.overlay = deepcopy(self.stock)
        for row in self.overlay.values():
            row['script'] = g.TRANSLATION
        self.entry = Candidate(
            *g.KEYS[0],
            'changed_source',
            '\n' + g.SOURCE,
            '\n' + g.TRANSLATION,
            g.SOURCE,
        )

    def test_only_one_leading_newline_changed(self) -> None:
        old = {g.SOURCE_ID: dict(self.stock[g.SOURCE_ID], script=self.entry.source)}
        zh = {g.SOURCE_ID: dict(self.stock[g.SOURCE_ID], script=self.entry.translation)}
        g.verify_legacy(old, zh, self.stock)
        g.verify_inventory({g.KEYS[0]: self.entry})
        for row in (old, zh):
            changed = deepcopy(row)
            changed[g.SOURCE_ID]['script'] = changed[g.SOURCE_ID]['script'][1:]
            with self.assertRaises(ReviewRequired):
                if row is old:
                    g.verify_legacy(changed, zh, self.stock)
                else:
                    g.verify_legacy(old, changed, self.stock)
        with self.assertRaises(ReviewRequired):
            g.verify_inventory(
                {g.KEYS[0]: replace(self.entry, target=self.entry.source)}
            )

    def test_three_receipts_one_resolution(self) -> None:
        g.verify_overlay(self.stock, self.stock, set())
        g.verify_overlay(self.stock, self.overlay, set(g.KEYS))
        for n in (1, 2):
            for subset in combinations(g.KEYS, n):
                rows = deepcopy(self.stock)
                for rid, key in zip(g.ROUTES, g.KEYS, strict=True):
                    if key in subset:
                        rows[rid]['script'] = g.TRANSLATION
                with self.assertRaises(ReviewRequired):
                    g.verify_overlay(self.stock, rows, set(subset))
        source = g.KEYS[0]
        result = reconcile(
            {source: self.entry}, set(g.KEYS), {}, {}, {source: EXTENDED[source]}
        )
        self.assertEqual(list(result), [source])
        self.assertEqual(result[source].target, source)
        self.assertEqual(result[source].additional_targets, g.KEYS[1:])

    def test_control_drift_and_missing_receipts(self) -> None:
        for rows, receipts in [(self.stock, set(g.KEYS)), (self.overlay, set())]:
            with self.assertRaises(ReviewRequired):
                g.verify_overlay(self.stock, rows, receipts)
        for field, bad in [
            ('conditions', g.CONDITION),
            ('script', g.TRANSLATION.replace('highlight', 'bad')),
            ('script', g.TRANSLATION.replace('true', 'false')),
            ('script', g.TRANSLATION.replace('BeginMission gaDHO', '')),
        ]:
            with self.subTest(field=field, bad=bad), self.assertRaises(ReviewRequired):
                rows = deepcopy(self.overlay)
                rows[g.ALT2][field] = bad
                g.verify_overlay(self.stock, rows, set(g.KEYS))

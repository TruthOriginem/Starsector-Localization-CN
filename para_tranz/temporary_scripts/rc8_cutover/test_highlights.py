"""Fixture checks for the position oracle, evidence binding and optional RC8 JVMs."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import highlights as probe


class HighlightTest(unittest.TestCase):
    def test_uses_insertion_positions_and_java_units_not_value_search(self):
        self.assertEqual(
            probe._expected('10 {%s} {%s}', ['10', '10'], ''),
            ('10 {10} {10}', '....00...11.'),
        )
        self.assertEqual(
            probe._expected('𠀀{%s}-%s 一半 ', ['', '𠀀'], '一半'),
            ('𠀀{}-𠀀 一半 ', '.....00.11.'),
        )
        for text in ('%s %s', '%1$s', '{%s} 一半 一半 ', ' 一半 {%s}', '{%s}一半'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                probe._expected(text, ['10'], '一半')

    def test_same_word_must_come_from_the_verified_site(self):
        key, donor = 'starfarer.api.jar#006946', 'starfarer.api.jar#006947'
        info = dict(length=3, literal='一半', literalLdc=62)
        load = dict(method='m', descriptor='()V', instruction=62)
        data = {
            key: {'class': 'C', 'loads': [dict(load, instruction=47)]},
            donor: {'class': 'C', 'loads': [load], 'translation': '一半'},
        }
        probe._check_literal(key, info, data)
        for target, changes in (
            (load, dict(instruction=63)),
            (load, dict(method='other')),
            (load, dict(descriptor='(I)V')),
            (data[donor], {'class': 'Other'}),
            (data[donor], dict(translation='半数')),
            (info, dict(length=4)),
        ):
            with patch.dict(target, changes), self.assertRaises(ValueError):
                probe._check_literal(key, info, data)
        with self.assertRaises(ValueError):
            probe._check_literal('starfarer_obf.jar#006946', info, data)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.info: dict = dict(status='inline', length=1, sample='wrapped_in_order')
        self.reviews = {'k': {'uses': {'tooltipArguments': self.info}}}
        self.resolved = {'k': {'translation': '前{%s}后'}}

    def run_probe(self, first, second):
        with patch.object(probe, '_run', side_effect=[first, second]):
            return probe.probe('cp', self.root, self.root, self.reviews, self.resolved)

    def test_classifies_missed_and_misplaced_separately(self):
        observations = {
            ('k', 'distinct'): '..0000..',
            ('k', 'empty_first'): '....',
            ('k', 'removed'): '......',
            ('k', 'spaces'): '.0000...',
        }
        result = self.run_probe(observations, observations)
        self.assertEqual(result['cases']['removed'], {'missing': 1})
        self.assertEqual(result['cases']['spaces'], {'misplaced_or_wrong_slot': 1})
        self.assertEqual(self.info['highlights']['distinct'], 'exact')
        for bad in ({}, {**observations, ('k', 'spaces'): 'x'}):
            with self.assertRaises(ValueError):
                self.run_probe(bad, bad)
        with self.assertRaisesRegex(ValueError, 'disagreement'):
            self.run_probe(observations, {})

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_HIGHLIGHTS') == '1'
        and os.getenv('RC8_SHADOW')
        and os.getenv('RC8_PROBE_CLASSPATH'),
        'requires trusted RC8 inputs and compiled probe',
    )
    def test_rc8_shadow_matches_stock_and_detects_loss_of_boundaries(self):
        result = probe.probe(
            os.environ['RC8_PROBE_CLASSPATH'],
            Path(os.environ['RC8_SHADOW']),
            self.root,
            self.reviews,
            self.resolved,
        )
        self.assertEqual(result['cases']['distinct'], {'exact': 1})
        self.assertEqual(result['cases']['removed'], {'missing': 1})
        self.assertEqual(result['cases']['spaces'], {'exact': 1})

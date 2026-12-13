"""Headless wrapping: independent UTF-16 expectations and dual-renderer evidence."""

import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import layout


class LayoutTest(unittest.TestCase):
    def test_only_a_new_in_word_break_splits_the_argument(self):
        original = '前{新 星系}后'
        wanted = '..000..'
        for text in ('前\n{新 星系}后', '前{新\n星系}后', '前{新 星系}\n后'):
            self.assertEqual(layout._split_slots(original, text, wanted), set())
        self.assertEqual(
            layout._split_slots(original, '前{新 星\n系}后', wanted), {'0'}
        )
        self.assertEqual(
            layout._split_slots(original, '前{新 \n星系}后', wanted), {'0'}
        )

    def test_project_keeps_slots_and_repeated_words_across_wraps(self):
        self.assertEqual(
            layout._project('𠀀 {同}\n同', '00..1..2'), ('𠀀{同}同', '00.1.2')
        )
        for invalid in ('0', '0X', '000'):
            with self.assertRaisesRegex(ValueError, 'mask'):
                layout._project('𠀀', invalid)
        expected = {('k', 'phrase'): ('同 {同 字}', '...000.')}
        targets: dict = {'k': {}}
        rows = {
            ('k', 'phrase', 200): ('同\n{同\n字}', '...000.', 150, '', 'unchanged', '')
        }
        result = layout._summarize(rows, expected, targets, 'simsong')
        self.assertEqual(result['cases']['phrase'], {'exact': 1, 'multiline': 1})
        self.assertEqual(targets['k']['layout']['simsong'], [])
        rows['k', 'phrase', 200] = (
            '同\n{同\n字}',
            '0....1.',
            201,
            '字',
            'unchanged',
            '',
        )
        result = layout._summarize(rows, expected, targets, 'simsong')
        self.assertEqual(result['cases']['phrase']['misplaced_or_wrong_slot'], 1)
        self.assertEqual(result['cases']['phrase']['missingGlyph'], 1)
        self.assertEqual(result['cases']['phrase']['overWidth'], 1)
        (item,) = targets['k']['layout']['simsong']
        self.assertEqual(item['wrongUnits'], [0, 2, 3])
        self.assertEqual(item['wrapRetry'], 'skipped')
        rows['k', 'phrase', 200] = ('同\n{同\n词}', '...000.', 150, '', 'unchanged', '')
        with self.assertRaisesRegex(ValueError, 'non-space'):
            layout._summarize(rows, expected, targets, 'simsong')

    def test_counterfactual_compares_locations_not_line_count(self):
        expected = {
            ('k', 'distinct'): ('前{词}后', '..0..'),
            ('k', 'spaces'): ('前 词 后', '..0..'),
        }
        rows = {
            ('k', 'distinct', 200): ('前{词}\n后', '..0...', 190, '', 'unchanged', ''),
            ('k', 'spaces', 200): ('前\n词 后', '..0..', 180, '', 'unchanged', ''),
        }
        targets: dict = {'k': {}}
        result = layout._summarize(rows, expected, targets, 'zongyi')
        self.assertEqual(result['cases']['spaces']['changedBreaks'], 1)
        (item,) = targets['k']['layout']['zongyi']
        self.assertEqual((item['breaks'], item['originalBreaks']), ([1], [2]))

    def test_reject_partial_duplicate_unknown_or_invalid_measurements(self):
        text = base64.b64encode('甲'.encode()).decode()
        rows = [
            f'k\tdistinct\t{w}\t{text}\t0\t14\t\tunchanged\t' for w in (200, 300, 400)
        ]
        expected = {('k', 'distinct'): ('甲', '0')}
        self.assertEqual(len(layout._read(rows, expected)), 3)
        for bad in [
            rows[1:],
            rows + rows,
            [rows[0].replace('200', '201'), *rows[1:]],
            [rows[0].replace('14', 'nan'), *rows[1:]],
        ]:
            with self.assertRaises(ValueError):
                layout._read(bad, expected)

    def test_recovery_preserves_original_findings_and_checks_whitespace(self):
        expected = {('k', 'phrase'): ('{𠀀 词} {同}', '.0000...1.')}
        targets: dict = {'k': {}}
        index = 'k', 'phrase', 200
        row = ('{𠀀 \n词} {同}', '.........1.', 150, '')
        rows = {index: (*row, 'recovered', '.00000...1.')}
        result = layout._summarize(rows, expected, targets, 'simsong')
        self.assertEqual(result['cases']['phrase']['missingAtSplit'], 1)
        self.assertEqual(result['wrapRetry']['phrase'], {'recovered': 1})
        (item,) = targets['k']['layout']['simsong']
        self.assertEqual((item['status'], item['wrapRetry']), ('missing', 'recovered'))
        for wrong in ('.000.0...1.', '.00000...0.', '.00000.....'):
            with self.assertRaisesRegex(ValueError, 'verdict'):
                layout._summarize(
                    {index: (*row, 'recovered', wrong)}, expected, targets, 'simsong'
                )

    def test_retry_rejects_shifted_hits_and_unproven_changes(self):
        args = ('{多 词} {多词}', '{多 词} {多\n词}', '.....00.', '........')
        self.assertEqual(layout._retry(*args, 'rejected', '.000.......'), 'rejected')
        for outcome, mask in [
            ('recovered', '.000.......'),
            ('unchanged', '...........'),
            ('rejected', '.......000.'),
        ]:
            with self.assertRaises(ValueError):
                layout._retry(*args, outcome, mask)
        for orig, wrapped, actual in [
            ('多词', '多\n词', '0.'),
            ('多 词', '多\n词', '..'),
            ('多\n词', '多 \n词', '..'),
        ]:
            with self.assertRaisesRegex(ValueError, 'wholly missing'):
                layout._retry(orig, wrapped, '00', actual, 'recovered', '000')

    def test_disagreement_never_becomes_a_finding(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = dict(
                length=1, sample='wrapped_in_order', status='inline', highlights={}
            )
            reviews = {'k': {'uses': {'tooltipArguments': info}}}
            fonts = dict.fromkeys(('simsong', 'lantinghei', 'zongyi'), root)
            with (
                patch.object(layout.highlights, '_run', return_value={}),
                self.assertRaisesRegex(ValueError, 'unwrapped'),
            ):
                layout.probe(
                    'cp',
                    root,
                    root,
                    reviews,
                    {'k': {'translation': '{%s}'}},
                    fonts,
                )
            with (
                patch.object(layout.highlights, 'samples', return_value={}),
                patch.object(layout.highlights, '_run', return_value={}),
                patch.object(layout.highlights, 'invoke'),
                patch.object(layout, '_read', side_effect=[{'stock': 1}, {}]),
                self.assertRaisesRegex(ValueError, 'disagreement'),
            ):
                layout.probe(
                    'cp',
                    root,
                    root,
                    reviews,
                    {'k': {'translation': '{%s}'}},
                    fonts,
                )
            self.assertNotIn('layout', info)

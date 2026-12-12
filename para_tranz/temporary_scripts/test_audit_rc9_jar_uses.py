"""Keep ambiguous and control-bearing uses out of the automatic path."""

import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_snapshot import _Site
from para_tranz.temporary_scripts.audit_rc9_jar_uses import HEADER, classify

KEY = 'starfarer_obf.jar#002066'
PREFIX = f'{KEY}\tc\tm\t()V\t16\t'


class UsesTest(unittest.TestCase):
    def scan(self, *edges: str):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'uses.tsv'
            path.write_text(
                HEADER + '\n' + ''.join(PREFIX + edge + '\n' for edge in edges),
                encoding='utf-8',
            )
            return classify(path, {KEY: _Site(KEY, 's', 'm', '()V', 16, 'the ', '')})

    def test_single_terminal_can_still_be_a_predicate(self):
        result = self.scan(
            '16\t17\t1\tjava/lang/String#startsWith#(Ljava/lang/String;)Z\t\tfalse'
        )
        self.assertEqual(result['empty_comparison_arguments'], [KEY])
        self.assertFalse(result['multiple'])

    def test_independent_return_and_comparison_are_both_counted(self):
        result = self.scan(
            '16\t19\t0\tjava/lang/String#equals#(Ljava/lang/Object;)Z\t\tfalse',
            '16\t22\t0\topcode#176\t\tfalse',
        )
        self.assertEqual(result['multiple_comparisons'], [KEY])
        self.assertFalse(result['empty_comparison_arguments'])

    def test_builder_forwarding_is_not_an_extra_terminal(self):
        result = self.scan(
            '16\t17\t1\tjava/lang/StringBuilder#append#(Ljava/lang/String;)Ljava/lang/StringBuilder;\t12\tfalse',
            '12\t20\t0\tlabel#text#()V\t\ttrue',
        )
        self.assertEqual(result['merged'], [KEY])
        self.assertFalse(result['multiple'])
        self.assertFalse(result['no_terminal'])

    def test_missing_unknown_and_invalid_are_not_clean(self):
        self.assertEqual(self.scan('\t\t\tunknown\t\t')['no_terminal'], [KEY])
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.scan()
        with self.assertRaisesRegex(ValueError, 'Invalid use edge'):
            self.scan('16\t18\t1\tbogus\t\tbad')

    def test_unknown_and_real_edges_are_mutually_exclusive(self):
        unknown = '\t\t\tunknown\t\t'
        edge = '16\t19\t1\tjava/lang/String#equals#(Ljava/lang/Object;)Z\t\tfalse'
        for pair in (
            (unknown, edge),
            (edge, unknown),
            (edge, edge),
            (unknown, unknown),
            (edge, edge.replace('false', 'true')),
        ):
            with (
                self.subTest(pair=pair),
                self.assertRaisesRegex(ValueError, 'conflicting'),
            ):
                self.scan(*pair)

    def test_merged_faction_setting_is_not_just_display_text(self):
        edge = (
            '16\t43\t1\tcom/fs/starfarer/campaign/Faction#'
            'setDisplayIsOrAreOverride#(Ljava/lang/String;)V\t\ttrue'
        )
        self.assertEqual(self.scan(edge)['faction_settings'], [KEY])
        self.assertFalse(
            self.scan(edge.replace('Faction#', 'Other#'))['faction_settings']
        )

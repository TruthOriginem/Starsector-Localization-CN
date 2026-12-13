"""Regression tests for local evidence, including syntax the writer must reject."""

import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import format_uses, percent_uses
from para_tranz.temporary_scripts.rc8_cutover.percent_audit import classify_percent


def site(source, target):
    return dict(
        ldc=7,
        percent=classify_percent(source, target),
        owner='C',
        method='m',
        descriptor='()V',
    )


class PercentUseTest(unittest.TestCase):
    def test_source_spelling_does_not_mask_a_changed_translation(self):
        for source, target in [
            ('30-40% ready', '30-40% 战备'),
            ('5% faster', '+5% 速度'),
        ]:
            review = site(source, target)
            self.assertTrue(percent_uses.rejected(review))
            self.assertEqual(percent_uses.classify(review, {}), {'kind': 'fixed'})
        self.assertFalse(percent_uses.rejected(site('%s', '{%s}')))
        self.assertFalse(percent_uses.rejected(site('%s', '%S')))

    def test_width_requires_the_exact_format_operand(self):
        for token in ('%40s', '%4d'):
            review = site(token + ': disabled', '{' + token + '}：停用')
            edge = (percent_uses._FORMAT, 16, False)
            graph = {(7, 16, 0): edge}
            self.assertEqual(
                percent_uses.classify(review, graph), dict(kind='width_format', call=16)
            )
            for bad in (
                {(7, 16, 1): edge},
                {(7, 16, 0): (percent_uses._FORMAT, 16, True)},
                {(7, 16, 0): ('other', 16, False)},
                {(7, 16, 0): (percent_uses._FORMAT, None, False)},
                {**graph, (7, 19, 0): edge},
            ):
                self.assertEqual(
                    percent_uses.classify(review, bad)['kind'], 'unclassified'
                )
            self.assertEqual(
                percent_uses.classify(site(token, '%2d'), graph)['kind'], 'unclassified'
            )

    def test_joined_placeholder_is_not_a_suffix(self):
        review = site('%sYour fleet', '{%s}你的舰队')
        graph = {(7, 8, 1): (percent_uses._APPEND, 2, False)}
        self.assertEqual(
            percent_uses.classify(review, graph), dict(kind='ambiguous_append', call=8)
        )
        for bad in (
            {},
            {(7, 8, 1): (percent_uses._APPEND, 2, True)},
            {(7, 8, 1): (percent_uses._APPEND, 8, False)},
            {(7, 9, 1): (percent_uses._APPEND, 2, False)},
            {(7, 8, 1): (percent_uses._APPEND, None, False)},
        ):
            self.assertEqual(
                percent_uses.classify(site('% fuel', '% 燃料'), bad)['kind'],
                'unproven_suffix',
            )

    def test_consistent_prefix_evidence_or_no_update(self):
        header = 'key\tldc\tprefix\n'
        row = 'a\t7\tint_append\n'
        edges = (
            format_uses._HEADER
            + '\n'
            + f'a\t7\t7\t8\t1\t{percent_uses._APPEND}\t2\tfalse\n'
            + 'a\t7\t2\t12\t0\topcode#176\t\tfalse\n'
        )
        for target in ('% (最低 0%)', '库存过剩'):
            reviews = {'a': site('% per mod (minimum of 0%)', target)}

            def run(reply):
                with patch.object(format_uses, '_probe', side_effect=[edges, reply]):
                    return format_uses.trace(
                        'cp',
                        Path('test.jar'),
                        Path('.'),
                        reviews,
                        {'a': {'translation': target}},
                    )

            for bad in (
                '',
                header,
                header + row * 2,
                header + row.replace('7', '07'),
                header + row.replace('7', '8'),
                header + row.replace('a\t', 'b\t'),
                header + row.replace('int_append', 'approved'),
            ):
                with self.subTest(reply=bad), self.assertRaises(ValueError):
                    run(bad)
                self.assertNotIn('uses', reviews['a'])
            self.assertEqual(run(header + row)['percentUses'], {'int_append': 1})
            self.assertEqual(
                reviews['a']['uses']['percentUse'],
                dict(
                    kind='suffix',
                    builder=2,
                    call=8,
                    prefix='int_append',
                    translationStartsWithPercent=target.startswith('%'),
                ),
            )

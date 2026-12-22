"""Keep standalone highlight commands and their text anchors in sync."""

import csv
import io
import unittest

from . import rule_body_highlights_rc9 as batch
from .rule_options_first_batch import Approval, ReviewRequired


def csv_source(row: dict[str, str]) -> str:
    f = io.StringIO(newline='')
    writer = csv.DictWriter(f, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    return f.getvalue()


class HighlightBatchTest(unittest.TestCase):
    def test_manifest_and_literal_arguments(self) -> None:
        self.assertEqual(len(batch.read_manifest()), 31)
        self.assertEqual(batch.highlight_arguments('Highlight  "3,000"'), ['3,000'])
        self.assertEqual(
            batch.highlight_arguments(
                'SetTextHighlights $player.fuel $player.supplies'
            ),
            ['$player.fuel', '$player.supplies'],
        )

    def test_unrecognized_command_or_argument_is_rejected(self) -> None:
        for script in (
            'Highlight "A"\nGiveCredits 1000',
            'Highlight "A" "A"',
            'Highlight "Hello $playerName"',
            'Highlight "A" # comment',
            'SetOptionHighlight A',
        ):
            with self.subTest(script=script), self.assertRaises(ReviewRequired):
                batch.highlight_arguments(script)

    def test_missing_shifted_or_duplicated_highlight_is_rejected(self) -> None:
        for en, zh, args in (
            ('We paid 400.', '我们付了 500。', ['400']),
            ('Tell Ada.\n\nSee Ada.', '叫 Ada，见 Ada。', ['Ada']),
            (
                'Have $player.fuel.',
                '有 $player.fuel 和 $player.fuel。',
                ['$player.fuel'],
            ),
            ('Visit Ada.', '见 Ada。\nOR\n去找 Ada。', ['Ada']),
        ):
            with self.subTest(zh=zh), self.assertRaises(ReviewRequired):
                batch.check_highlight_text(en, zh, args)
        batch.check_highlight_text(
            'Tell Ada.\n\nSee Ada.', '叫 Ada。\n\n去见 Ada。', ['Ada']
        )

    def test_replay_changes_only_text_and_requires_matching_receipts(self) -> None:
        item = batch.Entry(
            Approval('rules.csv#demo$text', 'demo', 'Visit Ada.', '去见 Ada。'),
            'DialogOptionSelected',
            '$option == next',
            'Highlight "Ada"',
            'go:Continue',
            ['Ada'],
        )
        p = dict(
            id='demo',
            trigger=item.trigger,
            conditions=item.conditions,
            script=item.script,
            text=item.approval.source,
            options=item.options,
        )
        old = {'demo': p}
        localized = {'demo': p | {'text': item.approval.translation}}
        stock = csv_source(p)
        base = csv_source(p | {'options': 'go:继续'})
        prior = {'rules.csv#demo$options'}
        with self.assertRaisesRegex(ReviewRequired, '选项漂移'):
            batch.patch_rules(stock, base, old, localized, [item], set())
        expected = base.replace('Visit Ada.', '去见 Ada。')
        patched, changes, already = batch.patch_rules(
            stock, base, old, localized, [item], prior
        )
        self.assertEqual(patched, expected)
        self.assertEqual((len(changes), already), (1, 0))
        self.assertEqual(
            batch.patch_rules(
                stock, patched, old, localized, [item], prior | {item.approval.key}
            ),
            (expected, [], 1),
        )
        for invalid in (
            csv_source(p | {'options': 'another:继续'}),
            csv_source(p | {'script': 'SetTextHighlights "Ada"'}),
        ):
            with self.assertRaises(ReviewRequired):
                batch.patch_rules(stock, invalid, old, localized, [item], prior)

"""Preserve trade-panel dispatch, colors and all non-display arguments."""

import unittest

from para_tranz.temporary_scripts.rule_market_flavor_rc9 import (
    TRIGGER,
    display_lines,
    verify_bucket,
)

STOCK = (
    '\nAddText "Opening paragraph" marketFlavorTextColor'
    '\nAddText "Last paragraph" textGrayColor'
)
TRANSLATED = (
    '\nAddText "开场段落" marketFlavorTextColor\nAddText "最后一段" textGrayColor'
)


class MarketFlavorTest(unittest.TestCase):
    def test_display_paragraphs_preserve_colors_and_blanks(self) -> None:
        self.assertEqual(display_lines(STOCK, TRANSLATED), 2)

    def test_preserve_literal_colors(self) -> None:
        with self.assertRaisesRegex(ValueError, '颜色变化'):
            display_lines(
                STOCK, TRANSLATED.replace('textGrayColor', 'marketFlavorTextColor')
            )

    def test_reject_commands_or_extra_arguments(self) -> None:
        for bad in (
            TRANSLATED.replace('AddText', 'FireAll', 1),
            TRANSLATED + ' bonus',
            TRANSLATED + '\n',
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                display_lines(STOCK, bad)

    def test_reject_tokens_and_formatting(self) -> None:
        for label in ('  ', '$player.name', '%s', '^n', '{intro}'):
            with self.subTest(label=label), self.assertRaises(ValueError):
                display_lines(STOCK, TRANSLATED.replace('开场段落', label))

    def test_reject_bucket_drift_and_leak_into_held_rules(self) -> None:
        row = dict(
            trigger=TRIGGER, conditions='a', script=STOCK, text='', options='', notes=''
        )
        rows = {'approved': row, 'held': dict(row)}
        proof: dict[str, list[str | None]] = {
            'approved': ['a', STOCK, TRANSLATED],
            'held': ['a', STOCK, None],
        }
        verify_bucket(rows, proof, allow_translated=False)
        rows['approved'] = {**row, 'script': TRANSLATED}
        verify_bucket(rows, proof, allow_translated=True)
        with self.assertRaisesRegex(ValueError, '完整脚本不符'):
            verify_bucket(rows, proof, allow_translated=False)
        rows['held']['script'] = TRANSLATED
        with self.assertRaisesRegex(ValueError, '完整脚本不符'):
            verify_bucket(rows, proof, allow_translated=True)
        with self.assertRaisesRegex(ValueError, '顺序变化'):
            verify_bucket(
                dict(reversed(list(rows.items()))), proof, allow_translated=True
            )

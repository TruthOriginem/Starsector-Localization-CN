import unittest

from para_tranz.temporary_scripts.rule_literal_paragraphs_rc9 import commands


class LiteralParagraphTests(unittest.TestCase):
    def test_literal_quotes_and_bullets(self):
        english = r'AddText "He says, \"No.\""'
        chinese = r'AddText "他说，\"不。\""'
        self.assertEqual(
            commands(english, chinese), [(english, chinese, '他说，"不。"')]
        )
        english = 'ShowDefaultVisual\n' + r'AddTextSmall " - One\n - Two" highlight'
        chinese = 'ShowDefaultVisual\n' + r'AddTextSmall " - 一\n - 二" highlight'
        self.assertEqual(len(commands(english, chinese)), 1)

    def test_denies_changed_control_or_non_display_content(self):
        pairs = [
            ('AddText "One"', 'AddTextSmall "一"'),
            ('AddTextSmall "One" highlight', 'AddTextSmall "一"'),
            ('AddText "$mission"', 'AddText "$mission"'),
            ('AddText "One"', 'AddText "{一}"'),
            (r'AddText "One\nOR\nTwo"', r'AddText "一\nOR\n二"'),
            (r'AddTextSmall " - One\n - Two"', r'AddTextSmall " - 一\n   - 二"'),
            (r'AddText "\"One\""', 'AddText "一"'),
            ('AddText "One"\nFireAll A', 'AddText "一"\nFireAll B'),
            ('AddText "One"\nAddCredits 5', 'AddText "一"\nAddCredits 5'),
            ('AddText "One"', 'AddText "One"'),
        ]
        for before, after in pairs:
            with self.subTest(after=after), self.assertRaises(ValueError):
                commands(before, after)

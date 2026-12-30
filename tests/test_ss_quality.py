import unittest

from para_tranz.utils.util import String
from ss_tool.quality import check_entry


class QualityTest(unittest.TestCase):
    def test_hullmod_effective_values_must_preserve_count(self):
        for column in ('desc', 'sModDesc'):
            key = f'hull_mods.csv#example${column}'
            for stage in (-1, 1, 2, 3, 5, 9):
                with self.subTest(stage=stage, column=column):
                    check_entry(String(key, '%s %s', '%s/%s', stage))
                    for text in ('少了 %s', '%s%s%s', ' '):
                        with self.assertRaisesRegex(ValueError, 'example.*%s'):
                            check_entry(String(key, '%s %s', text, stage))
            for stage in (1, 5):
                with self.assertRaisesRegex(ValueError, '原文 1 个，译文 0 个'):
                    check_entry(String(key, '%s', '', stage))
            with self.assertNoLogs('ss_tool.quality'):
                for stage in (-1, 0, 2, 3, 9):
                    check_entry(String(key, '%s', '', stage))
                check_entry(String(key, '%s', '草稿 %s', 0))
                check_entry(String('other.csv#example$desc', '%s', '其他', 1))

    def test_rule_drafts_share_token_matching_and_exemptions(self):
        for table in ('rules.csv', 'askoniaCrisis2.csv'):
            key = f'{table}#example$text'
            original = '$playerName $price $market.name $post'
            with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
                check_entry(String(key, original, '价格 $Price', 0))
            self.assertEqual(len(logs.output), 1)
            self.assertIn(key, logs.output[0])
            self.assertIn('草稿', logs.output[0])
            self.assertIn('$market.name、$post', logs.output[0])
            with self.assertNoLogs('ss_tool.quality'):
                check_entry(String(key, original, '', 0))
                check_entry(String(key, original, '$Price $market.name $post', 0))
                check_entry(String('other.csv#example$text', original, '其他', 0))
            with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
                check_entry(String(key, '$price', '价格', 1))
            self.assertIn('译文缺少变量 $price', logs.output[0])

    def test_draft_warns_once_without_printing_invisible_characters(self):
        row = String('file#example', 'a\u200b', '字\u200b\u200b\u200b\ufeff', 0)
        with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
            check_entry(row)
        self.assertEqual(len(logs.output), 1)
        self.assertIn(row.key, logs.output[0])
        self.assertIn('草稿', logs.output[0])
        self.assertIn('U+200B × 2、U+FEFF × 1', logs.output[0])
        self.assertNotIn('\u200b', logs.output[0])

    def test_active_translation_must_not_add_format_characters(self):
        for stage in (-1, 1, 2, 3, 5, 9):
            row = String('file#example', 'a\u200b', '字\u200b\u200b\ufeff', stage)
            with (
                self.subTest(stage=stage),
                self.assertRaisesRegex(
                    ValueError,
                    r'file#example：译文新增不可见字符 U\+200B × 1、U\+FEFF × 1',
                ),
            ):
                check_entry(row)
        with self.assertNoLogs('ss_tool.quality'):
            check_entry(String('file#example', 'a\u200b', '字\u200b\t\n ', 5))
            check_entry(String('file#example', 'a\u200b', '字', 1))

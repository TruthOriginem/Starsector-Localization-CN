"""Boundary tests for the exact mission difficulty write."""

import unittest

from para_tranz.temporary_scripts.rc9_mission_difficulty.replay import patch

REL = 'data/missions/example/descriptor.json'
SOURCE = '{\r\n    "title":"EASY", # untouched\r\n    "difficulty": "EASY",\r\n}\r\n'
OLD = SOURCE.replace('"difficulty": "EASY"', '"difficulty": "简单"')
BASE = SOURCE.replace('"title":"EASY"', '"title":"现行标题"')


class MissionDifficultyTest(unittest.TestCase):
    def test_only_difficulty_and_line_endings_unchanged(self):
        expected = BASE.replace('"difficulty": "EASY"', '"difficulty": "简单"')
        self.assertEqual(
            patch(REL, (SOURCE, OLD, SOURCE, BASE), 'EASY', '简单'), expected
        )

    def test_reject_source_stock_translation_and_overlay_drift(self):
        paths = [SOURCE, OLD, SOURCE, BASE]
        for index in range(len(paths)):
            with self.subTest(index=index):
                mismatch = paths.copy()
                mismatch[index] = (
                    mismatch[index]
                    .replace(': "EASY"', ': "MEDIUM"')
                    .replace(': "简单"', ': "中等"')
                )
                with self.assertRaisesRegex(ValueError, '字段漂移'):
                    patch(
                        REL,
                        (mismatch[0], mismatch[1], mismatch[2], mismatch[3]),
                        'EASY',
                        '简单',
                    )


if __name__ == '__main__':
    unittest.main()

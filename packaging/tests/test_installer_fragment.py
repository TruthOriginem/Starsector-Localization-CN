import tempfile
import unittest
from pathlib import Path

from ss_tool import installer


class FragmentTest(unittest.TestCase):
    def generate(self, body: str) -> str:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = root / 'settings.json'
            fragment = root / 'fragment.txt'
            settings.write_text(
                '{\n"cjkMode":true,\n"showCNTranslationCredits":true,\n'
                '# "designTypeColors":{ "错位":[9,9,9,9], },\n'
                '"nested":{"designTypeColors":{"其他":[9,9,9,9]}},\n'
                '"designTypeColors": {\n' + body + '\n},\n}\n',
                encoding='utf-8',
            )
            installer.generate_design_type_fragment(settings, fragment)
            return fragment.read_text(encoding='utf-8')

    def test_extracts_keys_not_chinese_comments(self) -> None:
        fragment = self.generate(
            '"English": [1, 2, 3, 4], # 中文注释\n'
            '# "注释": [0, 0, 0],\n'
            '"预览势力":[1, 2, 3, 4],\n'
            '"混合 A":[0, 1, 2, 255], # 说明\n'
            '"中文#键":[1, 2, 3, 4],'
        )
        self.assertNotIn('"错位"', fragment)
        self.assertNotIn('"其他"', fragment)
        self.assertNotIn('"English"', fragment)
        self.assertNotIn('"注释"', fragment)
        self.assertIn('"预览势力":[1, 2, 3, 4],', fragment)
        self.assertIn('"混合 A":[0, 1, 2, 255], # 说明', fragment)
        self.assertIn('"中文#键":[1, 2, 3, 4],', fragment)

    def test_rejects_duplicate_keys(self) -> None:
        with self.assertRaisesRegex(RuntimeError, 'palette entry'):
            self.generate('"中文": [1, 2, 3, 4],\n"中文": [4, 5, 6, 7],')

    def test_rejects_unsafe_lines(self) -> None:
        for line in (
            '"中文": [1, 2, 3, 4]',
            '"中文": [1, 2, 3],',
            '"中文": [1, 2, 3, 256],',
            '"中文": [0, 1.5, -2, 4e2],',
            '"中文": [1, 2, "3"],',
            '"中\\"文": [1, 2, 3, 4],',
            '"中文": [1, 2, 3, 4], "English": [4, 5, 6, 7],',
            '"English": [1, 2, 3, 4], "中文": [4, 5, 6, 7],',
            '"中文": [1, 2, 3, 4], "其他": [4, 5, 6, 7],',
        ):
            with (
                self.subTest(line=line),
                self.assertRaisesRegex(RuntimeError, '颜色片段校验失败'),
            ):
                self.generate(line)


if __name__ == '__main__':
    unittest.main()

"""同文常量隔离回归；可额外提供 RC8 预处理原文 Jar。"""

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from para_tranz.jar_loader.class_file import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.jar_loader.constant_table import ConstantTable
from para_tranz.jar_loader.jar_file import JavaJarFile
from para_tranz.jar_loader.test.fixtures import make_class
from para_tranz.utils.mapping import JarMapItem


class TTBlackSiteIntegrationTest(unittest.TestCase):
    def test_only_display_occurrence_is_rebuilt(self) -> None:
        self._check_rebuild('example/Test.class', make_class(), (5, 7, 9))

    def test_real_class_keeps_internal_name_in_english(self) -> None:
        path = os.environ.get('SS_TEST_RC8_PREPROCESSED_API_JAR')
        if not path:
            self.skipTest('未指定 RC8 预处理原文 Jar')
        source = Path(path)
        self.assertTrue(source.is_file(), f'集成测试需要游戏原文 Jar：{source}')
        entry = 'com/fs/starfarer/api/impl/campaign/world/TTBlackSite.class'
        with zipfile.ZipFile(source) as archive:
            raw = archive.read(entry)
        self._check_rebuild(entry, raw, (34, 716, 718))

    def _check_rebuild(
        self, entry: str, raw: bytes, indices: tuple[int, int, int]
    ) -> None:
        first, second, display = indices
        table = ConstantTable(raw)
        for c in table.get_utf8_constants_with_string_ref():
            if c.string == 'Unknown Location':
                c.string = '旧译文'
        stale = raw[:8] + table.to_bytes() + raw[table.table_end_index :]
        mapping = JarMapItem.from_dict(
            {
                'type': 'jar',
                'path': 'starfarer.api.jar',
                'class_files': [
                    {
                        'path': entry,
                        'include_strings': [{'val': 'Unknown Location', 'occurs': [2]}],
                    }
                ],
            }
        )
        row = {
            'key': f'starfarer.api.jar:{entry}#"Unknown Location":2',
            'original': 'Unknown Location',
            'translation': '未知地点',
            'stage': 1,
            'context': EXPORTED_STRING_CONTEXT_PREFIX + '文件：starfarer.api.jar\n'
            f'类：{entry}\n常量号：{display:04d}\n同值序号：2\n'
            '原始数据："Unknown Location"\n译文数据："Unknown Location"',
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, target, translations = (
                root / n for n in ('original.jar', 'target.jar', 'words.json')
            )
            for path, data in ((original, raw), (target, stale)):
                with zipfile.ZipFile(path, 'w') as archive:
                    archive.writestr(entry, data)
            translations.write_text(json.dumps([row]), encoding='utf-8')
            self.assertEqual(
                'updated',
                JavaJarFile.rebuild_jar(mapping, original, target, translations),
            )
            with zipfile.ZipFile(target) as archive:
                result = archive.read(entry)
            result_table = ConstantTable(result)
            values = {
                c.constant_index: c.string
                for c in result_table.get_utf8_constants_with_string_ref()
            }
            self.assertEqual('Unknown Location', values[first])
            self.assertEqual('Unknown Location', values[second])
            self.assertEqual('未知地点', values[display])
            self.assertEqual(
                raw[table.table_end_index :], result[result_table.table_end_index :]
            )
            self.assertEqual(
                'unchanged',
                JavaJarFile.rebuild_jar(mapping, original, target, translations),
            )

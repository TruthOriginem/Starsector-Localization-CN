import copy
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.jar_loader.class_file import JavaClassFile
from para_tranz.temporary_scripts.rc8_cutover.legacy import read_legacy


class LegacyTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'test.json'
        self.jar = 'test.jar'
        self.owner = 'example/Test.class'
        key = JavaClassFile.make_legacy_key(self.jar, self.owner, 'Text', None)
        self.row: dict = {
            'key': key,
            'original': 'Text',
            'translation': '',
            'stage': 1,
            'context': EXPORTED_STRING_CONTEXT_PREFIX
            + '文件：test.jar\n类：example/Test.class\n常量号：0005\n'
            + '原始数据："Text"\n译文数据："旧译文"',
        }
        self.entry: dict = {
            'oldKey': key,
            'original': 'Text',
            'translation': '',
            'stage': 1,
            'class': self.owner,
            'legacyUtf8Index': 5,
            'occurrence': None,
            'loads': [{'utf8Index': 5}],
            'status': 'candidate',
            'reason': 'ok',
        }
        self.report: dict = {
            'schema': 1,
            'jar': self.jar,
            'snapshot': self.path.name,
            'total': 1,
            'counts': {'candidate': 1},
            'reasons': {'ok': 1},
            'entries': [self.entry],
        }

    def read(self, rows: object | None = None) -> dict[str, dict]:
        self.path.write_text(
            json.dumps([self.row] if rows is None else rows), encoding='utf-8'
        )
        return read_legacy(self.path, self.jar, self.report)

    def test_preserves_empty_translation_stage_and_historical_context(self) -> None:
        self.assertEqual(self.read(), {self.row['key']: self.row})
        self.row['stage'] = self.entry['stage'] = -1
        self.assertEqual(self.read()[self.row['key']]['stage'], -1)

    def test_bad_stage_and_field_types(self) -> None:
        for stage in (True, 4, '1', None):
            with self.subTest(stage=stage):
                self.row['stage'] = stage
                with self.assertRaises(ValueError):
                    self.read()
        self.row['stage'] = 1
        self.row['translation'] = None
        with self.assertRaises(ValueError):
            self.read()

    def test_snapshot_report_and_identity_drift(self) -> None:
        for field, value in (
            ('original', 'changed'),
            ('translation', 'changed'),
            ('stage', 2),
            ('context', self.row['context'].replace('0005', '0006')),
            ('context', self.row['context'].replace('test.jar', 'other.jar')),
            ('key', self.row['key'] + 'x'),
        ):
            with self.subTest(field=field, value=value):
                original = self.row[field]
                self.row[field] = value
                with self.assertRaises(ValueError):
                    self.read()
                self.row[field] = original

    def test_report_evidence_drift(self) -> None:
        for field, value in (
            ('class', 'other.class'),
            ('legacyUtf8Index', True),
            ('occurrence', 0),
            ('loads', [{'utf8Index': 6}]),
        ):
            with self.subTest(field=field):
                original = self.entry[field]
                self.entry[field] = value
                with self.assertRaises(ValueError):
                    self.read()
                self.entry[field] = original
        self.report['jar'] = 'other.jar'
        with self.assertRaises(ValueError):
            self.read()

    def test_duplicate_missing_and_extra_keys(self) -> None:
        with self.assertRaises(ValueError):
            self.read([self.row, self.row])
        self.report['entries'].append(copy.deepcopy(self.entry))
        self.report['total'] = 2
        with self.assertRaises(ValueError):
            self.read()
        self.report['entries'].pop()
        self.report['total'] = 1
        self.report['entries'][0]['oldKey'] = 'other'
        with self.assertRaises(ValueError):
            self.read()

    def test_missing_report_field_and_bad_statistics(self) -> None:
        del self.entry['occurrence']
        with self.assertRaises(ValueError):
            self.read()
        self.entry['occurrence'] = None
        self.report['counts'] = {'candidate': 2}
        with self.assertRaises(ValueError):
            self.read()

    def test_context_original_and_version_drift(self) -> None:
        context = self.row['context']
        for changed in (
            context.replace('原始数据："Text"', '原始数据："Wrong"'),
            context.replace('词条格式：v2', '词条格式：v3'),
            context.replace('常量号：0005', '常量号：0000'),
        ):
            with self.subTest(context=changed):
                self.row['context'] = changed
                with self.assertRaises(ValueError):
                    self.read()

    def test_duplicate_json_members(self) -> None:
        self.path.write_text('[{"key":"a","key":"b"}]', encoding='utf-8')
        with self.assertRaises(ValueError):
            read_legacy(self.path, self.jar, self.report)


if __name__ == '__main__':
    unittest.main()

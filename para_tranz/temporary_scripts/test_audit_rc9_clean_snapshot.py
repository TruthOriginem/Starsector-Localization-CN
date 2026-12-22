"""Contract tests for the offline RC9 snapshot comparison."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts import audit_rc9_clean_snapshot as audit


class CompareSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='audit-snapshot-')
        self.addCleanup(self.temporary.cleanup)
        self.snapshot = Path(self.temporary.name)
        self.first = {
            'key': 'rule/alpha',
            'original': 'Line 1\n路径 C:\\new\\test "quoted" {token} %s',
            'translation': '第一行\n反斜杠：\\n；引号："',
            'stage': 2,
            'context': '位置 / A，<tag> & $name',
        }
        self.second = {
            'key': 'rule/beta',
            'original': 'shared source',
            'translation': '新译文',
            'stage': 1,
            'context': 'route B',
        }
        self.expected = {
            'nested/rules.json': {
                self.first['key']: self.first,
                self.second['key']: self.second,
            },
            'other.json': {
                'other': {
                    'key': 'other',
                    'original': 'shared source',
                    'translation': '另一处',
                    'stage': 0,
                    'context': 'route C',
                }
            },
        }
        self.write_expected()

    def write_json(self, relative, value):
        path = self.snapshot / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')

    def write_expected(self):
        for relative, records in self.expected.items():
            self.write_json(relative, list(records.values()))

    def assert_difference(self, expected=None):
        result = audit.compare_snapshot(
            self.expected if expected is None else expected, self.snapshot
        )
        self.assertIsInstance(result, list)
        self.assertTrue(result)
        self.assertTrue(all(isinstance(item, dict) for item in result))

    def test_equal_ignores_record_order_and_preserves_special_characters(self):
        self.write_json('nested/rules.json', [self.second, self.first])
        self.assertEqual([], audit.compare_snapshot(self.expected, self.snapshot))

    def test_missing_and_extra_files_and_keys(self):
        cases = ('missing file', 'extra file', 'missing key', 'extra key')
        for case in cases:
            with self.subTest(case=case):
                self.write_expected()
                extra = self.snapshot / 'extra.json'
                extra.unlink(missing_ok=True)
                if case == 'missing file':
                    (self.snapshot / 'other.json').unlink()
                elif case == 'extra file':
                    self.write_json('extra.json', [self.first])
                elif case == 'missing key':
                    self.write_json('nested/rules.json', [self.first])
                else:
                    extra_record = dict(self.first, key='extra')
                    self.write_json(
                        'nested/rules.json', [self.first, self.second, extra_record]
                    )
                self.assert_difference()

    def test_each_field_difference_and_same_source_stale_state(self):
        changes = {
            'key': 'changed-key',
            'original': 'changed source',
            'translation': '旧译文',
            'stage': 0,
            'context': 'old context',
        }
        for field, value in changes.items():
            with self.subTest(field=field):
                changed = dict(self.second, **{field: value})
                self.write_json('nested/rules.json', [self.first, changed])
                self.assert_difference()

    def test_same_source_records_routed_to_wrong_files(self):
        other = self.expected['other.json']['other']
        self.write_json('nested/rules.json', [self.first, other])
        self.write_json('other.json', [self.second])
        self.assert_difference()

    def test_invalid_snapshot_records_raise_value_error(self):
        cases = {
            'duplicate keys': [self.first, self.first],
            'object instead of array': {'key': self.first},
            'non-object record': ['record'],
            'boolean stage': [dict(self.first, stage=True)],
            'string stage': [dict(self.first, stage='2')],
            'null original': [dict(self.first, original=None)],
            'non-string key': [dict(self.first, key=123)],
            'missing field': [{k: v for k, v in self.first.items() if k != 'context'}],
            'extra property': [dict(self.first, unexpected='value')],
        }
        for name, value in cases.items():
            with self.subTest(case=name):
                self.write_json('nested/rules.json', value)
                with self.assertRaises(ValueError):
                    audit.compare_snapshot(self.expected, self.snapshot)

    def test_duplicate_json_property_raises_value_error(self):
        path = self.snapshot / 'nested/rules.json'
        path.write_text(
            '[{"key":"a","key":"b","original":"o",'
            '"translation":"t","stage":0,"context":"c"}]',
            encoding='utf-8',
        )
        with self.assertRaises(ValueError):
            audit.compare_snapshot(self.expected, self.snapshot)

    def test_invalid_expected_raises_value_error(self):
        cases = {'empty reference': {}}
        for label, mutate in (
            ('boolean stage', lambda record: record.update(stage=True)),
            ('missing field', lambda record: record.pop('context')),
            ('extra property', lambda record: record.update(extra=1)),
            ('mismatched key', lambda record: record.update(key='wrong')),
        ):
            value = copy.deepcopy(self.expected)
            mutate(value['nested/rules.json']['rule/alpha'])
            cases[label] = value
        for name, expected in cases.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                audit.compare_snapshot(expected, self.snapshot)

    def test_comparison_does_not_write_to_snapshot_or_mutate_expected(self):
        before_expected = copy.deepcopy(self.expected)
        before = {
            path.relative_to(self.snapshot): path.read_bytes()
            for path in self.snapshot.rglob('*')
            if path.is_file()
        }
        audit.compare_snapshot(self.expected, self.snapshot)
        after = {
            path.relative_to(self.snapshot): path.read_bytes()
            for path in self.snapshot.rglob('*')
            if path.is_file()
        }
        self.assertEqual(before, after)
        self.assertEqual(before_expected, self.expected)


class ExtractTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core, self.seed, self.out = [
            Path(temp.name, sub).resolve() for sub in ('core', 'seed', 'out')
        ]
        for root in (self.core, self.seed, self.out):
            root.mkdir()
        for root, label in ((self.core, 'Name'), (self.seed, '名称')):
            for name, body in {
                'table.csv': f'id,name\nentry,{label}\n',
                'one/a.txt': label,
                'two/a.txt': label,
                'one/item.json': json.dumps({'name': label}, ensure_ascii=False),
                'Thing.java': f'class Thing {{ String s = "{label}"; }}',
            }.items():
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(body, encoding='utf-8')
        self.items = [
            audit.CsvMapItem('csv', 'table.csv', 'id', ['name']),
            audit.TxtMapItem('txt', '*/a.txt', 'texts.json'),
            audit.JsonMapItem('json', '*/item.json', ['$.name']),
            audit.JavaMapItem('java', 'Thing.java', ['Name']),
        ]
        for key, value in {
            'SOURCE_COUNTS': {'txt': 2, 'csv': 1, 'java': 1, 'json': 1},
            'GROUPS': 4,
            'TERMS': 5,
            'PARA_TRANZ_MAP': self.items,
        }.items():
            self.enterContext(patch.object(audit, key, value))

    def test_explicit_inputs_glob_shared_group_and_stage(self):
        ref = audit.extract(self.core, self.seed, self.items)
        self.assertEqual(
            set(ref), {'table.json', 'texts.json', 'one/item.json', 'Thing.json'}
        )
        self.assertEqual(set(ref['texts.json']), {'one/a.txt', 'two/a.txt'})
        for group, entries in ref.items():
            for row in entries.values():
                self.assertEqual(
                    (row['original'], row['translation'], row['stage']),
                    ('Name', '名称', 1),
                )
            path = self.out / group
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(list(entries.values())), encoding='utf-8')
        report = audit.audit(self.core, self.seed, self.out)
        self.assertFalse(report['authorizeWrite'])
        self.assertEqual(report['differences'], [])
        java = list(ref['Thing.json'].values())[0]
        (self.out / 'Thing.json').write_text(
            json.dumps([dict(java, stage=5)]), encoding='utf-8'
        )
        delta = audit.audit(self.core, self.seed, self.out)['differences']
        self.assertEqual(
            delta, [{'file': 'Thing.json', 'key': java['key'], 'fields': ['stage']}]
        )

    def test_same_id_script_rollback_even_when_the_old_value_is_empty(self):
        item = audit.CsvMapItem('csv', audit.RULES.as_posix(), 'id', ['script'])
        old = self.core / 'old.csv'
        src, dst = self.core / audit.RULES, self.seed / audit.RULES
        for path in (src, dst):
            path.parent.mkdir(parents=True)
            path.write_text('id,script\na,Current\nb,New\n', encoding='utf-8')
        old.write_text('id,script\na,Previous\nb,\n', encoding='utf-8')
        self.enterContext(patch.object(audit, 'RC8_RULES', old))
        self.enterContext(patch.object(audit, 'RULE_COUNTS', (2, 2, 2)))
        audit._loader(item, audit.RULES, src, dst)
        for key, body in [('a', 'a,Previous\nb,New'), ('b', 'a,Current\nb,')]:
            dst.write_text(f'id,script\n{body}\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, f'退回 RC8：{key}'):
                audit._loader(item, audit.RULES, src, dst)
        dst.write_text('id,script\nb,New\na,Current\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '顺序变化'):
            audit._loader(item, audit.RULES, src, dst)
        with self.assertRaisesRegex(ValueError, '规则范围'):
            audit._loader(item, audit.RULES, old, old)

    def test_no_partial_extraction_or_leaked_warning_handler(self):
        before = audit.JavaSourceFile.logger.handlers.copy()
        for item, index in [
            (audit.JavaMapItem('java', 'Thing.java', ['Name', 'missing']), 3),
            (audit.JsonMapItem('json', '*/item.json', ['$.name', '$[bad]']), 2),
        ]:
            with self.subTest(item=item):
                items = self.items.copy()
                items[index] = item
                with self.assertRaisesRegex(ValueError, '提取告警'):
                    audit.extract(self.core, self.seed, items)
        self.assertEqual(audit.JavaSourceFile.logger.handlers, before)

    def test_unmapped_file_java_drift_and_missing_csv_row(self):
        for file, body, reason in [
            ('extra.txt', '', '映射外'),
            ('Thing.java', 'class Thing { String s = "X" + "Name"; }', 'Java'),
            ('table.csv', 'id,name\nentry,Name\nsecond,Other\n', '提取告警'),
        ]:
            with self.subTest(file=file):
                path = self.seed / file
                backup = path.read_bytes() if path.exists() else None
                path.write_text(body, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, reason):
                    audit.extract(self.core, self.seed, self.items)
                if backup is None:
                    path.unlink()
                else:
                    path.write_bytes(backup)

    def test_missing_duplicated_malformed_and_overlapping_inputs(self):
        with self.assertRaises(ValueError):
            audit.audit(self.core, self.seed, self.seed)
        for bad in [
            self.items[:-1],
            self.items + self.items[:1],
            [audit.TxtMapItem('txt', 'missing/*.txt')],
            [audit.TxtMapItem('txt', '../other.txt')],
            [audit.TxtMapItem('txt', '*/a.txt', '../bad.json')],
        ]:
            with self.subTest(items=bad), self.assertRaises(ValueError):
                audit.extract(self.core, self.seed, bad)
        (self.seed / 'one/item.json').write_text('not valid', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'JsonFile|JSON'):
            audit.extract(self.core, self.seed, self.items)
        (self.seed / 'one/a.txt').unlink()
        with self.assertRaisesRegex(ValueError, '输入缺失'):
            audit.extract(self.core, self.seed, self.items)


if __name__ == '__main__':
    unittest.main()

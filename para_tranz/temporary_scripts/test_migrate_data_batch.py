import unittest

from para_tranz.temporary_scripts.migrate_data_batch import (
    Candidate,
    ReviewRequired,
    materialize,
)
from para_tranz.utils.mapping import CsvMapItem, JavaMapItem, JsonMapItem, TxtMapItem


class DataBatchTest(unittest.TestCase):
    def test_csv_only_replaces_the_target_field(self):
        path = 'example.csv'
        item = CsvMapItem('csv', path, ['id', 'variant'], ['name'])
        old = 'id,variant,name,action\r\nx,a,Name,keep\r\ny,b,Name,old\r\n'
        zh = 'id,variant,name,action\nx,a,"带逗号, 的名称",legacy\ny,b,Name,old\n'
        new = (
            'id,variant,name,action\r\n#comment,,,\r\n'
            'y,b,Name,revised\r\nx,a,Name,new\r\n'
        )
        key = "example.csv#('x', 'a')$name"
        row = Candidate(
            'csv',
            path,
            key,
            'same_key_same_source_candidate',
            'Name',
            '带逗号, 的名称',
            'Name',
        )
        result, written, held = materialize(old, zh, new, path, item, [row])
        self.assertEqual(result, new.replace('Name,new', '"带逗号, 的名称",new'))
        self.assertEqual(written, [key])
        self.assertFalse(held)

    def test_csv_rejects_duplicate_anchors(self):
        path = 'example.csv'
        item = CsvMapItem('csv', path, 'id', ['name'])
        duplicate = 'id,name\nx,One\nx,Two\n'
        with self.assertRaisesRegex(ReviewRequired, '重复 CSV 定位键'):
            materialize(duplicate, duplicate, duplicate, path, item, [])

    def test_alexson_keeps_comments_and_nonstandard_delimiters(self):
        path = 'example.json'
        item = JsonMapItem('json', path, ['$.items[*].name'])
        old = (
            '{\r\n# "keep"\r\n items:[{id:a; name:"Name"}, {id:b; name:"Name"},],\r\n}'
        )
        zh = old.replace('id:a; name:"Name"', 'id:a; name:"名称"').replace('\r\n', '\n')
        key = f'{path}$.items[0].name'
        row = Candidate(
            'json', path, key, 'unchanged_file_candidate', 'Name', '名称', 'Name'
        )
        result, written, held = materialize(old, zh, old, path, item, [row])
        self.assertEqual(result, old.replace('id:a; name:"Name"', 'id:a; name:"名称"'))
        self.assertEqual(written, [key])
        self.assertFalse(held)
        result, written, held = materialize(
            old, zh.replace('id:a', 'id:c'), old, path, item, [row]
        )
        self.assertEqual(result, old)
        self.assertEqual(written, [])
        self.assertIn(key, held)

    def test_java_verifies_source_and_does_not_change_other_literals(self):
        path = 'Example.java'
        item = JavaMapItem('java', path, ['UI'])
        old = 'class Example { String label="UI", internal="id"; }\r\n'
        zh = 'class Example { String label="界面", internal="旧ID"; }\n'
        key = 'Example.java#"UI"'
        row = Candidate(
            'java', path, key, 'unchanged_file_candidate', 'UI', '界面', 'UI'
        )
        result, written, held = materialize(old, zh, old, path, item, [row])
        self.assertEqual(result, old.replace('"UI"', '"界面"'))
        self.assertEqual(written, [key])
        self.assertFalse(held)
        with self.assertRaisesRegex(ReviewRequired, '源码不一致'):
            materialize(
                old, zh.replace('String label', 'String other'), old, path, item, [row]
            )

    def test_txt_preserves_literal_escapes_and_validates_audit_values(self):
        path = 'text.txt'
        item = TxtMapItem('txt', path)
        old = 'original\\ntext\r\n'
        zh = '中文\\n文本\r\n'
        row = Candidate(
            'txt',
            path,
            path,
            'unchanged_file_candidate',
            'original\ntext\n',
            '中文\n文本\n',
            'original\ntext\n',
        )
        self.assertEqual(materialize(old, zh, old, path, item, [row]), (zh, [path], {}))
        result, written, held = materialize(old, '其他译文', old, path, item, [row])
        self.assertEqual(result, old)
        self.assertEqual(written, [])
        self.assertIn(path, held)

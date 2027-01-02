"""排序键仅来自当前原版位置，附注与链接不参与排序。"""

import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from para_tranz.config import CONTEXT_HEADER, require_sort_key, text_context
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.jar_loader import v3_context
from para_tranz.jar_loader.v3_context import DisplayNames
from para_tranz.java_loader.java_file import JavaSourceFile
from para_tranz.json_loader.json_file import JsonFile, _parse_exact_path
from para_tranz.txt_loader.txt_file import TxtFile
from para_tranz.version import GAME_VERSION
from ss_tool import migration, review_groups, texts
from ss_tool.paths import REPO_ROOT
from ss_tool.snapshots import check_snapshot


class TextOrderTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.src = self.root / 'source'

    def test_csv_mapping_uses_all_columns_even_when_cells_are_empty(self):
        self.src.write_bytes(b'id,script,text,options\n#skip,,,\na,S,,O\nb,B,T,Y\n')
        mapping = {item['path']: item for item in texts._mapping(REPO_ROOT)}
        for name in (
            'data/campaign/rules.csv',
            'data/campaign/rules/askoniaCrisis2.csv',
        ):
            item = mapping[name]
            path = Path(name)
            self.assertEqual(item['text_column_names'], ['text', 'options', 'script'])
            csv = CsvFile(path, 'id', item['text_column_names'], self.src, self.src)
            orders = {
                s.original: require_sort_key(s.context)
                for s in csv.get_strings()
                if s.original
            }
            prefix = (
                'csv ' + path.relative_to('data').with_suffix('').as_posix().lower()
            )
            self.assertEqual(orders['O'], prefix + '.00002.02')
            self.assertEqual(orders['S'], prefix + '.00002.03')
            self.assertEqual(sorted(orders, key=orders.__getitem__), list('OSTYB'))

    def test_json_only_pads_real_indexes_and_preserves_key_suffix(self):
        self.src.write_text('{}', encoding='utf-8')
        obj = JsonFile('data/Dir/A_B.faction', [], self.src, self.src)
        path = '$.foo12[10][2]["name[3].4"]["10"]'
        self.assertEqual(_parse_exact_path(path), ['foo12', 10, 2, 'name[3].4', '10'])
        context = obj._generate_context(path, True)
        self.assertEqual(
            require_sort_key(context),
            'json dir/a-b.faction$.foo12[0010][0002]["name[3].4"]["10"]#key',
        )
        self.assertIn('数据路径：' + path + '\n', context)
        with self.assertRaisesRegex(ValueError, '溢出'):
            obj._generate_context('$[10000]')

    def test_java_source_position_and_txt_path_are_local(self):
        self.src.write_text('f("First", "Second");', encoding='utf-8')
        for values in (['Second'], ['First', 'Second']):
            java = JavaSourceFile(
                'data/A_B/Test.java',
                [*values],
                original_path=self.src,
                translation_path=self.src,
            )
            context = java.get_strings()[-1].context.replace('\n', '\r\n')
            self.assertEqual(require_sort_key(context), 'java a-b/test.0001')
            parsed = java.parse_java_string_context(context)
            self.assertEqual((parsed.source_index, parsed.original), (1, 'Second'))
        txt = TxtFile(r'data\A_B\Info.TXT', self.src, self.src)
        self.assertEqual(
            require_sort_key(txt.get_strings()[0].context), 'txt a-b/info.txt'
        )

    def test_only_second_line_is_machine_owned(self):
        tail = '\r\n\r\n人工  \n排序键：按语境核对\r\n'
        order = 'csv sample.00001.02'
        expected = CONTEXT_HEADER + '\r\n排序键：' + order + tail
        for old in ('', '\r\n排序键：csv sample.00011.01'):
            before = '版本：0.98a-RC8 词条格式：v2' + old + tail
            self.assertEqual(text_context(before, order), expected)
        self.assertEqual(text_context(expected, order), expected)
        for value in (
            '手写',
            'csv sample.00001.00',
            'txt data/file.txt 备注',
            'json a.json$.b[1]',
            'java test.00000',
            'api bad',
        ):
            before = CONTEXT_HEADER + '\n排序键：' + value + tail
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, '排序键'),
            ):
                text_context(before, order)

    def test_snapshot_accepts_missing_but_rejects_duplicate_keys(self):
        rows = [
            dict(key=k, original=k, translation='', stage=0, context=CONTEXT_HEADER)
            for k in 'ab'
        ]
        path = self.root / 'file.json'
        path.write_text(json.dumps(rows), encoding='utf-8')
        self.assertEqual(check_snapshot(self.root), 2)
        for row in rows:
            row['context'] = text_context('', 'txt a.txt')
        path.write_text(json.dumps(rows), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '排序键重复'):
            check_snapshot(self.root)

    def test_migration_refreshes_source_and_merges_notes_before_target_link(self):
        for order, source in (
            ('csv a.00001.01', '文件：a.csv\n行：00001'),
            (
                'json a.json$.name#key',
                '源文件：a.json\n数据路径：$.name\n（词条内容为json key值）',
            ),
            (
                'java a.0001',
                '文件：a.java\n源码序号：1\n同值序号：0\n原始数据："X"\n译文数据："Y"',
            ),
            ('txt a.txt', '源文件：a.txt'),
        ):
            note = '\r\n\r\n保留  \n排序键：人工行\r\n共用'
            before = (CONTEXT_HEADER + '\n' + source.replace('00001', '00002')).replace(
                '\n', '\r\n'
            ) + note
            old = [
                dict(
                    key='a',
                    original='X',
                    translation='Y',
                    stage=1,
                    context=review_groups.render(before, 'recent-unrest'),
                )
            ]
            target = text_context(source, order)
            current = [
                dict(
                    key='a',
                    original='X',
                    context=review_groups.render(
                        target + '\n共用\n新增', 'recent-unrest', 21794
                    ),
                )
            ]
            changes = migration.plan(old, current, questions={'a': '确认'})
            after = migration.apply(old, changes)
            value = after[0]['context']
            self.assertEqual(
                value,
                review_groups.render(
                    target.replace('\n', '\r\n') + note + '\n新增\n疑问说明：确认',
                    'recent-unrest',
                    21794,
                ),
            )
            self.assertEqual(
                migration.plan(after, current, questions={'a': '确认'}), []
            )
            self.assertEqual(migration.apply(after, changes, reverse=True), old)


class JarOrderTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.jar = 'starfarer_obf.jar'
        folder = root / GAME_VERSION / 'windows/display'
        folder.mkdir(parents=True)
        (folder / (self.jar + '.tiny')).write_text(
            'tiny\t2\t0\tobf\tintermediary\n', encoding='utf-8'
        )
        self.names = DisplayNames(root, GAME_VERSION, self.jar)

    def test_method_identity_and_two_levels(self):
        def digest(s):
            return hashlib.sha256(s.encode('utf-8')).hexdigest()[:6]

        def order(owner, method='Ô', desc='(I)V', n=0):
            return self.names._sort_key('key', owner, method, desc, n)

        base = 'game.pkg.A'
        prefix = f'obf {digest("game.pkg")}.{digest("A")}.'
        self.assertEqual(
            order(base), prefix + '0000.0000.' + digest('Ô\0(I)V') + ':0000'
        )
        self.assertNotEqual(order(base), order(base, 'O'))
        self.assertNotEqual(order(base), order(base, desc='(J)V'))
        self.assertTrue(
            order(base + '$10$Inner', n=9999).startswith(
                prefix + '0010.n' + digest('Inner') + '.'
            )
        )
        self.assertLess(order(base + '$2'), order(base + '$10'))
        for name, n in (('A$10000', 0), ('A$1$2$3', 0), ('A', 10000), ('A', -1)):
            with self.assertRaisesRegex(ValueError, '溢出'):
                order(name, n=n)

    def test_detects_collisions_even_when_ordinals_differ(self):
        with patch.object(v3_context, '_digest', return_value='aaaaaa'):
            self.names._sort_key('k', 'p.C$A', 'm', '()V', 1)
            for level, owner, method, n in [
                ('包', 'q.C$A', 'm', 2),
                ('顶级类', 'p.D$A', 'm', 2),
                ('实际类', 'p.C$B', 'm', 2),
                ('方法', 'p.C$A', 'n', 2),
                ('词条', 'p.C$A', 'm', 1),
            ]:
                with self.assertRaisesRegex(ValueError, level + '排序键碰撞'):
                    self.names._sort_key('k2', owner, method, '()V', n)

    def test_mixed_newlines_and_malformed_sort_line(self):
        key = self.jar + '#000001'
        old = CONTEXT_HEADER + '\r\n中间名：starfarer_obf.C#m\n原始名：game.A.m'
        notes = '\r\n\r\n附注  \n排序键：手工'
        line = '排序键：obf 012abc.012abc.0000.0000.012abc:0001'
        current = old.replace('\r\n', '\n' + line + '\n')
        expected = old.replace('\r\n', '\r\n' + line + '\r\n') + notes
        for before in (old + notes, expected, expected.replace(':0001', ':0002')):
            self.assertEqual(
                v3_context.merge_context(key, current, {'context': before}), expected
            )
        with self.assertRaisesRegex(ValueError, '排序键'):
            v3_context.merge_context(
                key, current, {'context': expected.replace(line, '排序键：手写')}
            )

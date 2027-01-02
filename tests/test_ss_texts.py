import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.config import CONTEXT_HEADER, require_sort_key
from para_tranz.utils.util import DataFile
from ss_tool.paths import RepoPaths
from ss_tool.snapshots import check_snapshot
from ss_tool.texts import (
    _extracted,
    _group,
    export_texts,
    render_texts,
    text_inputs,
)
from tests.fixtures import copy_exclusions

_SORT = {
    'data/test.json': 'csv test.00001.01',
    'combined.json': 'json test.json$.name',
    'text.json': 'txt test.txt',
    'data/Code.json': 'java code.0000',
}


class TextsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.game = self.root / 'game'
        self.core = self.game / 'starsector-core'
        self.loc = self.root / 'localization'
        self.snapshot = RepoPaths(self.repo).snapshot
        self.dest = self.root / 'dest'
        self.mapping = [
            {
                'type': 'csv',
                'path': 'data/test.csv',
                'id_column_name': 'id',
                'text_column_names': ['name'],
            },
            {
                'type': 'json',
                'path': 'data/*.json',
                'text_paths': ['$.name'],
                'combined_output': 'combined.json',
            },
            {'type': 'txt', 'path': 'data/*.txt', 'combined_output': 'text.json'},
            {'type': 'java', 'path': 'data/Code.java', 'include_strings': ['Hello']},
        ]
        path = self.repo / 'para_tranz/para_tranz_map.json'
        path.parent.mkdir(parents=True)
        self.exclusions = copy_exclusions(self.repo)
        path.write_text(json.dumps(self.mapping), encoding='utf-8')
        for path, content in {
            'data/test.csv': 'id,name\na,Hello\n',
            'data/test.json': '{"name":"Hello"}',
            'data/test.txt': 'Hello',
            'data/Code.java': 'class Test { String x = "Hello"; }',
        }.items():
            for root in (self.core, self.loc):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding='utf-8')
        self._seed_snapshot()

    def test_unknown_mapping_type_cannot_silently_drop_entries(self):
        path = self.repo / 'para_tranz/para_tranz_map.json'
        path.write_text(
            json.dumps([{'type': 'unknown', 'path': 'test'}]), encoding='utf-8'
        )
        with self.assertRaisesRegex(ValueError, '未知文本映射类型'):
            text_inputs(self.repo)

    def _seed_snapshot(self):
        for name, files in _group(self.repo, self.game, self.loc).items():
            entries = [
                entry for _, entry in _extracted(files, self.exclusions).values()
            ]
            for entry in entries:
                entry.translation = ''
            DataFile.write_json_strings(self.snapshot / name, entries)

    def test_snapshot_and_render_reject_new_zero_width_spaces(self):
        path = self.snapshot / 'data/test.json'
        rows = json.loads(path.read_text(encoding='utf-8'))
        rows[0].update(translation='甲\u200b乙\u200b\u200b', stage=1)
        path.write_text(json.dumps(rows), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, r'U\+200B × 3'):
            check_snapshot(self.snapshot)
        with self.assertRaisesRegex(ValueError, r'U\+200B × 3'):
            render_texts(self.repo, self.game, self.snapshot, self.dest)
        self.assertFalse((self.dest / 'data/test.csv').exists())
        rows[0]['stage'] = 0
        path.write_text(json.dumps(rows), encoding='utf-8')
        with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
            check_snapshot(self.snapshot)
            render_texts(self.repo, self.game, self.snapshot, self.dest)
        self.assertEqual(len(logs.output), 2)
        self.assertIn(
            'Hello', (self.dest / 'data/test.csv').read_text(encoding='utf-8')
        )

    def test_draft_renders_original_and_exports_preserved_metadata(self):
        self.assertIn('starsector-core/data/*.txt', text_inputs(self.repo))
        for path in self.snapshot.rglob('*.json'):
            entries = json.loads(path.read_text(encoding='utf-8'))
            for entry in entries:
                entry.update(translation='你好', stage=0, context='保留备注')
            path.write_text(json.dumps(entries, ensure_ascii=False), encoding='utf-8')
        self.dest.mkdir()
        (self.dest / 'settings.json').write_text('保留', encoding='utf-8')
        render_texts(self.repo, self.game, self.snapshot, self.dest)
        for name in (
            'data/test.csv',
            'data/test.json',
            'data/test.txt',
            'data/Code.java',
        ):
            self.assertIn('Hello', (self.dest / name).read_text(encoding='utf-8'))
        self.assertEqual(
            (self.dest / 'settings.json').read_text(encoding='utf-8'), '保留'
        )
        out = self.root / 'export'
        export_texts(self.repo, self.game, self.snapshot, self.dest, out)
        for path in out.rglob('*.json'):
            entry = json.loads(path.read_text(encoding='utf-8'))[0]
            self.assertEqual(
                (entry['translation'], entry['stage'], entry['context']),
                (
                    '你好',
                    0,
                    f'{CONTEXT_HEADER}\n排序键：{_SORT[path.relative_to(out).as_posix()]}\n保留备注',
                ),
            )

    def test_stock_quotes_survive_fallback_but_translated_quotes_are_rejected(self):
        (self.core / 'data/test.csv').write_text(
            'id,name\na,“Hello”\n', encoding='utf-8'
        )
        path = self.snapshot / 'data/test.json'
        (row,) = json.loads(path.read_text(encoding='utf-8'))
        row.update(original='“Hello”', translation='“你好”', stage=0)
        path.write_text(json.dumps([row]), encoding='utf-8')
        render_texts(self.repo, self.game, self.snapshot, self.dest)
        self.assertIn(
            '“Hello”', (self.dest / 'data/test.csv').read_text(encoding='utf-8')
        )
        path.write_text(json.dumps([dict(row, stage=1)]), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '中文引号'):
            render_texts(self.repo, self.game, self.snapshot, self.dest)

    def test_rejects_mismatched_original(self):
        path = self.snapshot / 'text.json'
        entries = json.loads(path.read_text(encoding='utf-8'))
        entries[0]['original'] = 'stale'
        path.write_text(json.dumps(entries), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '原文不匹配'):
            render_texts(self.repo, self.game, self.snapshot, self.dest)

    def test_empty_translation_restores_original_and_hidden_stage_is_used(self):
        for path in self.snapshot.rglob('*.json'):
            entries = json.loads(path.read_text(encoding='utf-8'))
            for entry in entries:
                entry.update(
                    translation='' if path.name == 'text.json' else '译文', stage=-1
                )
            path.write_text(json.dumps(entries, ensure_ascii=False), encoding='utf-8')
        render_texts(self.repo, self.game, self.snapshot, self.dest)
        self.assertEqual(
            (self.dest / 'data/test.txt').read_text(encoding='utf-8'), 'Hello'
        )
        self.assertIn('译文', (self.dest / 'data/test.csv').read_text(encoding='utf-8'))

    def test_roundtrip_all_loaders_and_stages(self):
        for stage in (-1, 0, 1, 2, 3, 5, 9):
            for translation in ('', ' ', 'Hello', '译文'):
                with self.subTest(stage=stage, translation=translation):
                    for path in self.snapshot.rglob('*.json'):
                        entries = json.loads(path.read_text(encoding='utf-8'))
                        for entry in entries:
                            entry.update(
                                translation=translation,
                                stage=stage,
                                context=CONTEXT_HEADER
                                + '\n排序键：'
                                + _SORT[path.relative_to(self.snapshot).as_posix()]
                                + '\n备注',
                            )
                        path.write_text(
                            json.dumps(entries, ensure_ascii=False), encoding='utf-8'
                        )
                    render_texts(self.repo, self.game, self.snapshot, self.dest)
                    expected_value = (
                        translation
                        if (stage != 0 and translation) or stage in (1, 5)
                        else 'Hello'
                    )
                    self.assertEqual(
                        (self.dest / 'data/test.txt').read_text(encoding='utf-8'),
                        expected_value,
                    )
                    self.assertEqual(
                        json.loads(
                            (self.dest / 'data/test.json').read_text(encoding='utf-8')
                        )['name'],
                        expected_value,
                    )
                    with (self.dest / 'data/test.csv').open(
                        encoding='utf-8', newline=''
                    ) as f:
                        self.assertEqual(
                            next(csv.DictReader(f))['name'], expected_value
                        )
                    self.assertIn(
                        f'"{expected_value}"',
                        (self.dest / 'data/Code.java').read_text(encoding='utf-8'),
                    )
                    out = self.root / 'export'
                    export_texts(self.repo, self.game, self.snapshot, self.dest, out)
                    for path in self.snapshot.rglob('*.json'):
                        actual = json.loads(
                            (out / path.relative_to(self.snapshot)).read_text(
                                encoding='utf-8'
                            )
                        )
                        expected = json.loads(path.read_text(encoding='utf-8'))
                        self.assertEqual(actual, expected)

    def test_v3_context_across_loaders_preserves_source_and_notes(self):
        header = '版本：0.98.5a-RC10/v3'
        expected = {}
        for path in self.snapshot.rglob('*.json'):
            (row,) = json.loads(path.read_text(encoding='utf-8'))
            first, order, source = row['context'].split('\n', 2)
            self.assertEqual(
                require_sort_key(row['context']),
                _SORT[path.relative_to(self.snapshot).as_posix()],
            )
            self.assertEqual(first, header)
            tail = '\r\n' + source + '\n备注：保留下一行\n版本：0.98-RC8 词条格式：v2'
            row['context'] = '版本：0.98.5a-RC10 词条格式：v2' + tail
            path.write_text(json.dumps([row]), encoding='utf-8')
            expected[path.relative_to(self.snapshot)] = header + '\r\n' + order + tail
        render_texts(self.repo, self.game, self.snapshot, self.dest)
        out = self.root / 'export'
        export_texts(self.repo, self.game, self.snapshot, self.dest, out)
        for rel, context in expected.items():
            (row,) = json.loads((out / rel).read_text(encoding='utf-8'))
            self.assertEqual(row['context'], context)

    def test_export_uses_isolated_snapshot_and_protects_it(self):
        snapshot = self.snapshot.rename(self.root / 'isolated')
        self._seed_snapshot()
        path = snapshot / 'text.json'
        (row,) = json.loads(path.read_text(encoding='utf-8'))
        row.update(translation='草稿', stage=0, context='独立备注')
        path.write_text(json.dumps([row]), encoding='utf-8')
        out = self.root / 'export'
        export_texts(self.repo, self.game, snapshot, self.loc, out)
        (actual,) = json.loads((out / 'text.json').read_text(encoding='utf-8'))
        self.assertEqual(
            actual,
            dict(row, context=CONTEXT_HEADER + '\n排序键：txt test.txt\n独立备注'),
        )
        with self.assertRaisesRegex(ValueError, '词条快照'):
            export_texts(self.repo, self.game, snapshot, self.loc, snapshot)

    def test_staged_refresh_and_export_preserve_raw_newlines(self):
        path = self.snapshot / 'data/test.json'
        (row,) = json.loads(path.read_bytes())
        row.update(
            translation=r'甲\n\n乙',
            stage=1,
            id=7,
            context=CONTEXT_HEADER + '\r\n排序键：csv test.00002.02\r\n备注',
        )
        path.write_text(json.dumps([row]), encoding='utf-8')
        render_texts(
            self.repo, self.game, self.snapshot, self.dest, refresh_project=3489
        )
        row['context'] = CONTEXT_HEADER + '\r\n排序键：csv test.00001.01\r\n备注'
        self.assertEqual(json.loads(path.read_bytes()), [row])
        out = self.root / 'export'
        export_texts(self.repo, self.game, self.snapshot, self.dest, out)
        row.pop('id')
        self.assertEqual(json.loads((out / 'data/test.json').read_bytes()), [row])

    def test_export_rejects_snapshot_drift(self):
        path = self.snapshot / 'text.json'
        entries = json.loads(path.read_text(encoding='utf-8'))
        for changed, message in (
            ([], '清单不匹配'),
            ([dict(entries[0], original='stale')], '原文不匹配'),
            (entries + [dict(entries[0], key='extra')], '清单不匹配'),
        ):
            with self.subTest(message=message, changed=changed):
                path.write_text(json.dumps(changed), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, message):
                    export_texts(
                        self.repo,
                        self.game,
                        self.snapshot,
                        self.loc,
                        self.root / 'export',
                    )

    def test_export_distinguishes_restored_original_from_confirmed_empty(self):
        for path in self.snapshot.rglob('*.json'):
            entries = json.loads(path.read_text(encoding='utf-8'))
            for entry in entries:
                entry.update(translation='', stage=5)
            path.write_text(json.dumps(entries), encoding='utf-8')
        out = self.root / 'export'
        export_texts(self.repo, self.game, self.snapshot, self.loc, out)
        for path in out.rglob('*.json'):
            entry = json.loads(path.read_text(encoding='utf-8'))[0]
            self.assertEqual((entry['translation'], entry['stage']), ('Hello', 5))

    def test_export_manual_changes(self):
        for path in self.snapshot.rglob('*.json'):
            entries = json.loads(path.read_text(encoding='utf-8'))
            for entry in entries:
                entry['stage'] = 0
            path.write_text(json.dumps(entries), encoding='utf-8')
        render_texts(self.repo, self.game, self.snapshot, self.dest)
        for name in (
            'data/test.csv',
            'data/test.json',
            'data/test.txt',
            'data/Code.java',
        ):
            path = self.dest / name
            path.write_text(
                path.read_text(encoding='utf-8').replace('Hello', '手动译文'),
                encoding='utf-8',
            )
        out = self.root / 'export'
        export_texts(self.repo, self.game, self.snapshot, self.dest, out)
        for path in out.rglob('*.json'):
            self.assertEqual(
                json.loads(path.read_text(encoding='utf-8'))[0]['translation'],
                '手动译文',
            )

    def test_planetkiller_admiral_conditions_are_derived_only_for_hegemony(self):
        rel = Path('data/campaign/rules.csv')
        mapping = [
            {
                'type': 'csv',
                'path': rel.as_posix(),
                'id_column_name': 'id',
                'text_column_names': ['text'],
            }
        ]
        (self.repo / 'para_tranz/para_tranz_map.json').write_text(
            json.dumps(mapping), encoding='utf-8'
        )
        source = (
            'id,trigger,conditions,text,script,options\r\n'
            'pk_hegPaySelAdmiral,DialogOptionSelected,"$option == pk_hegPay\r\n'
            '$rank == admiral",Hello,,\r\n'
            'pk_hegPaySel2Admiral,DialogOptionSelected,"$option == pk_hegPay2\r\n'
            '$rank == admiral",Next,,\r\n'
            'other,DialogOptionSelected,$rank == admiral,Other,,\r\n'
            'pk_hegPaySel3,DialogOptionSelected,$option == pk_hegPay3,Reward,,\r\n'
        ).encode()
        for root in (self.core, self.loc):
            (root / rel).parent.mkdir(parents=True)
            (root / rel).write_bytes(source)
        self._seed_snapshot()
        snap = self.snapshot / rel.with_suffix('.json')
        entries = json.loads(snap.read_text(encoding='utf-8'))
        self.assertEqual(len(entries), 4)
        next(entry for entry in entries if entry['original'] == 'Hello').update(
            translation='您好', stage=1
        )
        snap.write_text(json.dumps(entries), encoding='utf-8')
        render_texts(self.repo, self.game, self.snapshot, self.dest)
        expected = source.replace(b'$rank == admiral', b'$rankId == spaceAdmiral', 2)
        self.assertEqual(
            (self.dest / rel).read_bytes(), expected.replace(b'Hello', '您好'.encode())
        )
        self.assertEqual((self.core / rel).read_bytes(), source)
        export_texts(
            self.repo, self.game, self.snapshot, self.dest, self.root / 'export'
        )
        (self.dest / rel).write_bytes(source)
        with self.assertRaisesRegex(ValueError, '上将规则'):
            export_texts(
                self.repo, self.game, self.snapshot, self.dest, self.root / 'bad'
            )
        for drift in (
            source.replace(b'pk_hegPay2', b'other'),
            source.replace(b'pk_hegPaySelAdmiral', b'missing'),
            source.replace(b'DialogOptionSelected', b'Other', 1),
        ):
            for root in (self.core, self.loc):
                (root / rel).write_bytes(drift)
            self._seed_snapshot()
            with self.assertRaisesRegex(ValueError, '上将规则'):
                render_texts(self.repo, self.game, self.snapshot, self.root / 'bad')

    def test_rules_empty_control_fields_are_rejected(self):
        self.mapping = [
            {
                'type': 'csv',
                'path': 'data/rules.csv',
                'id_column_name': 'id',
                'text_column_names': ['options', 'text', 'script'],
            }
        ]
        (self.repo / 'para_tranz/para_tranz_map.json').write_text(
            json.dumps(self.mapping), encoding='utf-8'
        )
        for root in (self.core, self.loc):
            (root / 'data/rules.csv').write_text(
                'id,options,text,script\na,choice: Go,Hello,Fire target\n',
                encoding='utf-8',
            )
        self._seed_snapshot()
        path = self.snapshot / 'data/rules.json'
        original = json.loads(path.read_text(encoding='utf-8'))
        for column in ('options', 'script'):
            entries = [dict(entry) for entry in original]
            for entry in entries:
                entry.update(
                    translation='',
                    stage=1 if entry['key'].endswith('$' + column) else 0,
                )
            path.write_text(json.dumps(entries), encoding='utf-8')
            with (
                self.subTest(column=column),
                self.assertRaisesRegex(ValueError, '控制字段不可为空'),
            ):
                render_texts(self.repo, self.game, self.snapshot, self.dest)

    def test_rules_option_id_validation_is_retained(self):
        self.mapping = [
            {
                'type': 'csv',
                'path': 'data/rules.csv',
                'id_column_name': 'id',
                'text_column_names': ['options', 'text', 'script'],
            }
        ]
        (self.repo / 'para_tranz/para_tranz_map.json').write_text(
            json.dumps(self.mapping), encoding='utf-8'
        )
        for root in (self.core, self.loc):
            (root / 'data/rules.csv').write_text(
                'id,options,text,script\na,"option_one: Go",Hello,\n', encoding='utf-8'
            )
        path = self.snapshot / 'data/rules.json'
        self._seed_snapshot()
        entries = json.loads(path.read_text(encoding='utf-8'))
        for entry in entries:
            if entry['key'].endswith('$options'):
                entry.update(translation='other_option: 前往', stage=1)
        path.write_text(json.dumps(entries, ensure_ascii=False), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '选项ID'):
            render_texts(self.repo, self.game, self.snapshot, self.dest)


class SettingsTest(unittest.TestCase):
    def test_alias_roundtrip_and_conflicts(self):
        from para_tranz.utils.util import String
        from ss_tool import settings

        stock = (
            '{\n "cjkMode": false,\n "showCNTranslationCredits": false,\n'
            ' "designTypeColors": {\n  "One": [1,2,3,4],\n  "Two": [5,6,7,8],\n'
            ' },\n "other": 42,\n}\n'
        )

        def row(name, translation, stage):
            key = 'data/config/settings.json$.designTypeColors.' + name + '#key'
            return key, String(key, name, translation, stage, '备注')

        draft = settings.render(stock, dict((row('One', '一', 0), row('Two', '', 0))))
        self.assertNotIn('"一"', draft)
        rows = dict((row('One', '一', -1), row('Two', '', 9)))
        result = settings.render(stock, rows)
        self.assertIn('"One"', result)
        self.assertIn('"一"', result)
        settings.verify(stock, result, rows)
        with self.assertRaisesRegex(ValueError, '设计色'):
            settings.verify(stock, result.replace('一', '错'), rows)
        for stage in (1, 5):
            with self.assertRaisesRegex(ValueError, '设计色'):
                settings.render(stock, dict((row('One', '', stage), row('Two', '', 0))))
        rows = dict((row('One', 'Two', 1), row('Two', '', 0)))
        with self.assertRaisesRegex(ValueError, '冲突'):
            settings.render(stock, rows)


if __name__ == '__main__':
    unittest.main()

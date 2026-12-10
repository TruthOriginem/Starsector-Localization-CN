import json
import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.inventory_unmapped_migration import (
    NAMES,
    PARA_TRANZ_MAP,
    name_changes,
    run,
    settings_changes,
)
from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.utils.mapping import CsvMapItem, JavaMapItem, JsonMapItem, TxtMapItem

HEADER = 'name,secondary,tags,parents,frequency,reusable\n'


class UnmappedInventoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.old, self.local, self.new = [
            self.root / part for part in ('old', 'local', 'target')
        ]
        for folder in (self.old, self.local, self.new):
            folder.mkdir()
        self.baseline = self.root / 'data-audit.json'
        self.baseline.write_text('[]\n', encoding='utf-8')
        self.report = self.root / 'report'
        self.maps: list[CsvMapItem | JavaMapItem | JsonMapItem | TxtMapItem] = []
        patches = (
            patch.object(PARA_TRANZ_MAP, 'items', self.maps),
            patch.object(logging.getLogger(), 'level', logging.ERROR),
        )
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def put(self, folder: Path, path: str, value: str | bytes):
        dest = folder / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(value.encode('utf-8') if isinstance(value, str) else value)

    def read(self, path: str):
        return json.loads((self.report / path).read_text(encoding='utf-8'))

    def inventory(self):
        return run(self.old, self.local, self.new, self.baseline, self.report)

    def test_groups_and_font_page_rename_without_retirement(self):
        self.put(self.old, 'same.txt', 'same\n')
        self.put(self.local, 'same.txt', 'same\n')
        self.put(self.new, 'same.txt', 'new\n')
        self.put(self.old, 'old-only.txt', 'original')
        self.put(self.old, 'changed.txt', 'before\n')
        self.put(self.local, 'changed.txt', '以后\n')
        self.put(self.old, 'old.jar', b'\xff')
        self.put(self.local, 'old.jar', b'\xfe')
        self.put(self.local, 'graphics/fonts/demo.fnt', 'page id=0 file="local.png"')
        self.put(self.local, 'graphics/fonts/local.png', b'\x00')
        self.put(self.new, 'graphics/fonts/demo.fnt', 'page id=0 file="default.png"')
        self.put(self.new, 'graphics/fonts/default.png', b'\x00')
        summary = self.inventory()
        files = self.read('unmapped-by-file.json')
        self.assertEqual(summary['files'], 6)
        self.assertEqual(summary['confirmed_retired'], 0)
        self.assertEqual(files['same.txt']['group'], 'byte_identical')
        self.assertEqual(files['same.txt']['rc9'], 'changed_from_old_original')
        self.assertEqual(files['old-only.txt']['group'], 'original_only')
        self.assertEqual(files['old.jar']['review'], 'out_of_scope_jar')
        page = files['graphics/fonts/demo.fnt']
        self.assertEqual(page['group'], 'localized_only')
        self.assertEqual(
            page['font_pages']['rc9_original'],
            [
                {'name': 'default.png', 'exists': True},
            ],
        )
        atlas = files['graphics/fonts/local.png']
        self.assertEqual(atlas['rc9'], 'missing_at_path')
        self.assertEqual(atlas['retirement'], 'not_assessed')
        self.assertIn(
            '+以后',
            (self.report / 'unmapped-old-deltas.diff').read_text(encoding='utf-8'),
        )
        self.assertEqual(
            (self.local / 'changed.txt').read_bytes(), '以后\n'.encode('utf-8')
        )

    def test_name_records_have_physical_lines_and_do_not_guess_ambiguous_targets(self):
        old = HEADER + '"Alpha\nBeta",,ring,,,TRUE\nOther,,belt,,,\n'
        local = HEADER + '译名,,ring,,,TRUE\n另一个,,belt,,,\n'
        target = HEADER + 'Other,,belt,,,\nOther,,belt,,,\n"Alpha\nBeta",,ring,,,TRUE\n'
        (first, a), (second, b) = list(name_changes(old, local, target))
        self.assertEqual(first.key, 'line:2$name')
        self.assertEqual(a['target_lines'], [4])
        self.assertEqual(first.status, 'review_same_record')
        self.assertEqual(second.key, 'line:4$name')
        self.assertEqual(b['translation_line'], 3)
        self.assertEqual(b['target_lines'], [2, 3])
        self.assertIsNone(second.target)
        self.assertEqual(second.status, 'review_ambiguous_record')
        missing = list(name_changes(old, local, None))
        self.assertTrue(all(r.status == 'review_no_exact_record' for r, _ in missing))
        with self.assertRaisesRegex(ReviewRequired, '第 2 行'):
            list(name_changes(old, local.replace('ring', 'moon'), target))

    def test_settings_record_live_boolean_and_target_position(self):
        base = (
            '{\n"cjkMode":false,\n#"ignore":true\n"showCNTranslationCredits":false\n}'
        )
        localized = base.replace(':false', ':true')
        target = base.replace(
            '"showCNTranslationCredits":false', '\n"showCNTranslationCredits":false'
        )
        settings = list(settings_changes(base, localized, target))
        self.assertEqual(settings[0][0].status, 'review_manual_setting')
        self.assertEqual(settings[1][1]['target_lines'], [5])
        commented = target.replace(
            '"showCNTranslationCredits":', '#"showCNTranslationCredits":'
        )
        self.assertEqual(
            list(settings_changes(base, localized, commented))[1][0].status,
            'review_setting_shape_or_value',
        )

    def test_actual_empty_requires_existing_raw_cell_node_or_file(self):
        self.maps.extend(
            [
                CsvMapItem('csv', 'words.csv', 'id', ['name']),
                JsonMapItem('json', 'items/*.json', ['$.*']),
                TxtMapItem('txt', 'empty.txt'),
                TxtMapItem('txt', 'missing.txt'),
                TxtMapItem('txt', 'unchanged.txt'),
                JavaMapItem('java', 'Foo.java', ['Name']),
            ]
        )
        self.put(
            self.old,
            'words.csv',
            b'id,name,note\r\ny,Didn\x92t,yes\r\nshort,Name,no\r\n',
        )
        self.put(self.local, 'words.csv', 'id,name,note\ny,"",yes\nshort\n')
        self.put(
            self.new,
            'words.csv',
            b'id,name,note\r\ny,Didn\x92t,yes\r\nshort,Name,no\r\n',
        )
        self.put(
            self.old, 'items/data.json', '{a:"Text", b:"Text", c:"Text", d:"Text"}'
        )
        self.put(self.local, 'items/data.json', '{a:"", c:null, d:" "}')
        self.put(self.new, 'items/data.json', '{a:"", b:"Text", c:"Text", d:"Text"}')
        for path in ('unchanged.txt', 'missing.txt', 'empty.txt'):
            self.put(self.old, path, 'Text')
        self.put(self.local, 'unchanged.txt', 'Text')
        self.put(self.local, 'empty.txt', b'')
        java = 'class Foo {\r\n  String name = "Name";\r\n}\r\n'
        self.put(self.old, 'Foo.java', java)
        self.put(self.local, 'Foo.java', java.replace('Name', ''))
        self.put(self.new, 'Foo.java', java)
        self.baseline.write_text(
            json.dumps(
                [
                    [
                        'json',
                        'items/data.json',
                        'items/data.json$.d',
                        'baseline',
                        'Text',
                        ' ',
                        None,
                    ],
                ]
            ),
            encoding='utf-8',
        )
        summary = self.inventory()
        self.assertEqual(summary['actual_empty'], 4)
        rows = self.read('unmapped-audit.json')
        self.assertEqual(
            {r[1] for r in rows},
            {'words.csv', 'items/data.json', 'Foo.java', 'empty.txt'},
        )
        self.assertTrue(all(r[5] == '' for r in rows))
        values = self.read('unmapped-evidence.json')
        self.assertEqual(
            values['items/data.json']['items/data.json$.a']['json_path'], '$.a'
        )
        csv = next(r for r in rows if r[0] == 'csv')
        self.assertEqual(csv[2], 'words.csv#y$name')
        self.assertEqual(csv[4].encode('utf-8', 'surrogateescape'), b'Didn\x92t')
        self.assertEqual(values['words.csv'][csv[2]]['translation_line'], 2)

    def test_json_duplicate_is_unverified_and_array_blank_is_positional(self):
        self.maps.append(JsonMapItem('json', 'items/*.json', ['$.tips[*]', '$.name']))
        self.put(self.old, 'items/dup.json', '{name:"Text"}')
        self.put(self.local, 'items/dup.json', '{name:"", name:"Other"}')
        self.put(self.old, 'items/array.json', '{tips:["Text"]}')
        self.put(self.local, 'items/array.json', '{tips:[""]}')
        summary = self.inventory()
        self.assertEqual(summary['review_note_files'], ['items/dup.json'])
        self.assertEqual(
            summary['supplement_statuses'], {'review_actual_empty_positional': 1}
        )

    def test_name_table_isolated_check_and_refuses_existing_output(self):
        self.put(self.old, NAMES, HEADER + '$parent ring,,ring,,,\n')
        self.put(self.local, NAMES, HEADER + '$parent 之环,,ring,,,\n')
        self.put(self.new, NAMES, HEADER + '$parent ring,,ring,,,\n')
        self.assertEqual(
            self.inventory()['supplement_statuses'], {'review_same_record': 1}
        )
        with self.assertRaisesRegex(ValueError, '尚不存在'):
            self.inventory()

    def test_missing_variant_path_with_same_rc9_identity_stays_unverified(self):
        self.maps.append(
            JsonMapItem('json', 'data/variants/**/*.variant', ['$.displayName'])
        )
        old_path = 'data/variants/old/renamed.variant'
        counterpart = 'data/variants/current.variant'
        value = '{"variantId":"current", "hullId":"hull", "displayName":"Stock"}'
        item = value.replace('Stock', '原装')
        self.put(self.old, old_path, value)
        self.put(self.local, old_path, item)
        self.put(self.old, counterpart, value)
        self.put(self.local, counterpart, value)
        self.put(self.new, counterpart, value)
        self.baseline.write_text(
            json.dumps(
                [
                    [
                        'json',
                        old_path,
                        old_path + '$.displayName',
                        'missing_file',
                        'Stock',
                        '原装',
                        None,
                    ],
                ],
                ensure_ascii=False,
            ),
            encoding='utf-8',
        )
        self.assertEqual(self.inventory()['confirmed_retired'], 0)
        record = self.read('unmapped-by-file.json')[old_path]
        self.assertEqual(record['rc9'], 'missing_at_path')
        self.assertEqual(record['retirement'], 'not_assessed')
        candidate = record['variant_counterpart']
        self.assertEqual(candidate['checked_rc9_path'], counterpart)
        self.assertTrue(candidate['same_hull_and_variant_id'])
        self.assertTrue(candidate['rc8_already_has_candidate_path'])

    def test_baseline_drift_and_output_inside_input_fail_closed(self):
        self.maps.append(TxtMapItem('txt', 'test.txt'))
        self.put(self.old, 'test.txt', 'before')
        self.put(self.local, 'test.txt', '译文')
        with self.assertRaisesRegex(ValueError, '基准台账.*不一致'):
            self.inventory()
        self.assertFalse(self.report.exists())
        with self.assertRaisesRegex(ValueError, '源树之外'):
            run(self.old, self.local, self.new, self.baseline, self.new / 'report')


if __name__ == '__main__':
    unittest.main()

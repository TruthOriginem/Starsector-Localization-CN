import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.json_loader.json_file import JsonFile, _parse_path_segments
from para_tranz.utils.util import String


class ScopedTextPathsTest(unittest.TestCase):
    def test_scope_rules_require_exact_relative_files(self):
        rule = {'path': '$.scopeStr', 'files': ['skills/example.skill']}
        self.assertEqual(_parse_path_segments(rule), ['scopeStr'])
        self.assertEqual(_parse_path_segments(rule, file_name='else/example.skill'), [])
        for invalid in (
            {'path': '$.scopeStr'},
            {**rule, 'typo': True},
            {**rule, 'path': '$.scopeStr[0]'},
            {**rule, 'files': 'skills/example.skill'},
            {**rule, 'files': []},
            {**rule, 'files': ['a.skill', 'a.skill']},
            {**rule, 'files': ['*.skill']},
            {**rule, 'files': ['../a.skill']},
            {**rule, 'files': ['/a.skill']},
            {**rule, 'files': [None]},
        ):
            with self.subTest(rule=invalid), self.assertRaises(ValueError):
                _parse_path_segments(invalid)

    def test_skill_scope_extraction_and_writeback(self):
        mapping = Path(__file__).resolve().parents[1] / 'para_tranz/para_tranz_map.json'
        directory = 'data/characters/skills/'
        (paths,) = (
            item['text_paths']
            for item in json.loads(mapping.read_text(encoding='utf-8'))
            if item['path'] == directory + '*.skill'
        )
        single = (
            'automated_ships',
            'best_of_the_best',
            'coordinated_maneuvers',
            'flux_regulation',
            'neural_link',
            'phase_corps',
            'support_doctrine',
            'wolfpack_tactics',
        )
        double = ('carrier_group', 'fighter_uplink')
        excluded = ('auxiliary_support', 'special_modifications', 'unknown')
        with TemporaryDirectory() as folder:
            original = Path(folder) / 'source.skill'
            target = Path(folder) / 'copy.skill'
            # 对所有文件提供同样的内容，防止按文本或字段是否存在误选。
            source = {
                'effectGroups': [{'name': 'Level 1'}],
                'scopeStr': 'ship loadouts',
                'scopeStr2': 'bonus',
            }
            original.write_text(json.dumps(source), encoding='utf-8')
            for name in (*single, *double, *excluded):
                with self.subTest(name=name):
                    target.write_text(json.dumps(source), encoding='utf-8')
                    path = f'{directory}{name}.skill'
                    obj = JsonFile(path, paths, original, target)
                    expected = {path + '$.effectGroups[0].name': 'Level 1'}
                    if name not in excluded:
                        expected[path + '$.scopeStr'] = 'ship loadouts'
                    if name in double:
                        expected[path + '$.scopeStr2'] = 'bonus'
                    self.assertEqual(
                        {s.key: s.original for s in obj.get_strings()}, expected
                    )
                    obj.update_strings(
                        [
                            String(path + '$.scopeStr', 'ship loadouts', '配装', 1),
                            String(path + '$.scopeStr2', 'bonus', '加成', 1),
                        ]
                    )
                    obj.save_file()
                    written = json.loads(target.read_text(encoding='utf-8'))
                    self.assertEqual(
                        written,
                        {
                            'effectGroups': source['effectGroups'],
                            'scopeStr': 'ship loadouts' if name in excluded else '配装',
                            'scopeStr2': '加成' if name in double else 'bonus',
                        },
                    )

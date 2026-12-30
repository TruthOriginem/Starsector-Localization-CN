import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from ss_tool import sync, texts
from ss_tool.exclusions import load_exclusions
from ss_tool.paths import REPO_ROOT, RepoPaths
from tests.fixtures import copy_exclusions

RULES = 'data/campaign/rules.json'
DEV = 'rules.csv#DEVttOptionsBack$options'


class ExclusionTests(unittest.TestCase):
    def setUp(self):
        self.exclusions = load_exclusions(RepoPaths(REPO_ROOT).exclusions)

    def test_rules_are_loaded_from_the_requested_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = RepoPaths(Path(tmp)).exclusions
            self.assertFalse(path.parent.exists())
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({RULES: ['other']}), encoding='utf-8')
            self.assertEqual(load_exclusions(path), {RULES: frozenset({'other'})})
            self.assertIn(DEV, self.exclusions[RULES])

    def test_exclude_only_reviewed_location_not_identical_text(self):
        stock = '200:defaultBack:Back'
        menu = 'rules.csv#normal$options'
        entries = [SimpleNamespace(key=k, original=stock) for k in (DEV, menu)]
        obj = SimpleNamespace(
            path=Path('data/campaign/rules.csv'), get_strings=lambda: entries
        )
        self.assertEqual(set(texts._extracted([obj], self.exclusions)), {menu})
        self.assertEqual(
            set(texts._extracted([obj], self.exclusions, output='other.json')),
            {DEV, menu},
        )

    def test_combined_txt_renders_stock_and_omits_test_mission_on_export(self):
        group = 'data/missions/mission_text_combined.json'
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            game = repo / 'game'
            snapshot = RepoPaths(repo).snapshot
            dest = repo / 'render'
            (snapshot / group).parent.mkdir(parents=True)
            copy_exclusions(repo)
            mapping = dict(
                path='data/missions/*/mission_text.txt',
                type='txt',
                combined_output=group,
            )
            mapping_path = RepoPaths(repo).text_mapping
            mapping_path.parent.mkdir()
            mapping_path.write_text(json.dumps([mapping]), encoding='utf-8')
            key = 'data/missions/m1/mission_text.txt'
            test = 'data/missions/m2/mission_text.txt'
            for file in (key, test):
                source = game / 'starsector-core' / file
                source.parent.mkdir(parents=True)
                source.write_text('Mission', encoding='utf-8')
            row = dict(
                key=key, original='Mission', translation='任务', stage=1, context=''
            )
            (snapshot / group).write_text(json.dumps([row]), encoding='utf-8')
            texts.render_texts(repo, game, snapshot, dest)
            self.assertEqual((dest / key).read_text(encoding='utf-8'), '任务')
            self.assertEqual((dest / test).read_text(encoding='utf-8'), 'Mission')
            texts.export_texts(repo, game, snapshot, dest, repo / 'export')
            rows = json.loads((repo / 'export' / group).read_text(encoding='utf-8'))
            self.assertEqual([item['key'] for item in rows], [key])

    def test_sync_rejects_excluded_current_entries_even_if_hidden(self):
        record = dict(
            key=DEV, original='Back', translation='返回', stage=-1, context=''
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'rules.json'

            def check(row, expected):
                path.write_text(json.dumps([row]), encoding='utf-8')
                return sync._validate_and_filter_file(
                    RULES, path, expected, sync.GAME_VERSION, self.exclusions
                )

            for change in [
                dict(stage=1),
                dict(stage=-1),
                dict(context='历史退役：0.98.5a-RC10 开发调试或日志专用，保留原文'),
            ]:
                with (
                    self.subTest(change=change),
                    self.assertRaisesRegex(ValueError, '当前版本已排除'),
                ):
                    check(dict(record, **change), {})
            with self.assertRaisesRegex(ValueError, '当前版本已排除'):
                check(record, {DEV: 'Back'})
            self.assertEqual(
                check(dict(record, context='最后适用版本：0.98a-RC8'), {}), []
            )
            normal = dict(record, key='menu', context=f'版本：{sync.GAME_VERSION}/v3')
            self.assertEqual(check(normal, {'menu': 'Back'}), [normal])

    def test_excluded_jar_keys_are_permanently_retired(self):
        root = RepoPaths(REPO_ROOT).jar_data
        for name, keys in self.exclusions.items():
            if not name.startswith('starfarer'):
                continue
            jar = name.removesuffix('.json') + '.jar'
            ledger = root / 'numbering' / (jar + '.json')
            retired = json.loads(ledger.read_text(encoding='utf-8'))['retired']
            self.assertLessEqual(keys, {f'{jar}#{n}' for n in retired})

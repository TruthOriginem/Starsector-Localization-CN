import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from ss_tool import migration, sync, texts
from ss_tool.exclusions import EXCLUDED, MARKER

RULES = 'data/campaign/rules.json'
DEV = 'rules.csv#DEVttOptionsBack$options'


class ExclusionTests(unittest.TestCase):
    def test_hide_only_reviewed_location_not_identical_text(self):
        stock = '200:defaultBack:Back'
        menu = 'rules.csv#normal$options'
        entries = [SimpleNamespace(key=k, original=stock) for k in (DEV, menu)]
        obj = SimpleNamespace(
            path=Path('data/campaign/rules.csv'), get_strings=lambda: entries
        )
        self.assertEqual(set(texts._extracted([obj])), {menu})
        self.assertEqual(set(texts._extracted([obj], output='other.json')), {DEV, menu})

    def test_combined_txt_renders_stock_and_omits_test_mission_on_export(self):
        group = 'data/missions/mission_text_combined.json'
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            game = repo / 'game'
            snapshot = repo / 'para_tranz/output'
            dest = repo / 'render'
            (snapshot / group).parent.mkdir(parents=True)
            mapping = dict(
                path='data/missions/*/mission_text.txt',
                type='txt',
                combined_output=group,
            )
            (repo / 'para_tranz/para_tranz_map.json').write_text(
                json.dumps([mapping]), encoding='utf-8'
            )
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

    def test_retirement_requires_hidden_stage_exact_marker_file_and_key(self):
        record = dict(
            key=DEV,
            original='Back',
            translation='返回',
            stage=-1,
            context='说明\n' + MARKER,
        )
        self.assertTrue(migration.is_retired(record))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'rules.json'

            def check(row, rel=RULES, expected=None):
                path.write_text(json.dumps([row]), encoding='utf-8')
                return sync._validate_and_filter_file(
                    rel, path, expected, sync.GAME_VERSION
                )

            self.assertEqual(check(record, expected={DEV: 'Back'}), [])
            self.assertEqual(check(record, expected={}), [])
            for change in [
                dict(stage=1),
                dict(context=''),
                dict(key='other'),
                dict(context=MARKER + '。'),
                dict(context=MARKER + '\n最后适用版本：0.98a-RC8'),
            ]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    check(dict(record, **change), expected={})
            with self.assertRaises(ValueError):
                check(record, 'other.json', {})
            with self.assertRaises(ValueError):
                check(record, expected={DEV: 'Changed'})
            # 已隐藏的正常词条仍按原规则处理。
            normal = dict(record, context='说明', key='menu')
            self.assertEqual(
                check(normal, expected={'menu': 'Back'})[0]['translation'], '返回'
            )

    def test_excluded_jar_keys_are_permanently_retired(self):
        root = Path(__file__).resolve().parents[1] / 'para_tranz/jar_v3'
        for name, keys in EXCLUDED.items():
            if not name.startswith('starfarer'):
                continue
            jar = name.removesuffix('.json') + '.jar'
            ledger = root / 'numbering' / (jar + '.json')
            retired = json.loads(ledger.read_text(encoding='utf-8'))['retired']
            self.assertLessEqual(keys, {f'{jar}#{n}' for n in retired})

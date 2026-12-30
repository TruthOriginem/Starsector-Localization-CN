import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from para_tranz.utils.util import DataFile, String
from ss_tool import text_rules, texts
from ss_tool.review_groups import render_text
from ss_tool.snapshots import read_entries
from tests.fixtures import copy_exclusions
from tests.test_ss_p1_data import FLEETS

ROOT = Path(__file__).resolve().parents[1]
DIR = 'data/world/factions/'
SNAPSHOT = DIR + 'factions_combined.json'
PAIRS = (
    ('diktat_achilles', 'factionLeader', 'factionLeader', 'Supreme Executor'),
    ('sindrian_diktat', 'factionLeader', 'factionLeader', 'Supreme Executor'),
    ('hegemony', 'factionLeader', 'factionLeader', 'High Hegemon'),
    ('tritachyon', 'factionLeader', 'factionLeader', 'CEO'),
    ('luddic_church', 'spaceCommander', 'patrolCommander', 'Deacon-Captain'),
    ('persean_league', 'spaceCommander', 'fleetCommander', 'Navarch'),
    ('pirates', 'spaceCommander', 'patrolCommander', 'Captain'),
)


def faction_map():
    return next(m for m in texts._mapping(ROOT) if m['path'] == DIR + '*.faction')


class MoreDataTest(unittest.TestCase):
    def test_exact_faction_scope(self):
        command = {'baseCommander', 'fleetCommander', 'patrolCommander'}
        leaders = command | {'factionLeader'}
        diktat = {'factionLeader', 'guardLeader', 'militaryAdministrator'}
        local = command | {'administrator', 'portmaster'}
        posts = {
            'diktat_achilles': diktat,
            'sindrian_diktat': diktat,
            'hegemony': leaders | {'militaryAdministrator'},
            'luddic_church': local | {'genericMilitary'},
            'luddic_path': local | {'stationCommander'},
            'pirates': local | {'stationCommander'},
            'persean_league': leaders,
            'tritachyon': leaders | {'intelligenceDirector'},
        }
        expected = {
            (name, f'fleetTypeNames.{key}')
            for name, keys in FLEETS.items()
            for key in keys
        }
        expected.update(
            (name, f'ranks.posts.{key}.name')
            for name, keys in posts.items()
            for key in keys
        )
        expected.update(
            (name, f'ranks.ranks.{rank}.name') for name, rank, _, _ in PAIRS
        )
        for name in ('hegemony', 'luddic_path', 'tritachyon'):
            expected.add((name, 'ranks.ranks.spaceCommander.name'))
        for name in ('persean_league', 'tritachyon'):
            expected.add((name, 'ranks.ranks.spaceAdmiral.name'))
        for suffix in ('', 'Female', 'Male'):
            expected.add(('persean_league', f'ranks.ranks.houseLeader{suffix}.name'))
        entities = {'diktat_achilles', 'pirates', 'poor', 'remnants'}
        expected.update((name, 'entityNamePrefix') for name in entities)
        people = entities | {'independent', 'mercenary', 'sleeper'}
        expected.update((name, 'personNamePrefix') for name in people)
        paths = faction_map()['text_paths']
        self.assertEqual(len(expected), 160)
        self.assertCountEqual(
            [p for p in paths if isinstance(p, str)],
            [
                '$.displayName' + s
                for s in ('', 'Long', 'WithArticle', 'LongWithArticle')
            ],
        )
        self.assertCountEqual(
            [(f, p['path']) for p in paths if isinstance(p, dict) for f in p['files']],
            [(f'{DIR}{name}.faction', '$.' + field) for name, field in expected],
        )

    def test_java_scope_and_gate_predicate(self):
        mapping = {m['path']: m for m in texts._mapping(ROOT)}
        for path, name in (
            ('corvus/Corvus.java', 'Garnir Extraction Depot'),
            ('systems/Magec.java', 'Achaman Enterprise Station'),
            ('systems/Samarra.java', 'Samarra Gate'),
        ):
            item = mapping['data/scripts/world/' + path]
            self.assertEqual(item['include_strings'].count(name), 1)
        obj = SimpleNamespace(path=Path('data/scripts/world/systems/Samarra.java'))
        for value in ('Inactive Gate', '不运转的星门', ''):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, '专名'):
                text_rules.verify_rendered(
                    obj, {}, [String('key', 'Samarra Gate', value, 5)]
                )

    def test_blanks_and_fleet_predicates(self):
        path = DIR + 'pirates.faction'
        obj = SimpleNamespace(path=Path(path))
        for field in (
            'ranks.posts.baseCommander.name',
            'entityNamePrefix',
            'personNamePrefix',
            'fleetTypeNames.trade',
        ):
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, '不可为空'),
            ):
                text_rules.verify_rendered(
                    obj, {}, [String(path + '$.' + field, 'X', ' ', 1)]
                )
        for name in ('Hidden Armada', '狮心卫队大无敌舰队', 'Askonia 星系防御无敌舰队'):
            row = String(path + '$.fleetTypeNames.patrolLarge', 'Armada', name, 1)
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, '剧情判定'),
            ):
                text_rules.verify_rendered(obj, {}, [row])


class TitlePairTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.snapshot = self.repo / 'snapshot'
        self.dest = self.repo / 'rendered'
        self.core = self.repo / 'game/starsector-core'
        mapping = self.repo / 'para_tranz/para_tranz_map.json'
        mapping.parent.mkdir()
        self.exclusions = copy_exclusions(self.repo)
        mapping.write_text(json.dumps([faction_map()]), encoding='utf-8')
        (self.core / DIR).mkdir(parents=True)
        self.pairs = []
        for name, rank, post, original in PAIRS:
            file = f'{DIR}{name}.faction'
            data = {
                'ranks': {
                    'ranks': {rank: {'name': original}},
                    'posts': {
                        post: {'name': original},
                        'quartermaster': {'name': original},
                    },
                },
                'fleetTypeNames': {'patrolLarge': 'Armada', 'mercArmada': 'Armada'},
            }
            (self.core / file).write_text(json.dumps(data), encoding='utf-8')
            self.pairs.append(
                (f'{file}$.ranks.ranks.{rank}.name', f'{file}$.ranks.posts.{post}.name')
            )
        self.entries = self.read(self.core)
        for row in self.entries.values():
            row.translation, row.stage = '译' + row.original, 5
        self.assertFalse(any('quartermaster' in key for key in self.entries))

    def read(self, target):
        files = texts._group(self.repo, self.core.parent, target)[SNAPSHOT]
        return {
            key: row
            for key, (_, row) in texts._extracted(files, self.exclusions).items()
        }

    def test_only_affected_pair_falls_back(self):
        for pair in self.pairs:
            for key in pair:
                row = self.entries[key]
                previous = row.translation
                for stage, value in ((0, '草稿'), (0, ''), (2, '')):
                    with self.subTest(key=key, stage=stage, value=value):
                        row.translation, row.stage = value, stage
                        self.assertEqual(
                            text_rules.fallback_keys(SNAPSHOT, self.entries), set(pair)
                        )
                row.translation, row.stage = previous, 5
        self.assertFalse(text_rules.fallback_keys(SNAPSHOT, self.entries))

    def test_inconsistent_blank_missing_and_changed_titles(self):
        rank, post = self.pairs[0]
        for value in ('异译', ' ', ''):
            self.entries[post].translation = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, '同译'):
                text_rules.fallback_keys(SNAPSHOT, self.entries)
        self.entries[rank].stage = 0
        self.entries[post].original = 'wrong'
        with self.assertRaisesRegex(ValueError, '原文不符'):
            text_rules.fallback_keys(SNAPSHOT, self.entries)
        del self.entries[post]
        with self.assertRaisesRegex(ValueError, '缺失'):
            text_rules.fallback_keys(SNAPSHOT, self.entries)

    def test_render_export_preserves_drafts_and_rejects_partial_edits(self):
        rank, post = self.pairs[0]
        self.entries[rank].translation, self.entries[rank].stage = '草稿', 0
        # 海盗有两种同名舰队，不按同文绑定。
        fleet = DIR + 'pirates.faction$.fleetTypeNames.mercArmada'
        self.entries[fleet].stage = 0
        DataFile.write_json_strings(
            self.snapshot / SNAPSHOT, list(self.entries.values())
        )
        texts.render_texts(self.repo, self.core.parent, self.snapshot, self.dest)
        for key, row in self.read(self.dest).items():
            expected = (
                row.original
                if key in (rank, post, fleet)
                else self.entries[key].translation
            )
            self.assertEqual(row.translation, expected, key)
        export = self.repo / 'export'
        texts.export_texts(
            self.repo, self.core.parent, self.snapshot, self.dest, export
        )
        self.assertEqual(
            read_entries(export / SNAPSHOT),
            {
                k: replace(v, context=render_text(SNAPSHOT, k, v.context, 3489))
                for k, v in self.entries.items()
            },
        )
        file = self.dest / (DIR + 'diktat_achilles.faction')
        data = json.loads(file.read_text(encoding='utf-8'))
        data['ranks']['posts']['factionLeader']['name'] = '半译'
        file.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '实写值'):
            texts.export_texts(
                self.repo, self.core.parent, self.snapshot, self.dest, export
            )

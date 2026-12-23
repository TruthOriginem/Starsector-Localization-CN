import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.json_loader.json_file import JsonFile
from para_tranz.utils.util import String
from ss_tool import text_rules, texts

TOOLTIPS = 'data/strings/tooltips.json'
FACTIONS = 'data/world/factions/'
patrol = {'patrolLarge', 'patrolMedium', 'patrolSmall'}
common = patrol | {'smallTrader', 'taskForce', 'trade', 'tradeLiner'}
inspected = common | {'inspectionFleet'}
relief = inspected | {'foodReliefFleet'}
merc = {
    'mercArmada',
    'mercBountyHunter',
    'mercPatrol',
    'mercPrivateer',
    'mercScout',
}
FLEETS = {
    'diktat_achilles': relief,
    'sindrian_diktat': relief,
    'dweller': patrol,
    'threat': patrol,
    'omega': patrol | {'battlestation'},
    'remnants': patrol | {'battlestation'},
    'independent': merc,
    'mercenary': merc | patrol,
    'pirates': common | merc,
    'luddic_church': inspected,
    'luddic_path': inspected | {'tradeSmuggler'},
    'persean_league': relief | {'tradeSmuggler'},
    'tritachyon': relief | {'tradeSmuggler', 'mercBountyHunter', 'mercPrivateer'},
}


def paths_for(pattern):
    mapping = texts._mapping(Path(__file__).resolve().parents[1])
    (paths,) = (item['text_paths'] for item in mapping if item['path'] == pattern)
    return paths


class P1DataTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'source.json'
        self.target = Path(tmp.name) / 'target.json'

    def load(self, path, paths, data):
        for file in (self.source, self.target):
            file.write_text(json.dumps(data), encoding='utf-8')
        return JsonFile(path, paths, self.source, self.target)

    def test_gas_giant_only_in_misc(self):
        misc = {
            'jumpPointNormal': 'Normal',
            'jumpPointStar': 'Star',
            'jumpPointGasGiant': 'Gas giant',
        }
        data = {
            'misc': {**misc, 'other': 'Gas giant'},
            'other': {'jumpPointGasGiant': 'Gas giant'},
        }
        obj = self.load(TOOLTIPS, paths_for(TOOLTIPS), data)
        self.assertEqual(
            {s.key: s.original for s in obj.get_strings()},
            {f'{TOOLTIPS}$.misc.{key}': value for key, value in misc.items()},
        )

    def test_fleet_scope_and_writeback(self):
        paths = paths_for(FACTIONS + '*.faction')
        expected = {
            (f'{FACTIONS}{name}.faction', f'$.fleetTypeNames.{field}')
            for name, fields in FLEETS.items()
            for field in fields
        }
        self.assertEqual(len(expected), 96)
        self.assertCountEqual(
            [
                (file, rule['path'])
                for rule in paths
                if isinstance(rule, dict)
                and rule['path'].startswith('$.fleetTypeNames.')
                for file in rule['files']
            ],
            expected,
        )
        # 每个势力都给齐候选字段，写回也故意提供未获准的键。
        fields = set.union(*FLEETS.values()) | {'other'}
        for name in (*FLEETS, 'lions_guard', 'unknown'):
            with self.subTest(faction=name):
                path = f'{FACTIONS}{name}.faction'
                allowed = FLEETS.get(name, set())
                names = {key: key for key in fields}
                if name == 'independent':
                    names['mercArmada'] = 'Mercenary Company'
                if name == 'mercenary':
                    names['patrolLarge'] = 'Mercenary Company'
                if name == 'lions_guard':
                    names['patrolMedium'] = "Lion's Guard Patrol"
                data = {'id': name, 'displayName': 'Name', 'fleetTypeNames': names}
                obj = self.load(path, paths, data)
                prefix = path + '$.fleetTypeNames.'
                self.assertEqual(
                    {s.key: s.original for s in obj.get_strings()},
                    {
                        path + '$.displayName': 'Name',
                        **{prefix + key: names[key] for key in allowed},
                    },
                )
                obj.update_strings(
                    [
                        String(prefix + key, value, '译' + key, 1)
                        for key, value in names.items()
                    ]
                )
                obj.save_file()
                names.update({key: '译' + key for key in allowed})
                self.assertEqual(
                    json.loads(self.target.read_text(encoding='utf-8')), data
                )

    def test_fleet_name_cannot_change_campaign_predicates(self):
        path = FACTIONS + 'sindrian_diktat.faction'
        obj = self.load(path, paths_for(FACTIONS + '*.faction'), {})
        key = path + '$.fleetTypeNames.patrolLarge'
        for original, target in [
            ('Detachment', "Elite LION'S GUARD Patrol"),
            ('Detachment', 'Askonia System Defense Armada'),
            ("Lion's Guard Patrol", "Lion's Guard Grand Armada"),
            ("Lion's Guard Patrol", '狮心卫队'),
        ]:
            with (
                self.subTest(target=target),
                self.assertRaisesRegex(ValueError, '剧情判定'),
            ):
                text_rules.verify_rendered(obj, {}, [String(key, original, target, 1)])
        text_rules.verify_rendered(
            obj,
            {},
            [
                String(key, 'Detachment', '特遣队', 1),
                String(key, 'Detachment', 'Askonia System Defense Armada II', 1),
                String(path + '$.displayName', 'Name', "Lion's Guard", 1),
            ],
        )

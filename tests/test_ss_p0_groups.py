import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from para_tranz.utils.util import DataFile
from ss_tool import text_rules, texts
from ss_tool.paths import RepoPaths
from ss_tool.review_groups import render_text
from ss_tool.snapshots import read_entries
from tests.fixtures import copy_exclusions

CSV = 'data/hullmods/hull_mods.csv'
JAVA = 'data/hullmods/SafetyOverrides.java'
HUD = 'data/shipsystems/scripts/MicroBurnStats.java'
THREAT_IDS = ('fragment_coordinator', 'fragment_swarm', 'secondary_fabricator')
DWELLER_IDS = ('shrouded_lens', 'shrouded_mantle', 'shrouded_thunderhead')
FIRST = 'Crew casualties during combat are increased, even if the ship has not taken '
SECOND = 'any hull damage. Hazard pay increases monthly crew salaries by %s'
PAIR = (f'{JAVA}#"{FIRST}":0', f'{JAVA}#"{SECOND}"')
TITLE = f'{HUD}#"RESIDUAL PLASMA":0'
BODY = f'{HUD}#"IMPROVED MANEUVERABILITY"'


THREAT = tuple(f'hull_mods.csv#{item}$tech/manufacturer' for item in THREAT_IDS)
DWELLER = tuple(f'hull_mods.csv#{item}$tech/manufacturer' for item in DWELLER_IDS)


def table(threat, dweller):
    return (
        'name,id,tech/manufacturer,desc,short,sModDesc,uiTags,tags\n'
        + ''.join(f'Threat,{item},{threat},,,,,common\n' for item in THREAT_IDS)
        + ''.join(f'Lens,{item},{dweller},,,,,common\n' for item in DWELLER_IDS)
        + 'Other,other,,Threat,,,Common,common\n'
    )


STOCK = {
    CSV: table('Threat', 'Shrouded Dweller'),
    JAVA: (
        f'addPara("{FIRST}" + "{SECOND}", "100%");\n'
        f'addPara("{FIRST}" + "any hull damage.");\n'
        'show("Can not be installed on capital ships", '
        '"Can not be installed on civilian ships", "Incompatible with Flux Shunt");\n'
    ),
    HUD: (
        'status("key", "RESIDUAL PLASMA", "IMPROVED MANEUVERABILITY");\n'
        'status("key2", "RESIDUAL PLASMA", " TOP SPEED");\n'
        'show("increased engine power");\n'
    ),
}


class HullmodGroupsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.game = self.repo / 'game'
        core = self.game / 'starsector-core'
        self.loc = self.repo / 'rendered'
        self.snapshot = RepoPaths(self.repo).snapshot
        self.export = self.repo / 'export'
        self.snapshot.mkdir(parents=True)
        self.exclusions = copy_exclusions(self.repo)
        for name, content in STOCK.items():
            path = core / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8')
        mapping = texts._mapping(Path(__file__).resolve().parents[1])
        mapping_path = RepoPaths(self.repo).text_mapping
        mapping_path.parent.mkdir()
        mapping_path.write_text(
            json.dumps([item for item in mapping if item['path'] in STOCK]),
            encoding='utf-8',
        )
        translations = {
            **dict.fromkeys(THREAT, '威胁'),
            **dict.fromkeys(DWELLER, '渊幕原种'),
            'hull_mods.csv#fragment_swarm$name': '碎片集群',
            PAIR[0]: '即便船体未受损，',
            PAIR[1]: '战斗伤亡也会增加。危险津贴使月薪提高 %s。',
            f'{JAVA}#"Incompatible with Flux Shunt"': '不兼容',
            TITLE: '残余等离子体',
            BODY: '机动性提高',
        }
        self.files = {}
        self.entries = {}
        for name, files in texts._group(self.repo, self.game, core).items():
            rows = {
                key: row
                for key, (_, row) in texts._extracted(files, self.exclusions).items()
            }
            for key, row in rows.items():
                row.translation = translations.get(key, '')
                row.stage = 5 if row.translation else 0
            self.files[name] = rows
            self.entries.update(rows)
        self.assertLessEqual(translations.keys(), self.entries.keys())

    def render(self):
        for name, rows in self.files.items():
            DataFile.write_json_strings(self.snapshot / name, list(rows.values()))
        texts.render_texts(self.repo, self.game, self.snapshot, self.loc)

    def roundtrip(self, deferred=()):
        self.render()
        expected = dict(STOCK)
        expected[CSV] = table(
            'Threat' if THREAT[0] in deferred else '威胁',
            'Shrouded Dweller' if DWELLER[0] in deferred else '渊幕原种',
        ).replace('Threat,fragment_swarm', '碎片集群,fragment_swarm')
        expected[JAVA] = expected[JAVA].replace(
            'Incompatible with Flux Shunt', '不兼容'
        )
        for path, keys in ((JAVA, PAIR), (HUD, (TITLE, BODY))):
            for key in keys:
                row = self.entries[key]
                if key not in deferred:
                    expected[path] = expected[path].replace(
                        row.original, row.translation, 1
                    )
        for path, content in expected.items():
            self.assertEqual((self.loc / path).read_text(encoding='utf-8'), content)
        texts.export_texts(self.repo, self.game, self.snapshot, self.loc, self.export)
        for name, rows in self.files.items():
            self.assertEqual(
                read_entries(self.export / name),
                {
                    k: replace(v, context=render_text(name, k, v.context, 3489))
                    for k, v in rows.items()
                },
            )
            self.assertEqual(read_entries(self.snapshot / name), rows)

    def test_ready_groups_and_independent_hud(self):
        self.entries[PAIR[1]].stage = -1
        self.entries[THREAT[0]].stage = 9
        self.roundtrip()
        for key in (TITLE, BODY):
            self.entries[key].stage = 0
            self.roundtrip((key,))
            self.entries[key].stage = 5

    def test_all_original_or_untranslated_values_roundtrip(self):
        for stage in (0, 2, 5):
            for key in THREAT + DWELLER + PAIR:
                row = self.entries[key]
                row.translation, row.stage = row.original if stage == 5 else '', stage
            self.roundtrip(THREAT + DWELLER + PAIR)

    def test_each_empty_or_nonempty_draft_defers_only_its_group(self):
        for group in (THREAT, DWELLER, PAIR):
            for key in group:
                row = self.entries[key]
                saved = row.translation
                for draft in ('', '待修订'):
                    with self.subTest(key=key, draft=draft):
                        row.translation, row.stage = draft, 0
                        self.roundtrip(group)
                row.translation, row.stage = saved, 5

    def test_rejects_partial_blank_or_inconsistent_effective_values(self):
        for key in (THREAT[1], DWELLER[2], *PAIR):
            row = self.entries[key]
            saved = row.translation
            for value, stage in [(row.original, 1), ('', 2), ('', 5), (' ', 1)]:
                with self.subTest(key=key, value=value, stage=stage):
                    row.translation, row.stage = value, stage
                    with self.assertRaisesRegex(ValueError, '整组'):
                        self.render()
            row.translation, row.stage = saved, 5
        for group in (THREAT, DWELLER):
            saved = self.entries[group[0]].translation
            for key in group:
                self.entries[key].translation = 'Common'
                with self.assertRaisesRegex(ValueError, '制造商'):
                    self.render()
            for key in group:
                self.entries[key].translation = saved

    def test_hullmod_placeholder_checked_before_fallback_and_on_export(self):
        row = self.entries['hull_mods.csv#other$desc']
        row.translation = '增加 %s'
        with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
            self.render()
        self.assertIn(row.key, logs.output[0])
        path = self.loc / CSV
        data = path.read_text(encoding='utf-8')
        self.assertIn('Other,other,,Threat,', data)
        row.stage = 1
        with self.assertRaisesRegex(ValueError, '%s'):
            self.render()
        row.translation = '威胁'
        self.render()
        path.write_text(data.replace(',,Threat,', ',,增加 %s,'), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '%s'):
            texts.export_texts(
                self.repo, self.game, self.snapshot, self.loc, self.export
            )

    def test_rejects_lost_duplicate_and_wrong_argument(self):
        for value in ('增加', '增加 %d', '增加 %s%s', '增加 %s%'):
            self.entries[PAIR[1]].translation = value
            with self.assertRaisesRegex(ValueError, '%s'):
                self.render()

    def test_draft_does_not_hide_missing_members_or_source_drift(self):
        for src, keys in ((CSV, THREAT), (JAVA, PAIR)):
            name = Path(src).with_suffix('.json').as_posix()
            rows = self.files[name].copy()
            rows[keys[0]].stage = 0
            for bad in ('wrong', None):
                if bad is None:
                    del rows[keys[1]]
                else:
                    rows[keys[1]].original = bad
                with self.assertRaisesRegex(ValueError, '缺失或原文不符'):
                    text_rules.fallback_keys(name, rows)

    def test_export_rejects_tampering_including_default_manufacturer(self):
        self.entries[THREAT[0]].stage = 0
        self.entries[PAIR[1]].stage = 0
        self.render()
        for src, old, new in (
            (CSV, ',fragment_swarm,Threat,', ',fragment_swarm,威胁,'),
            (CSV, ',渊幕原种,', ',Shrouded Dweller,'),
            (CSV, 'Other,other,,', 'Other,other,Common,'),
            (JAVA, FIRST, '半句'),
        ):
            path = self.loc / src
            data = path.read_text(encoding='utf-8')
            path.write_text(data.replace(old, new, 1), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '实写值'):
                texts.export_texts(
                    self.repo, self.game, self.snapshot, self.loc, self.export
                )
            path.write_text(data, encoding='utf-8')

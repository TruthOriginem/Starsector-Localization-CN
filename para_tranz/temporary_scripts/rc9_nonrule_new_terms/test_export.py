"""Isolated unit and negative-control tests for rc9_nonrule_new_terms."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc9_nonrule_new_terms import export as exporter
from para_tranz.temporary_scripts.rc9_nonrule_new_terms import manifest
from para_tranz.utils.mapping import (
    CsvMapItem,
    JavaMapItem,
    JsonMapItem,
    ParaTranzMapItem,
)
from para_tranz.utils.util import DataFile


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )


def _parse_desc_key(key: str) -> tuple[str, str, str]:
    left, col = key.split('#', 1)[1].split('$', 1)
    # key format: descriptions.csv#('id', 'TYPE')$col
    parts = [p.strip().strip("'") for p in left.strip('()').split(',')]
    return parts[0], parts[1], col


class TestRc9NonruleNewTerms(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / 'repo'
        self.core = self.root / 'core'
        self.cand = self.root / 'candidate'
        self.audit = self.root / 'audit'
        self.temp_out_base = self.root / 'temp_out'
        self.temp_out_base.mkdir(parents=True)

        self.map_items: tuple[ParaTranzMapItem, ...] = (
            CsvMapItem('csv', manifest.COMMODITIES_PATH, 'id', ['name']),
            CsvMapItem(
                'csv',
                manifest.HULLMODS_PATH,
                'id',
                ['name', 'desc', 'short', 'sModDesc', 'uiTags'],
            ),
            CsvMapItem(
                'csv',
                manifest.WEAPONS_PATH,
                'id',
                ['name', 'customPrimary', 'customPrimaryHL'],
            ),
            CsvMapItem(
                'csv',
                manifest.DESCRIPTIONS_PATH,
                ['id', 'type'],
                ['text1', 'text2', 'text3', 'text4', 'text5'],
            ),
            JsonMapItem(
                'json',
                manifest.CUSTOM_ENTITIES_PATH,
                [
                    '$.*.defaultName',
                    '$.*.nameInText',
                    '$.*.shortName',
                    '$.*.aOrAn',
                    '$.*.isOrAre',
                ],
            ),
            JsonMapItem(
                'json',
                manifest.DEFAULT_RANKS_PATH,
                ['$.ranks.*.name', '$.posts.*.name'],
            ),
            JsonMapItem(
                'json',
                'data/world/factions/*.faction',
                ['$.displayName', '$.displayNameWithArticle'],
                combined_output='data/world/factions/factions_combined.json',
            ),
            JsonMapItem(
                'json',
                'data/variants/**/*.variant',
                ['$.displayName'],
                combined_output=manifest.VARIANTS_OUTPUT,
            ),
            JavaMapItem(
                'java',
                'data/hullmods/SampleMod.java',
                include_strings=['Existing literal'],
            ),
        )
        self._build_fixture()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _build_fixture(self) -> None:
        # 1. commodities.csv
        rc8_comm = [
            {'id': 'gamma_core', 'name': 'Gamma Core'},
            {'id': 'beta_core', 'name': 'Beta Core'},
            {'id': 'alpha_core', 'name': 'Alpha Core'},
        ]
        rc9_comm = [*rc8_comm, {'id': 'parts', 'name': 'Domain-grade Parts'}]
        _write_csv(
            self.repo / 'original' / manifest.COMMODITIES_PATH, ['id', 'name'], rc8_comm
        )
        _write_csv(self.core / manifest.COMMODITIES_PATH, ['id', 'name'], rc9_comm)
        _write_csv(
            self.cand / 'overlay' / manifest.COMMODITIES_PATH, ['id', 'name'], rc9_comm
        )

        # 2. hull_mods.csv
        hm_cols = ['id', 'name', 'desc', 'short', 'sModDesc', 'uiTags']
        rc8_hm = [
            {
                'id': 'shrouded_lens',
                'name': 'Shrouded Lens',
                'desc': '<created by script>',
                'short': 'Focuses automatically.',
                'sModDesc': '',
                'uiTags': 'Special',
            }
        ]
        rc9_hm = [
            {
                'id': 'shrouded_lens',
                'name': 'Shrouded Lens',
                'desc': '<created by script>',
                'short': 'Focuses automatically.',
                'sModDesc': 'Increases the rate of fire of the Lens by %s.',
                'uiTags': 'Special',
            },
            {
                'id': 'low_maintenance',
                'name': 'Low Maintenance',
                'desc': 'Reduces the monthly maintenance supply cost by %s.',
                'short': 'Reduces maintenance cost.',
                'sModDesc': '',
                'uiTags': '',
            },
            {
                'id': 'manual_systems',
                'name': 'Manual Systems',
                'desc': 'A number of crew positions are classified as low-skilled.',
                'short': 'Reduces crew salary.',
                'sModDesc': '',
                'uiTags': '',
            },
        ]
        _write_csv(self.repo / 'original' / manifest.HULLMODS_PATH, hm_cols, rc8_hm)
        _write_csv(self.core / manifest.HULLMODS_PATH, hm_cols, rc9_hm)
        _write_csv(self.cand / 'overlay' / manifest.HULLMODS_PATH, hm_cols, rc9_hm)

        # 3. weapon_data.csv
        wd_cols = ['id', 'name', 'customPrimary', 'customPrimaryHL']
        rc8_wd = [
            {
                'id': 'heavymg',
                'name': 'Heavy Machine Gun',
                'customPrimary': '',
                'customPrimaryHL': '',
            },
            {
                'id': 'taclaser',
                'name': 'Tactical Laser',
                'customPrimary': '',
                'customPrimaryHL': '',
            },
        ]
        rc9_wd = [
            {
                'id': 'heavymg',
                'name': 'Heavy Machine Gun',
                'customPrimary': (
                    'Will target missiles if no other targets are in range.'
                ),
                'customPrimaryHL': '',
            },
            {
                'id': 'taclaser',
                'name': 'Tactical Laser',
                'customPrimary': 'Paints the target and provides targeting data.',
                'customPrimaryHL': '3% | 6% | 8% | 10% | 4',
            },
        ]
        _write_csv(self.repo / 'original' / manifest.WEAPONS_PATH, wd_cols, rc8_wd)
        _write_csv(self.core / manifest.WEAPONS_PATH, wd_cols, rc9_wd)
        _write_csv(self.cand / 'overlay' / manifest.WEAPONS_PATH, wd_cols, rc9_wd)

        # 4. descriptions.csv
        desc_cols = ['id', 'type', 'text1', 'text2', 'text3', 'text4', 'text5']
        volturn_t1 = 'Volturn possesses a thick atmosphere over a world-sea.'
        rc8_desc_map: dict[tuple[str, str], dict[str, str]] = {
            ('aspect', 'SHIP'): {
                'id': 'aspect',
                'type': 'SHIP',
                'text1': 'Aspect ship',
                'text2': manifest.UNIDENTIFIED_VESSEL,
                'text3': manifest.UNKNOWN_ENTRY_TEXT,
                'text4': '',
                'text5': '',
            },
            ('planet_volturn', 'CUSTOM'): {
                'id': 'planet_volturn',
                'type': 'CUSTOM',
                'text1': volturn_t1,
                'text2': '',
                'text3': 'Old volturn text3',
                'text4': '',
                'text5': '',
            },
        }
        for tid in manifest.THREAT_SHIP_IDS:
            rc8_desc_map[(tid, 'SHIP')] = {
                'id': tid,
                'type': 'SHIP',
                'text1': f'Closest match {tid}',
                'text2': '',
                'text3': '',
                'text4': '',
                'text5': '',
            }
        for sid in manifest.SHROUDED_SHIP_IDS:
            rc8_desc_map[(sid, 'SHIP')] = {
                'id': sid,
                'type': 'SHIP',
                'text1': f'Audio log {sid}',
                'text2': 'Unidentified Entity',
                'text3': '',
                'text4': '',
                'text5': '',
            }

        rc9_desc_map = {k: dict(v) for k, v in rc8_desc_map.items()}
        for spec in (
            *manifest.NON_TRANSLATABLE,
            *manifest.REUSABLE_SAME_SOURCE,
            *manifest.NEW_VISIBLE_EXPORTS,
        ):
            if spec.path != manifest.DESCRIPTIONS_PATH:
                continue
            rid, rtype, col = _parse_desc_key(spec.key)
            row = rc9_desc_map.setdefault(
                (rid, rtype),
                {c: '' for c in desc_cols} | {'id': rid, 'type': rtype},
            )
            if spec.key == "descriptions.csv#('distant_asteroid', 'GALLERY')$text3":
                row[col] = 'unlocked'
            elif (
                isinstance(
                    spec, (manifest.NonTranslatableSpec, manifest.ReusableKeySpec)
                )
                and spec.expected_original
            ):
                row[col] = spec.expected_original
            elif rid.startswith('planet_volturn_') and col == 'text1':
                row[col] = volturn_t1
            else:
                row[col] = f'Sample text for {rid} {rtype} {col}'

        rc8_desc_rows = list(rc8_desc_map.values())
        rc9_desc_rows = list(rc9_desc_map.values())
        _write_csv(
            self.repo / 'original' / manifest.DESCRIPTIONS_PATH,
            desc_cols,
            rc8_desc_rows,
        )
        _write_csv(self.core / manifest.DESCRIPTIONS_PATH, desc_cols, rc9_desc_rows)
        _write_csv(
            self.cand / 'overlay' / manifest.DESCRIPTIONS_PATH, desc_cols, rc9_desc_rows
        )

        # 5. custom_entities.json
        rc8_ce = {
            'inactive_gate': {
                'defaultName': 'Inactive Gate',
                'nameInText': 'inactive gate',
                'shortName': 'gate',
                'aOrAn': 'an',
            },
            'stable_location': {
                'defaultName': 'Stable Location',
                'nameInText': 'stable location',
                'shortName': 'stable location',
                'aOrAn': 'a',
                'isOrAre': 'is',
            },
        }
        rc9_ce = {
            **rc8_ce,
            'asteroid_base': {
                'defaultName': 'Asteroid Base',
                'nameInText': 'asteroid base',
                'shortName': 'asteroid base',
                'aOrAn': 'an',
                'isOrAre': 'is',
            },
        }
        _write_json(self.repo / 'original' / manifest.CUSTOM_ENTITIES_PATH, rc8_ce)
        _write_json(self.core / manifest.CUSTOM_ENTITIES_PATH, rc9_ce)
        _write_json(self.cand / 'overlay' / manifest.CUSTOM_ENTITIES_PATH, rc9_ce)

        # 6. default_ranks.json
        rc8_dr = {
            'ranks': {'citizen': {'name': 'Citizen'}},
            'posts': {'criminal': {'name': 'Criminal'}},
        }
        rc9_dr = {
            'ranks': {
                'citizen': {'name': 'Citizen'},
                'artificialIntelligence': {'name': 'Artificial Intelligence'},
                'criminal': {'name': 'Criminal'},
                'fugitive': {'name': 'Fugitive'},
            },
            'posts': {
                'criminal': {'name': 'Criminal'},
                'personnelOfficer': {'name': 'Personnel Officer'},
                'underworldBoss': {'name': 'Underworld Boss'},
                'associate_academician': {'name': 'Associate Academician'},
                'assistant_academician': {'name': 'Assistant Academician'},
                'exile': {'name': 'Exile'},
                'gammaCore': {'name': 'Gamma Core'},
                'betaCore': {'name': 'Beta Core'},
                'alphaCore': {'name': 'Alpha Core'},
            },
        }
        _write_json(self.repo / 'original' / manifest.DEFAULT_RANKS_PATH, rc8_dr)
        _write_json(self.core / manifest.DEFAULT_RANKS_PATH, rc9_dr)
        _write_json(self.cand / 'overlay' / manifest.DEFAULT_RANKS_PATH, rc9_dr)

        # 7. factions
        heg = {'displayName': 'Hegemony', 'displayNameWithArticle': 'the Hegemony'}
        achilles = {
            'displayName': 'Sindrian Reformers',
            'displayNameWithArticle': 'the Reformed Sindrian Diktat',
        }
        _write_json(self.repo / 'original/data/world/factions/hegemony.faction', heg)
        _write_json(self.core / 'data/world/factions/hegemony.faction', heg)
        _write_json(self.core / manifest.ACHILLES_FACTION_PATH, achilles)

        # 8. variants
        rc8_variants = {
            'data/variants/aurora/aurora_Assault.variant': 'Assault',
            'data/variants/aurora/aurora_Support.variant': 'Support',
            'data/variants/apogee_Starting.variant': 'Custom',
        }
        for rel_v, disp in rc8_variants.items():
            _write_json(self.repo / 'original' / rel_v, {'displayName': disp})
            _write_json(self.core / rel_v, {'displayName': disp})
            _write_json(self.cand / 'overlay' / rel_v, {'displayName': disp})

        reusable_variants = {
            'data/variants/grendel_Assault.variant': 'Assault',
            'data/variants/grendel_Support.variant': 'Support',
            'data/variants/hyperion_Starting.variant': 'Custom',
            'data/variants/mudskipper2_Starting.variant': 'Custom',
        }
        for rel_v, disp in reusable_variants.items():
            _write_json(self.core / rel_v, {'displayName': disp})

        new_variant_names = {
            'Mercenary': 'Mercenary',
            'Advanced': 'Advanced',
            'Classified': 'Classified',
            'Restricted': 'Restricted',
            'Command': 'Command',
            'Executive': 'Executive',
        }
        for spec in manifest.NEW_VISIBLE_EXPORTS:
            if spec.output_file != manifest.VARIANTS_OUTPUT:
                continue
            disp = next(
                v for k, v in new_variant_names.items() if k in Path(spec.path).stem
            )
            _write_json(self.core / spec.path, {'displayName': disp})

        # 9. Java mapped file (identical in RC8 & RC9)
        java_src = 'class SampleMod { String s = "Existing literal"; }\n'
        for base in (self.repo / 'original', self.core):
            jf = base / 'data/hullmods/SampleMod.java'
            jf.parent.mkdir(parents=True, exist_ok=True)
            jf.write_text(java_src, encoding='utf-8')

        # 10. para_tranz/output (existing RC8 keys + reusable sources)
        _write_json(
            self.repo / 'para_tranz/output' / manifest.COMMODITIES_OUTPUT,
            [
                {
                    'key': 'commodities.csv#gamma_core$name',
                    'original': 'Gamma Core',
                    'translation': 'Gamma 核心',
                    'stage': 1,
                    'context': '',
                },
                {
                    'key': 'commodities.csv#beta_core$name',
                    'original': 'Beta Core',
                    'translation': 'Beta 核心',
                    'stage': 1,
                    'context': '',
                },
                {
                    'key': 'commodities.csv#alpha_core$name',
                    'original': 'Alpha Core',
                    'translation': 'Alpha 核心',
                    'stage': 1,
                    'context': '',
                },
            ],
        )
        _write_json(
            self.repo / 'para_tranz/output' / manifest.DESCRIPTIONS_OUTPUT,
            [
                {
                    'key': "descriptions.csv#('aspect', 'SHIP')$text2",
                    'original': manifest.UNIDENTIFIED_VESSEL,
                    'translation': '不明舰船',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': "descriptions.csv#('aspect', 'SHIP')$text3",
                    'original': manifest.UNKNOWN_ENTRY_TEXT,
                    'translation': (
                        '未知条目\n\n请注册您的速子科技数据平板以获得最新资讯与功能升级。'
                    ),
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': "descriptions.csv#('planet_volturn', 'CUSTOM')$text1",
                    'original': volturn_t1,
                    'translation': 'Volturn 旧译。',
                    'stage': 5,
                    'context': '',
                },
            ],
        )
        _write_json(
            self.repo / 'para_tranz/output' / manifest.CUSTOM_ENTITIES_OUTPUT,
            [
                {
                    'key': f'{manifest.CUSTOM_ENTITIES_PATH}$.inactive_gate.aOrAn',
                    'original': 'an',
                    'translation': '一处',
                    'stage': 1,
                    'context': '',
                },
                {
                    'key': f'{manifest.CUSTOM_ENTITIES_PATH}$.stable_location.isOrAre',
                    'original': 'is',
                    'translation': '可能',
                    'stage': 1,
                    'context': '',
                },
            ],
        )
        _write_json(
            self.repo / 'para_tranz/output' / manifest.DEFAULT_RANKS_OUTPUT,
            [
                {
                    'key': f'{manifest.DEFAULT_RANKS_PATH}$.posts.criminal.name',
                    'original': 'Criminal',
                    'translation': '罪犯',
                    'stage': 1,
                    'context': '',
                }
            ],
        )
        _write_json(
            self.repo / 'para_tranz/output' / manifest.VARIANTS_OUTPUT,
            [
                {
                    'key': 'data/variants/aurora/aurora_Assault.variant$.displayName',
                    'original': 'Assault',
                    'translation': '突击',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/aurora/aurora_Support.variant$.displayName',
                    'original': 'Support',
                    'translation': '支援',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/apogee_Starting.variant$.displayName',
                    'original': 'Custom',
                    'translation': '特装',
                    'stage': 5,
                    'context': '',
                },
            ],
        )

        # 11. rc9_faction_new_fields/entries.json & docs/paratranz & audit & verified
        _write_json(
            self.repo / exporter.FACTION_NEW_FIELDS_ENTRIES,
            [
                {
                    'key': f'{manifest.ACHILLES_FACTION_PATH}$.displayName',
                    'original': 'Sindrian Reformers',
                    'translation': '',
                    'stage': 0,
                },
                {
                    'key': f'{manifest.ACHILLES_FACTION_PATH}$.displayNameWithArticle',
                    'original': 'the Reformed Sindrian Diktat',
                    'translation': '',
                    'stage': 0,
                },
            ],
        )
        (self.repo / 'docs/paratranz').mkdir(parents=True, exist_ok=True)
        (self.repo / 'docs/paratranz/ledger.tsv').write_text(
            'key\tstatus\nrules.csv#foo$text\tverified\n',
            encoding='utf-8',
        )
        _write_json(
            self.audit / 'mapped-dispositions.json',
            [
                {
                    'path': 'data/world/factions/hegemony.faction',
                    'key': 'data/world/factions/hegemony.faction$.displayName',
                    'resolution': {'status': 'verified_write'},
                }
            ],
        )
        _write_json(
            self.cand / 'verified-mapped.json',
            [
                [
                    'json',
                    'data/world/factions/hegemony.faction',
                    'data/world/factions/hegemony.faction$.displayName',
                    'verified_write',
                ]
            ],
        )

    def _run_export(self, out_name: str = 'out-ok') -> tuple[Path, dict[str, int]]:
        out_dir = self.temp_out_base / out_name
        with patch('tempfile.gettempdir', return_value=str(self.temp_out_base)):
            return exporter.export(
                repo_root=self.repo,
                core=self.core,
                candidate=self.cand,
                audit=self.audit,
                output=out_dir,
                map_items=self.map_items,
            )

    def test_manifest_partition_and_no_research_temp_reference(self) -> None:
        manifest.validate_manifest_counts()
        by_out: dict[str, int] = {}
        for spec in manifest.NEW_VISIBLE_EXPORTS:
            by_out[spec.output_file] = by_out.get(spec.output_file, 0) + 1
        self.assertEqual(
            by_out,
            {
                manifest.COMMODITIES_OUTPUT: 1,
                manifest.HULLMODS_OUTPUT: 7,
                manifest.WEAPONS_OUTPUT: 2,
                manifest.DESCRIPTIONS_OUTPUT: 71,
                manifest.CUSTOM_ENTITIES_OUTPUT: 5,
                manifest.DEFAULT_RANKS_OUTPUT: 7,
                manifest.VARIANTS_OUTPUT: 12,
            },
        )
        for mod_file in (manifest.__file__, exporter.__file__):
            txt = Path(mod_file).read_text(encoding='utf-8')
            self.assertNotIn('rc9-research-0985', txt)
            self.assertNotIn('uncovered_rc9_nonrule_mapped', txt)

    def test_export_succeeds_and_roundtrips_stage0_entries(self) -> None:
        out_dir, counts = self._run_export('out-success')
        self.assertEqual(sum(counts.values()), 105)
        self.assertEqual(
            counts,
            {
                manifest.COMMODITIES_OUTPUT: 1,
                manifest.CUSTOM_ENTITIES_OUTPUT: 5,
                manifest.HULLMODS_OUTPUT: 7,
                manifest.DESCRIPTIONS_OUTPUT: 71,
                manifest.VARIANTS_OUTPUT: 12,
                manifest.WEAPONS_OUTPUT: 2,
                manifest.DEFAULT_RANKS_OUTPUT: 7,
            },
        )

        exported_keys: set[str] = set()
        for rel_json in counts:
            loaded = DataFile.read_json_strings(out_dir / rel_json)
            self.assertEqual(len(loaded), counts[rel_json])
            for entry in loaded:
                self.assertTrue(entry.original.strip())
                self.assertEqual(entry.translation, '')
                self.assertEqual(entry.stage, 0)
                self.assertTrue(
                    entry.context.startswith('版本：0.98.5a-RC9 词条格式：v2\n')
                )
                exported_keys.add(entry.key)

        excluded_keys = {
            *(x.key for x in manifest.ALREADY_HANDLED),
            *(x.key for x in manifest.NON_TRANSLATABLE),
            *(x.key for x in manifest.REUSABLE_SAME_SOURCE),
        }
        self.assertTrue(exported_keys.isdisjoint(excluded_keys))

        summary = json.loads((out_dir / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['total_discovered'], 138)
        self.assertEqual(summary['already_handled'], 2)
        self.assertEqual(summary['non_translatable'], 2)
        self.assertEqual(
            summary['same_source_status'], {'control_review': 6, 'candidate': 23}
        )
        self.assertEqual(summary['exported'], 105)

        grammar = [
            e
            for e in DataFile.read_json_strings(
                out_dir / manifest.CUSTOM_ENTITIES_OUTPUT
            )
            if '语法留审：' in e.context
        ]
        self.assertEqual(
            {e.key: e.original for e in grammar},
            {
                f'{manifest.CUSTOM_ENTITIES_PATH}$.asteroid_base.aOrAn': 'an',
                f'{manifest.CUSTOM_ENTITIES_PATH}$.asteroid_base.isOrAre': 'is',
            },
        )
        self.assertEqual(summary['grammar_review_keys'], sorted(e.key for e in grammar))

    def test_reuse_requires_matching_audit_target_and_protects_sentinel(self) -> None:
        spec = next(x for x in manifest.REUSABLE_SAME_SOURCE if x.control_sensitive)
        target = ['csv', spec.path, spec.key]
        _write_json(self.cand / 'verified-mapped.json', [[*target, 'verified_write']])
        with self.assertRaisesRegex(exporter.ExportRejected, '回执与审计去向不符'):
            self._run_export('out-orphan-receipt')
        _write_json(
            self.audit / 'mapped-dispositions.json',
            [
                {
                    'path': spec.path,
                    'key': spec.source_key,
                    'resolution': {
                        'status': 'verified_write',
                        'additional_targets': [target],
                    },
                }
            ],
        )
        with self.assertRaisesRegex(exporter.ExportRejected, '不得替换参与判等'):
            self._run_export('out-sentinel')

    def test_rejects_grammar_review_drift(self) -> None:
        path = self.core / manifest.CUSTOM_ENTITIES_PATH
        entities = json.loads(path.read_text(encoding='utf-8'))
        entities['asteroid_base']['isOrAre'] = 'are'
        _write_json(path, entities)
        with self.assertRaisesRegex(exporter.ExportRejected, '语法留审原文漂移'):
            self._run_export('out-grammar-drift')

    def test_rejects_invalid_output_paths(self) -> None:
        with patch('tempfile.gettempdir', return_value=str(self.temp_out_base)):
            existing = self.temp_out_base / 'already-exists'
            existing.mkdir()
            with self.assertRaises(exporter.ExportRejected):
                exporter.export(
                    repo_root=self.repo,
                    core=self.core,
                    candidate=self.cand,
                    audit=self.audit,
                    output=existing,
                    map_items=self.map_items,
                )
            with self.assertRaises(exporter.ExportRejected):
                exporter.export(
                    repo_root=self.repo,
                    core=self.core,
                    candidate=self.cand,
                    audit=self.audit,
                    output=self.repo / 'inside-repo',
                    map_items=self.map_items,
                )

    def test_rejects_unclassified_new_key(self) -> None:
        _write_csv(
            self.core / manifest.COMMODITIES_PATH,
            ['id', 'name'],
            [
                {'id': 'gamma_core', 'name': 'Gamma Core'},
                {'id': 'beta_core', 'name': 'Beta Core'},
                {'id': 'alpha_core', 'name': 'Alpha Core'},
                {'id': 'parts', 'name': 'Domain-grade Parts'},
                {'id': 'surprise', 'name': 'Unexpected Commodity'},
            ],
        )
        with self.assertRaisesRegex(exporter.ExportRejected, '清单不符'):
            self._run_export('out-extra')

    def test_rejects_missing_faction_new_fields_dedup(self) -> None:
        _write_json(self.repo / exporter.FACTION_NEW_FIELDS_ENTRIES, [])
        with self.assertRaisesRegex(exporter.ExportRejected, '去重脚本缺失'):
            self._run_export('out-dedup')

    def test_rejects_control_flag_or_numeric_drift(self) -> None:
        _write_csv(
            self.core / manifest.WEAPONS_PATH,
            ['id', 'name', 'customPrimary', 'customPrimaryHL'],
            [
                {
                    'id': 'heavymg',
                    'name': 'Heavy Machine Gun',
                    'customPrimary': (
                        'Will target missiles if no other targets are in range.'
                    ),
                    'customPrimaryHL': '',
                },
                {
                    'id': 'taclaser',
                    'name': 'Tactical Laser',
                    'customPrimary': 'Paints the target and provides targeting data.',
                    'customPrimaryHL': '3% | 6% | 8% | 10% | beams',
                },
            ],
        )
        with self.assertRaisesRegex(exporter.ExportRejected, '不可译/占位词条原文漂移'):
            self._run_export('out-hl-drift')

        # Restore weapon_data and drift distant_asteroid$text3 control flag
        _write_csv(
            self.core / manifest.WEAPONS_PATH,
            ['id', 'name', 'customPrimary', 'customPrimaryHL'],
            [
                {
                    'id': 'heavymg',
                    'name': 'Heavy Machine Gun',
                    'customPrimary': (
                        'Will target missiles if no other targets are in range.'
                    ),
                    'customPrimaryHL': '',
                },
                {
                    'id': 'taclaser',
                    'name': 'Tactical Laser',
                    'customPrimary': 'Paints the target and provides targeting data.',
                    'customPrimaryHL': '3% | 6% | 8% | 10% | 4',
                },
            ],
        )
        desc_path = self.core / manifest.DESCRIPTIONS_PATH
        with desc_path.open(encoding='utf-8', newline='') as handle:
            rows = list(csv.DictReader(handle))
            cols = list(rows[0].keys())
        for row in rows:
            if row['id'] == 'distant_asteroid' and row['type'] == 'GALLERY':
                row['text3'] = 'locked'
        _write_csv(desc_path, cols, rows)
        with self.assertRaisesRegex(exporter.ExportRejected, '不可译/占位词条原文漂移'):
            self._run_export('out-flag-drift')

    def test_rejects_missing_reusable_source_translation(self) -> None:
        _write_json(
            self.repo / 'para_tranz/output' / manifest.VARIANTS_OUTPUT,
            [
                {
                    'key': 'data/variants/aurora/aurora_Assault.variant$.displayName',
                    'original': 'Assault',
                    'translation': '',
                    'stage': 0,
                    'context': '',
                }
            ],
        )
        with self.assertRaisesRegex(exporter.ExportRejected, '可复用同源旧译缺失'):
            self._run_export('out-reusable-missing')

    def test_rejects_ledger_and_overlay_conflicts(self) -> None:
        (self.repo / 'docs/paratranz/ledger.tsv').write_text(
            'key\tstatus\ncommodities.csv#parts$name\tverified\n',
            encoding='utf-8',
        )
        with self.assertRaisesRegex(exporter.ExportRejected, 'docs/paratranz'):
            self._run_export('out-ledger-hit')

        (self.repo / 'docs/paratranz/ledger.tsv').write_text(
            'key\tstatus\nrules.csv#foo$text\tverified\n',
            encoding='utf-8',
        )
        _write_csv(
            self.cand / 'overlay' / manifest.COMMODITIES_PATH,
            ['id', 'name'],
            [
                {'id': 'gamma_core', 'name': 'Gamma Core'},
                {'id': 'beta_core', 'name': 'Beta Core'},
                {'id': 'alpha_core', 'name': 'Alpha Core'},
                {'id': 'parts', 'name': '领域级零件'},
            ],
        )
        with self.assertRaisesRegex(exporter.ExportRejected, 'candidate/overlay'):
            self._run_export('out-overlay-drift')

    def test_rejects_same_file_existing_translation_and_java_new_include(self) -> None:
        _write_json(
            self.repo / 'para_tranz/output' / manifest.VARIANTS_OUTPUT,
            [
                {
                    'key': 'data/variants/aurora/aurora_Assault.variant$.displayName',
                    'original': 'Assault',
                    'translation': '突击',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/aurora/aurora_Support.variant$.displayName',
                    'original': 'Support',
                    'translation': '支援',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/apogee_Starting.variant$.displayName',
                    'original': 'Custom',
                    'translation': '特装',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/fake_Mercenary.variant$.displayName',
                    'original': 'Mercenary',
                    'translation': '佣兵',
                    'stage': 5,
                    'context': '',
                },
            ],
        )
        with self.assertRaisesRegex(exporter.ExportRejected, '已存在相同原文的旧译'):
            self._run_export('out-dup-orig')

        # Restore clean variants_combined.json and trigger Java include_strings guard
        _write_json(
            self.repo / 'para_tranz/output' / manifest.VARIANTS_OUTPUT,
            [
                {
                    'key': 'data/variants/aurora/aurora_Assault.variant$.displayName',
                    'original': 'Assault',
                    'translation': '突击',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/aurora/aurora_Support.variant$.displayName',
                    'original': 'Support',
                    'translation': '支援',
                    'stage': 5,
                    'context': '',
                },
                {
                    'key': 'data/variants/apogee_Starting.variant$.displayName',
                    'original': 'Custom',
                    'translation': '特装',
                    'stage': 5,
                    'context': '',
                },
            ],
        )
        jf = self.core / 'data/hullmods/SampleMod.java'
        jf.write_text(
            'class SampleMod { '
            'String s = "Existing literal"; '
            'String n = "New lit"; }\n',
            encoding='utf-8',
        )
        items = list(self.map_items[:-1]) + [
            JavaMapItem(
                'java',
                'data/hullmods/SampleMod.java',
                include_strings=['Existing literal', 'New lit'],
            )
        ]
        with patch('tempfile.gettempdir', return_value=str(self.temp_out_base)):
            with self.assertRaisesRegex(
                exporter.ExportRejected, 'Java 新增白名单字面量'
            ):
                exporter.export(
                    repo_root=self.repo,
                    core=self.core,
                    candidate=self.cand,
                    audit=self.audit,
                    output=self.temp_out_base / 'out-java-new',
                    map_items=items,
                )


if __name__ == '__main__':
    unittest.main()

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.utils.util import DataFile
from ss_tool import intel_tags, jars, texts
from ss_tool import unidentified_vessel as vessel


class IntelAndVesselTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.game = self.repo / 'game'
        self.core = self.game / 'starsector-core'
        self.snapshot = self.repo / 'para_tranz/output'
        self.loc = self.repo / 'localization'
        self.export = self.repo / 'export'
        self.stock_tags = self.core / intel_tags.PATH
        self.stock_tags.parent.mkdir(parents=True)
        self.stock_tags.write_text(
            '{\n# "Local":{"width":118},\n"New":{"name":"New","sort":10},\n}',
            encoding='utf-8',
        )
        path = self.core / vessel.PATH
        path.parent.mkdir(parents=True)
        with path.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['id', 'type', 'text1', 'text2', 'text3'])
            for ship in sorted(vessel.SHIPS):
                writer.writerow([ship, 'SHIP', 'first', vessel.ENGLISH, 'third'])
            writer.writerow(['other', 'SHIP', 'first', 'second', 'third'])
            writer.writerow(['other', 'PLANET', 'first', vessel.ENGLISH, 'third'])
        self.snapshot.mkdir(parents=True)
        mapping = [
            {'type': 'json', 'path': intel_tags.PATH, 'text_paths': ['$.*.name']},
            {
                'type': 'csv',
                'path': vessel.PATH,
                'id_column_name': ['id', 'type'],
                'text_column_names': ['text1', 'text2', 'text3'],
            },
        ]
        (self.snapshot.parent / 'para_tranz_map.json').write_text(
            json.dumps(mapping), encoding='utf-8'
        )
        for name, files in texts._group(self.repo, self.game, self.core).items():
            found = texts._extracted(files)
            entries = [row for _, row in found.values()]
            for row in entries:
                row.translation, row.stage = '', 0
            DataFile.write_json_strings(self.snapshot / name, entries)
        self.desc = self.snapshot / vessel.SNAPSHOT
        self.tags = self.snapshot / intel_tags.PATH

    def render(self):
        texts.render_texts(self.repo, self.game, self.snapshot, self.loc)

    def captions(self, translation):
        entries = texts._entries(self.desc)
        for key, entry in entries.items():
            if entry.original == vessel.ENGLISH and "'SHIP'" in key:
                entry.translation, entry.stage = translation, 1 if translation else 0
        DataFile.write_json_strings(self.desc, list(entries.values()))
        return entries

    def test_tag_names_are_normal_translatable_fields_and_stock_is_unchanged(self):
        stock = self.stock_tags.read_bytes()
        rows = texts._entries(self.tags)
        self.assertEqual(len(rows), 5)
        for name, label in zip(
            ('Bounties', 'Gates', 'Local', 'Missions'),
            ('赏金', '', '本地', '任务'),
            strict=True,
        ):
            entry = rows[f'{intel_tags.PATH}$.{name}.name']
            self.assertEqual(entry.original, name)
            entry.translation, entry.stage = label, 1 if label else 0
        DataFile.write_json_strings(self.tags, list(rows.values()))
        self.render()
        result = (self.loc / intel_tags.PATH).read_text(encoding='utf-8')
        self.assertIn('# "Local":{"width":118}', result)
        self.assertEqual(
            AlexsonParser(result).parse().to_dict_or_array(),
            {
                'New': {'name': 'New', 'sort': 10},
                'Bounties': {'name': '赏金'},
                'Gates': {'name': 'Gates'},
                'Local': {'name': '本地'},
                'Missions': {'name': '任务'},
            },
        )
        texts.export_texts(self.repo, self.game, self.snapshot, self.loc, self.export)
        for path in (self.desc, self.tags):
            actual = self.export / path.relative_to(self.snapshot)
            self.assertEqual(texts._entries(actual), texts._entries(path))
        self.assertEqual(self.stock_tags.read_bytes(), stock)
        raw = texts._group(self.repo, self.game, self.core, include_intel_tags=False)
        self.assertEqual(len(texts._extracted(raw[intel_tags.PATH])), 1)

    def test_rejects_stock_collision_or_non_name_tag_overrides(self):
        self.render()
        tag_file = self.loc / intel_tags.PATH
        for item in ({'name': '本地', 'width': 120}, {}, None):
            data: dict[str, object] = {tag: {'name': tag} for tag in intel_tags.TAGS}
            data['Local'] = item
            tag_file.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Local'):
                texts.export_texts(
                    self.repo, self.game, self.snapshot, self.loc, self.export
                )
        self.stock_tags.write_text('{"Gates":{"name":"Gates"}}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Gates'):
            self.render()

    def test_predicate_and_output_are_checked_in_both_languages(self):
        for translation, predicate in [
            ('', 'unidentified vessel'),
            ('不明舰船', '不明舰船'),
        ]:
            entries = self.captions(translation)
            self.assertEqual(vessel.predicate(entries), predicate)
            self.render()
            path = self.loc / vessel.PATH
            vessel.verify(path, predicate)
            with self.assertRaisesRegex(ValueError, '实写值'):
                vessel.verify(
                    path, '不明舰船' if not translation else 'unidentified vessel'
                )
            raw = path.read_text(encoding='utf-8')
            for bad in (
                f'first,  {predicate.upper()} ',
                f'"{predicate}\nnext",No description... yet',
            ):
                path.write_text(raw.replace('first,second', bad), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, '误命中.*other'):
                    texts.export_texts(
                        self.repo, self.game, self.snapshot, self.loc, self.export
                    )

    def test_draft_defers_vessel_group_without_erasing_reviewed_captions(self):
        entries = self.captions(vessel.CHINESE)
        for i, key in enumerate(sorted(vessel.KEYS)):
            entries[key].stage = 0 if i < 6 else 5
        DataFile.write_json_strings(self.desc, list(entries.values()))
        self.assertEqual(vessel.predicate(entries), 'unidentified vessel')
        self.render()
        vessel.verify(self.loc / vessel.PATH, 'unidentified vessel')
        texts.export_texts(self.repo, self.game, self.snapshot, self.loc, self.export)
        self.assertEqual(texts._entries(self.export / vessel.SNAPSHOT), entries)
        for key in vessel.KEYS:
            if entries[key].stage == 0:
                entries[key].stage = 1
        DataFile.write_json_strings(self.desc, list(entries.values()))
        self.render()
        vessel.verify(self.loc / vessel.PATH, vessel.CHINESE)

    def test_rejects_wrong_source_mixed_languages_and_intentional_empty(self):
        entries = self.captions('不明舰船')
        key = "descriptions.csv#('aspect', 'SHIP')$text2"
        for translation, stage in [
            ('', 0),
            ('', 2),
            ('', 5),
            ('不明', 1),
            (' 不明舰船', 1),
        ]:
            entries[key].translation, entries[key].stage = translation, stage
            with self.assertRaisesRegex(ValueError, '全中或全英'):
                vessel.predicate(entries)
        entries[key].original = 'other'
        with self.assertRaisesRegex(ValueError, 'aspect'):
            vessel.predicate(entries)
        del entries[key]
        with self.assertRaisesRegex(ValueError, 'aspect'):
            vessel.predicate(entries)

    def test_jar_plan_uses_effective_values_and_stops_before_java_on_mixture(self):
        with (
            patch.object(jars, 'merge_manifest'),
            patch.object(jars, '_check_numbering'),
            patch.object(jars, 'import_snapshots'),
            patch.object(jars, '_prepare_java'),
            patch.object(jars, '_run_java') as java,
        ):
            entries = self.captions('不明舰船')
            work = self.repo / 'work'
            jars.validate_jars(self.repo, self.snapshot, work)
            self.assertEqual(
                (work / 'writes' / vessel.PLAN).read_bytes(), '不明舰船'.encode()
            )
            java.reset_mock()
            entries["descriptions.csv#('aspect', 'SHIP')$text2"].translation = ''
            DataFile.write_json_strings(self.desc, list(entries.values()))
            with self.assertRaisesRegex(ValueError, '全中或全英'):
                jars.validate_jars(self.repo, self.snapshot, self.repo / 'bad')
            java.assert_not_called()

    def test_jar_only_build_requires_stock_and_rejects_partial_snapshot(self):
        def run(repo, project, work, main, args, *, compile):
            if main == 'SnapshotPlanCheck':
                (work / 'java-temp').mkdir()
            if main == 'BuildMain':
                self.assertEqual(
                    (args[-2] / vessel.PLAN).read_bytes(), b'unidentified vessel'
                )
                args[-1].mkdir()
                for name in jars.BUILD_INPUTS:
                    (args[-1] / name).touch()

        with (
            patch.object(jars, 'merge_manifest'),
            patch.object(jars, '_check_numbering'),
            patch.object(jars, 'import_snapshots'),
            patch.object(jars, '_prepare_java'),
            patch.object(jars, '_run_java', side_effect=run),
        ):
            pure = self.repo / 'pure'
            pure.mkdir()
            jars.build_jars(self.repo, self.game, pure, self.repo / 'build')
            (pure / 'data').mkdir()
            with self.assertRaisesRegex(ValueError, 'descriptions'):
                jars.build_jars(self.repo, self.game, pure, self.repo / 'partial')

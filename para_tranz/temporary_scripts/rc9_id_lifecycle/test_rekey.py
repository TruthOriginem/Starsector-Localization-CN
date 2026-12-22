"""Isolated rekey replay and guard regression tests."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.jar_loader.v3_catalog import split_manifest
from para_tranz.temporary_scripts.legacy_v3_snapshot import _Site, import_snapshot
from para_tranz.temporary_scripts.rc9_id_lifecycle import rekey


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.v3 = self.root / 'v3'
        self.bindings = self.v3 / 'bindings'
        self.formal = self.root / 'formal'
        self.work = self.root / 'work'
        for directory in (
            self.v3 / 'stable',
            self.v3 / 'review_groups',
            self.bindings,
            self.formal / 'writes',
            self.work,
        ):
            directory.mkdir(parents=True)
        self.jar = 'starfarer.api.jar'
        self.old = f'{self.jar}#900001'
        self.other = f'{self.jar}#000002'
        self.new = f'{self.jar}#007469'
        manifest = self.formal / f'{self.jar}.tsv'
        manifest.write_text(
            _Site(self.old, 'a/A', 'm', '()V', 0, '50%', '50%草稿').render_write(
                '50%草稿'
            )
            + _Site(self.other, 'a/A', 'm', '()V', 1, 'Hello', '草稿').render_write(
                '草稿'
            ),
            encoding='utf-8',
            newline='\n',
        )
        stable = self.v3 / 'stable' / manifest.name
        bindings = self.bindings / manifest.name
        split_manifest(manifest, stable, bindings)
        (self.v3 / 'review_groups' / manifest.name).write_text(
            f'group\tkey\ng\t{self.old}\ng\t{self.other}\n', encoding='utf-8'
        )
        (self.formal / f'{self.jar}.groups.tsv').write_bytes(
            (self.v3 / 'review_groups' / manifest.name).read_bytes()
        )
        percent = self.bindings / f'{self.jar}.literal-percent.tsv'
        percent.write_text(
            '\n'.join(bindings.read_text(encoding='utf-8').splitlines()[:2]) + '\n',
            encoding='utf-8',
        )
        self.rows = [
            {'key': self.old, 'original': '50%', 'translation': '50%译文', 'stage': 5},
            {'key': self.other, 'original': 'Hello', 'translation': '你好', 'stage': 5},
        ]
        self.preview = self.formal / f'{self.jar}.guard-pass-preview.json'
        self.save_preview()
        import_snapshot(
            manifest,
            self.preview,
            self.formal / 'writes' / f'{self.jar}.writes.tsv',
            literal_percent_sites=percent,
            review_groups=self.v3 / 'review_groups' / manifest.name,
        )
        self.addCleanup(patch.stopall)
        patch.object(rekey, 'V3', self.v3).start()
        patch.object(rekey, 'BINDINGS', self.bindings).start()

    def save_preview(self):
        self.preview.write_text(
            json.dumps(self.rows, ensure_ascii=False), encoding='utf-8'
        )

    def run_replay(self, aliases):
        return rekey.replay(self.formal, self.jar, aliases, self.work)

    def test_replay(self):
        self.assertEqual(
            self.run_replay({self.old: self.new}),
            {
                'writes': 2,
                'rekeyed_group_members': 1,
                'draft_writes': 0,
                'originals_with_distinct_translations': 0,
            },
        )

    def test_invalid_aliases(self):
        for aliases in (
            {},
            {self.old: 'starfarer.api.jar#000000'},
            {self.old: self.other},
            {self.old: 'starfarer_obf.jar#007469'},
            {f'{self.jar}#900099': self.new},
            {self.other: self.new},
        ):
            with self.subTest(aliases=aliases), self.assertRaises(ValueError):
                self.run_replay(aliases)
            for path in self.work.iterdir():
                path.unlink()

    def test_removed_group_member_cannot_silently_pass(self):
        (self.v3 / 'review_groups' / f'{self.jar}.tsv').write_text(
            f'group\tkey\ng\t{self.other}\n', encoding='utf-8'
        )
        with self.assertRaisesRegex(ValueError, 'membership drift'):
            self.run_replay({self.old: self.new})

    def test_group_guard(self):
        self.rows[1]['stage'] = 0
        self.save_preview()
        with self.assertRaisesRegex(ValueError, 'review group'):
            self.run_replay({self.old: self.new})

    def test_percent_guard(self):
        self.rows[0]['translation'] = '60%译文'
        self.save_preview()
        with self.assertRaisesRegex(ValueError, 'literal percentages differ'):
            self.run_replay({self.old: self.new})

    def test_formal_writes_drift(self):
        (self.formal / 'writes' / f'{self.jar}.writes.tsv').write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'restored writes differ'):
            self.run_replay({self.old: self.new})


if __name__ == '__main__':
    unittest.main()

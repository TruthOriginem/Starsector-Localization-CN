import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rc9_extras as extras
from rehearsal_audit import expected_tree, tree
from rehearsal_transaction import ChangeSet, InjectedFailure


class ExtendedPreviewTest(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.temp = Path(area.name).resolve()
        self.donor = self.temp / 'localization'
        (self.donor / 'graphics/ui').mkdir(parents=True)
        for name in extras.ART | {extras.LICENSE, extras.VERSION}:
            shutil.copyfile(extras.ROOT / 'localization' / name, self.donor / name)

    def test_preview_uses_only_fixed_fields_and_preserves_license(self):
        old = self.donor / extras.VERSION
        data = json.loads(old.read_bytes())
        data.update(version_file_url='stale', release_url='stale', unknown='other')
        old.write_bytes(extras.encode(data))
        files = extras._donors(self.donor)
        self.assertEqual(set(files), extras.ART | {extras.LICENSE})
        self.assertEqual(
            files[extras.LICENSE], (self.donor / extras.LICENSE).read_bytes()
        )
        self.assertEqual(
            extras.metadata('lantinghei'),
            {
                'name': '远行星号中文汉化包',
                'language': 'zh-Hans',
                'author': '远星汉化组',
                'branch': 'master',
                'version': '0.0.0-preview',
                'game_version': '0.98.5a-RC9',
            },
        )
        for profile in ('simsong', 'zongyi'):
            self.assertEqual(
                extras.metadata(profile),
                extras.metadata('lantinghei') | {'branch': 'font-' + profile},
            )
        with self.assertRaisesRegex(ValueError, '未知字体'):
            extras.metadata('other')
        self.assertEqual(old.read_bytes(), extras.encode(data))
        for key in ('name', 'author', 'language', 'branch', 'game_version'):
            old.write_bytes(extras.encode(data | {key: '错版'}))
            with self.subTest(key=key), self.assertRaises(ValueError):
                extras._donors(self.donor)

    def test_button_or_license_substitution(self):
        for name, replacement in (
            (
                'graphics/ui/play_button0.png',
                (self.donor / 'graphics/ui/play_button1.png').read_bytes(),
            ),
            (extras.LICENSE, b'other'),
        ):
            path = self.donor / name
            original = path.read_bytes()
            path.write_bytes(replacement)
            with (
                self.subTest(path=name),
                self.assertRaisesRegex(ValueError, '界面图或许可'),
            ):
                extras._donors(self.donor)
            path.write_bytes(original)

    def test_wrong_stock_and_existing_metadata_rejected_before_java(self):
        with mock.patch.object(extras, '_migrate') as java:
            for stock in (
                {},
                dict.fromkeys(extras.ART, 'wrong'),
                {extras.VERSION: 'old'},
                {extras.LICENSE: 'old'},
            ):
                with self.subTest(stock=stock), self.assertRaises(ValueError):
                    extras.prepare(self.temp, self.temp / 'core', stock)
            java.assert_not_called()

    def test_migrated_layer_must_match_four_checked_sources(self):
        stock = dict.fromkeys(extras.ART, 'test')
        stage = self.temp / 'stage'
        shutil.copytree(self.donor / 'graphics', stage / 'graphics')
        with (
            mock.patch.object(
                extras, 'STOCK_SHA256', hashlib.sha256(extras.encode(stock)).hexdigest()
            ),
            mock.patch.object(extras, '_migrate', return_value=stage),
        ):

            def check():
                return extras.prepare(self.temp, self.temp / 'core', stock)

            self.assertEqual(check(), extras._donors(self.donor))
            extra = stage / 'graphics/ui/starsector_title_alpha.png'
            extra.write_bytes(b'held')
            with self.assertRaises(AssertionError):
                check()
            extra.unlink()
            button = stage / 'graphics/ui/play_button0.png'
            button.write_bytes(b'changed')
            with self.assertRaises(AssertionError):
                check()
            button.unlink()
            with self.assertRaises(AssertionError):
                check()

    def test_restoration_includes_new_metadata_and_replaced_images(self):
        game = self.temp / 'game'
        core = game / 'starsector-core'
        (core / 'graphics/ui').mkdir(parents=True)
        for image in extras.ART:
            (core / image).write_bytes(b'old')
        files = extras._donors(self.donor)
        files[extras.VERSION] = extras.encode(extras.metadata('simsong'))
        (self.donor / extras.VERSION).write_bytes(files[extras.VERSION])
        profile = {
            k: {'sha256': hashlib.sha256(v).hexdigest()} for k, v in files.items()
        }
        before = tree(game)
        after = expected_tree(before, profile, b'')
        change = ChangeSet(self.temp, self.donor, before, after)
        with self.assertRaises(InjectedFailure):
            change.apply(b'', fail_after=6)
        self.assertEqual(tree(game), before)
        change = ChangeSet(self.temp, self.donor, before, after)
        change.apply(b'')
        self.assertEqual(tree(game), after)
        version = core / extras.VERSION
        version.write_bytes(b'player edit')
        edited = tree(game)
        with self.assertRaises(ValueError):
            change.restore()
        self.assertEqual(tree(game), edited)
        version.write_bytes(files[extras.VERSION])
        change.restore()
        self.assertEqual(tree(game), before)

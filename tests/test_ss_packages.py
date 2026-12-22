import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from ss_tool import packages

REPO = Path(__file__).resolve().parents[1]


class PackagesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.game = self.root / 'game'
        self.game.mkdir()
        (self.game / 'starsector-core').mkdir()
        (self.game / 'starsector-core/original.txt').write_text(
            'original', encoding='utf-8'
        )
        (self.game / 'starsector-core/overlay.txt').write_text('old', encoding='utf-8')
        self.dest = self.root / 'dest'
        self.dest.mkdir()
        self.builds = {}
        for font, branch in packages._BRANCHES.items():
            build = self.root / font
            build.mkdir()
            (build / 'localization_version.json').write_text(
                json.dumps(
                    {
                        'version': '2026.12.14',
                        'game_version': '0.98.5a-RC10',
                        'branch': branch,
                        'version_file_url': (
                            'https://raw.githubusercontent.com/TruthOriginem/'
                            'Starsector-Localization-CN/master/localization/localization_version.json'
                        ),
                        'release_url': 'https://www.fossic.org/',
                    }
                ),
                encoding='utf-8',
            )
            (build / 'overlay.txt').write_text(font, encoding='utf-8')
            settings = build / 'data/config/settings.json'
            settings.parent.mkdir(parents=True)
            settings.write_text(
                '{\n"cjkMode":true,\n"showCNTranslationCredits":true,\n'
                '"designTypeColors": {\n "中文": [1, 2, 3, 4],\n},\n}\n',
                encoding='utf-8',
            )
            self.builds[font] = build

    def test_zip_variants_and_full_overlay(self):
        paths = packages.package(REPO, self.game, self.builds, self.dest, format='zip')
        self.assertEqual(len(paths), 3)
        for font, path in zip(self.builds, paths):
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(
                    archive.read('localization/overlay.txt').decode(), font
                )
                self.assertIn('备份', archive.read('安装说明.txt').decode('utf-8'))
                self.assertIn(
                    'localization/data/config/settings.json', archive.namelist()
                )
        full_dest = self.root / 'full'
        full_dest.mkdir()
        (path,) = packages.package(
            REPO,
            self.game,
            {'simsong': self.builds['simsong']},
            full_dest,
            full=True,
            format='zip',
        )
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(archive.read('starsector-core/overlay.txt'), b'simsong')
            self.assertEqual(archive.read('starsector-core/original.txt'), b'original')
            self.assertNotIn('安装说明.txt', archive.namelist())

    def test_invalid_metadata_rejected_before_packaging(self):
        path = self.builds['simsong'] / 'localization_version.json'
        valid = json.loads(path.read_text(encoding='utf-8'))
        cases = (
            ('version', '2026.02.29'),
            ('version', '2026.2.01'),
            ('game_version', '0.98a-RC8'),
            ('branch', 'font-zongyi'),
            (
                'version_file_url',
                valid['version_file_url'].replace('/master/', '/font-simsong/'),
            ),
            ('release_url', 'https://example.com/'),
        )
        for key, value in cases:
            with self.subTest(key=key, value=value):
                path.write_text(json.dumps({**valid, key: value}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    packages.package(
                        REPO, self.game, self.builds, self.dest, format='zip'
                    )
                self.assertEqual(list(self.dest.iterdir()), [])

    def test_failure_removes_outputs(self):
        with mock.patch.object(
            packages.preview_inno, 'build_exe', side_effect=RuntimeError('失败')
        ):
            with self.assertRaises(RuntimeError):
                packages.package(REPO, self.game, self.builds, self.dest, format='all')
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_real_compiler_without_running_installers(self):
        try:
            packages.make_exe.find_iscc()
        except RuntimeError:
            self.skipTest('未安装 Inno Setup 6')
        for full in (False, True):
            with self.subTest(full=full):
                dest = self.root / ('full-exe' if full else 'exe')
                dest.mkdir()
                (path,) = packages.package(
                    REPO,
                    self.game,
                    {'lantinghei': self.builds['lantinghei']},
                    dest,
                    full=full,
                    format='exe',
                )
                self.assertEqual(path.read_bytes()[:2], b'MZ')
                self.assertNotIn('预览', path.name)


if __name__ == '__main__':
    unittest.main()

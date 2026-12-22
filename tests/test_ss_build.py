import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ss_tool import build


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.game = self.root / 'game'
        self.game.mkdir()
        self.work = self.root / 'work'
        loc = self.repo / 'localization'
        loc.mkdir()
        (loc / 'text.txt').write_text('译文', encoding='utf-8')
        (loc / 'localization_version.json').write_text(
            '{"branch":"master","version":"2026.12.14","game_version":"0.98.5a-RC10","version_file_url":"https://raw.githubusercontent.com/TruthOriginem/Starsector-Localization-CN/master/localization/localization_version.json","release_url":"https://www.fossic.org/"}',
            encoding='utf-8',
        )
        for rel in build.STATIC_FILES - {'localization_version.json'}:
            asset = loc / rel
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_bytes(b'asset')
        for name in ('common', *build._BRANCHES):
            layer = self.repo / 'fonts' / name / 'graphics/fonts'
            layer.mkdir(parents=True)
            for file in (
                Path(__file__).resolve().parents[1] / 'fonts' / name / 'graphics/fonts'
            ).iterdir():
                (layer / file.name).write_text(name, encoding='utf-8')

    @staticmethod
    def render(repo, game, snapshot, dest):
        (dest / 'text.txt').write_text('译文', encoding='utf-8')

    def test_assemble_all_and_validate_text(self):
        def jars(repo, game, snapshot, work):
            work.mkdir()
            for name in build.jars.BUILD_INPUTS:
                (work / name).write_bytes(b'jar')
            return work

        with (
            patch.object(build.texts, 'render_texts', side_effect=self.render),
            patch.object(build.jars, 'build_jars', side_effect=jars) as mocked,
        ):
            result = build.assemble(self.repo, self.game, self.work, 'all')
        self.assertEqual(mocked.call_count, 1)
        for name, path in result.items():
            self.assertEqual(
                (path / 'graphics/fonts/insignia15LTaa.fnt').read_text(
                    encoding='utf-8'
                ),
                name,
            )
            self.assertEqual(
                json.loads(
                    (path / 'localization_version.json').read_text(encoding='utf-8')
                )['branch'],
                build._BRANCHES[name],
            )
            self.assertTrue(
                all((path / jar).is_file() for jar in build.jars.BUILD_INPUTS)
            )

            self.assertEqual(
                (path / 'graphics/fonts/victor10_cn.png').read_bytes(), b'common'
            )
            self.assertEqual(len(list((path / 'graphics/fonts').iterdir())), 22)
            self.assertTrue(all((path / rel).is_file() for rel in build.STATIC_FILES))

    def test_rejects_unexpected_or_missing_layers_before_jar_build(self):
        cases = (
            'localization/data/campaign/reports.csv',
            'localization/graphics/ui/launcher_bg.jpg',
            'localization/data/campaign/procgen/name_gen_data.csv',
            'localization/localization_license.txt',
            'localization/text.txt',
            'fonts/common/localization_version.json',
            'fonts/common/graphics/fonts/victor10_cn.png',
            'fonts/zongyi/graphics/fonts/victor10.fnt',
            'fonts/simsong/graphics/fonts/insignia21LTaa_0.png',
            'fonts/lantinghei/text.txt',
        )
        with (
            patch.object(build.texts, 'render_texts', self.render),
            patch.object(build.jars, 'build_jars') as jars,
        ):
            for index, rel in enumerate(cases):
                file = self.repo / rel
                old = file.read_bytes() if file.exists() else None
                if old is None:
                    file.write_bytes(b'unexpected')
                else:
                    file.unlink()
                with (
                    self.subTest(rel=rel),
                    self.assertRaisesRegex(ValueError, '清单不一致'),
                ):
                    build.assemble(
                        self.repo, self.game, self.root / f'case{index}', 'all'
                    )
                if old is None:
                    file.unlink()
                else:
                    file.write_bytes(old)
            jars.assert_not_called()

    def test_rejects_rendered_static_file_even_if_identical(self):
        def render(repo, game, snapshot, dest):
            self.render(repo, game, snapshot, dest)
            (dest / 'localization_license.txt').write_bytes(b'asset')

        with (
            patch.object(build.texts, 'render_texts', render),
            patch.object(build.jars, 'build_jars') as jars,
        ):
            with self.assertRaisesRegex(ValueError, '覆盖静态文件'):
                build.assemble(self.repo, self.game, self.work, 'all')
            jars.assert_not_called()

    def test_rejects_invalid_source_metadata_before_build(self):
        path = self.repo / 'localization/localization_version.json'
        valid = json.loads(path.read_text(encoding='utf-8'))
        cases = (
            ('version', '2026.02.29'),
            ('game_version', '0.98a-RC8'),
            ('branch', 'font-simsong'),
            (
                'version_file_url',
                valid['version_file_url'].replace('/master/', '/font-simsong/'),
            ),
            ('release_url', 'https://example.com/'),
        )
        for index, (key, value) in enumerate(cases):
            with self.subTest(key=key):
                path.write_text(json.dumps({**valid, key: value}), encoding='utf-8')
                with patch.object(build.texts, 'render_texts') as render:
                    with self.assertRaises(ValueError):
                        build.assemble(
                            self.repo, self.game, self.root / f'bad{index}', 'all'
                        )
                    render.assert_not_called()

    def test_rejects_mismatch_and_old_assets(self):
        def render(repo, game, snapshot, dest):
            (dest / 'text.txt').write_text('不同', encoding='utf-8')

        with (
            patch.object(build.texts, 'render_texts', side_effect=render),
            patch.object(build.jars, 'build_jars') as mocked,
        ):
            with self.assertRaisesRegex(ValueError, '不一致'):
                build.assemble(self.repo, self.game, self.work, 'simsong')
            mocked.assert_not_called()
        (self.repo / 'localization' / 'old.jar').write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, '旧 Jar'):
            build.assemble(self.repo, self.game, self.root / 'work2', 'simsong')

    def test_clean_rejects_untracked_and_staged(self):
        def git(*args):
            subprocess.run(
                ['git', '-C', str(self.repo), *args], check=True, capture_output=True
            )

        git('init')
        git('config', 'user.name', 'Test')
        git('config', 'user.email', 'test@example.invalid')
        (self.repo / '.gitignore').write_text('*.bak\n', encoding='utf-8')
        git('add', '.')
        git('commit', '-m', 'fixture')
        self.assertEqual(
            build.ensure_clean(self.repo),
            subprocess.check_output(
                ['git', '-C', str(self.repo), 'rev-parse', 'HEAD'], text=True
            ).strip(),
        )
        ignored = self.repo / 'localization/old.bak'
        ignored.write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, '忽略'):
            build.ensure_clean(self.repo)
        ignored.unlink()
        extra = self.repo / 'extra'
        extra.write_text('x', encoding='utf-8')
        with self.assertRaises(ValueError):
            build.ensure_clean(self.repo)
        git('add', 'extra')
        with self.assertRaises(ValueError):
            build.ensure_clean(self.repo)


if __name__ == '__main__':
    unittest.main()

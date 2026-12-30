import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ss_tool import actions, build, files, jars, packages, stock, sync, texts
from ss_tool.paths import RepoPaths
from tests.fixtures import copy_exclusions


class ActionsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.root / '仓库'
        self.game = self.root / '游戏'
        self.core = self.game / 'starsector-core'
        self.snapshot = RepoPaths(self.repo).snapshot
        self.snapshot.mkdir(parents=True)
        copy_exclusions(self.repo)
        self.manifest = RepoPaths(self.repo).stock_manifest
        self.enterContext(patch.object(actions, '_REPO', self.repo))
        self.enterContext(patch.dict(os.environ, ORIGINAL_GAME_FOLDER=str(self.game)))
        self.console = self.enterContext(redirect_stdout(io.StringIO()))
        mapping_path = RepoPaths(self.repo).text_mapping
        mapping_path.parent.mkdir()
        mapping_path.write_text(
            '[{"type":"txt","path":"data/**/*.txt"}]', encoding='utf-8'
        )
        for path in (
            *jars.BUILD_INPUTS,
            'starfarer.api.zip',
            'data/start.txt',
            'data/sub/1.txt',
            'data/campaign/procgen/name_gen_data.csv',
            'graphics/fonts/victor10.fnt',
            'graphics/fonts/victor10_0.png',
            *(f'graphics/ui/{name}' for name in files.UI_IMAGES),
        ):
            file = self.core / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b'original')
        stock.build_stock_manifest(self.game, self.manifest)

    def test_check_scope(self):
        (self.game / 'unrelated').write_bytes(b'x')
        self.assertEqual(actions.run('check'), 0)
        with self.assertRaises(stock.StockError):
            actions.run('check', full=True)
        for name in (
            'starfarer.api.zip',
            'fs.common_obf.jar',
            'graphics/ui/play_button1.png',
            'graphics/fonts/victor10_0.png',
            'data/sub/1.txt',
        ):
            with self.subTest(name=name):
                file = self.core / name
                file.write_bytes(b'modified')
                with self.assertRaises(stock.StockError):
                    actions.run('check')
                file.write_bytes(b'original')
        extra = self.core / 'data/sub/2.txt'
        extra.write_bytes(b'original')
        with self.assertRaises(stock.StockError):
            actions.run('check')
        extra.unlink()
        (self.core / 'data/start.txt').unlink()
        with self.assertRaises(stock.StockError):
            actions.run('check')

    def test_snapshot_quality_is_read_only_and_independent_of_game(self):
        self.manifest.unlink()
        with patch.object(stock, 'resolve_game_root', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, '快照缺失或为空'):
                actions.run('check', snapshot=True)
            path = self.snapshot / 'data/hullmods/hull_mods.json'
            path.parent.mkdir(parents=True)
            row = dict(
                key='hull_mods.csv#test$desc',
                original='Add %s',
                translation='增加',
                context='',
                stage=0,
            )
            data = json.dumps([row]).encode('utf-8')
            path.write_bytes(data)
            with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
                self.assertEqual(actions.run('check', snapshot=True), 0)
            self.assertIn('草稿', logs.output[0])
            self.assertEqual(path.read_bytes(), data)
            path.write_text(json.dumps([dict(row, stage=5)]), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '%s'):
                actions.run('check', snapshot=True)

    def test_search_without_game_or_manifest(self):
        self.manifest.unlink()
        with self.assertRaisesRegex(ValueError, '缺少已确认'):
            actions.run('check')
        (self.snapshot / 'text.json').write_text(
            json.dumps([dict(key='entry', original='Original', translation='译文')]),
            encoding='utf-8',
        )
        with patch.object(stock, 'resolve_game_root', side_effect=AssertionError):
            self.assertEqual(actions.run('search', query='ORIGINAL'), 0)
        self.assertIn('译文', self.console.getvalue())

    def test_static_dependencies_are_scoped_to_delivery(self):
        name = 'data/campaign/procgen/name_gen_data.csv'
        with (
            patch.object(build, 'ensure_clean', return_value='abcdef123456'),
            patch.object(build, 'assemble', side_effect=self.assemble) as assemble,
            patch.object(packages, 'package'),
        ):
            for command in ('build', 'package'):
                for path in (name, *(f'graphics/ui/{n}' for n in files.UI_IMAGES)):
                    file = self.core / path
                    for modified in (b'modified', None):
                        with self.subTest(
                            command=command, path=path, modified=modified
                        ):
                            if modified is None:
                                file.unlink()
                            else:
                                file.write_bytes(modified)
                            with self.assertRaises(stock.StockError):
                                actions.run(command, font='all', format='zip')
                            file.write_bytes(b'original')
            assemble.assert_not_called()
        (self.core / name).unlink()
        actions._verify(self.repo, self.game, 'sync', False)
        actions._verify(self.repo, self.game, 'export', False)
        actions._verify(self.repo, self.game, 'check', False)

    def test_sync_never_falls_back_to_network(self):
        with patch.object(sync, 'sync') as run:
            with self.assertRaisesRegex(ValueError, '指定离线'):
                actions.run('sync', from_dir='  ')
            run.assert_not_called()
            actions.run('sync', from_dir=str(self.root))
            run.assert_called_once_with(
                self.repo, self.game, self.root, project=None, update_version=True
            )
            actions.run('sync', project=3489, update_version=False)
            run.assert_called_with(
                self.repo, self.game, None, project=3489, update_version=False
            )

    def test_no_temp_in_game(self):
        for name in ('TMPDIR', 'TEMP', 'TMP'):
            for target in (self.game, self.repo, self.game / 'missing'):
                with (
                    self.subTest(name=name, target=target),
                    patch.dict(os.environ, {name: str(target)}),
                    patch.object(tempfile, 'tempdir', None),
                    patch.object(tempfile, 'gettempdir', side_effect=AssertionError),
                    patch.object(
                        tempfile, 'TemporaryDirectory', side_effect=AssertionError
                    ),
                ):
                    with self.assertRaisesRegex(ValueError, '临时目录'):
                        actions.run('build', font='all')
                    with self.assertRaisesRegex(ValueError, '临时目录'):
                        sync.sync(self.repo, self.game, self.snapshot)
        with patch.object(tempfile, 'tempdir', str(self.game)):
            with self.assertRaisesRegex(ValueError, '临时目录'):
                actions.run('package', font='all', format='zip')
        stock.verify_game(self.game, self.manifest)

    def test_export_destination(self):
        for name in ('starfarer.api.json', 'starfarer_obf.json'):
            (self.snapshot / name).write_bytes(b'[]')

        def export(repo, game, snapshot, localization, dest, *, project):
            self.assertEqual(project, 3489)
            self.assertEqual(snapshot, self.snapshot)
            self.assertEqual(localization, self.repo / 'localization')
            dest.mkdir()
            (dest / 'text.json').write_bytes(b'[]')

        with (
            patch.object(jars, 'validate_jars'),
            patch.object(jars, 'refresh_contexts') as refresh,
            patch.object(texts, 'export_texts', export),
        ):
            target = self.root / '导出'
            actions.run('export', output=target)
            refresh.assert_called_once()
            self.assertNotEqual(refresh.call_args.args[1], self.snapshot)
            self.assertEqual(len(list(target.glob('*.json'))), 3)
            for bad in (
                target,
                self.game / 'a',
                self.snapshot / 'a',
                self.repo / '.git/a',
                self.repo / 'localization/a',
            ):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    actions.run('export', output=bad)
            self.assertFalse((self.repo / '.git').exists())
            self.assertFalse((self.repo / 'localization').exists())
            stock.verify_game(self.game, self.manifest)

    @staticmethod
    def assemble(repo, game, dest, font):
        dest.mkdir()
        (dest / 'test.txt').write_bytes(b'output')
        return {'simsong': dest}

    def test_build_and_package(self):
        with (
            patch.object(build, 'ensure_clean', return_value='abcdef123456'),
            patch.object(build, 'assemble', side_effect=self.assemble) as assemble,
            patch.object(packages, 'package') as package,
        ):
            actions.run('build', font='simsong')
            assemble.assert_called_once()
            package.assert_not_called()
            self.assertEqual(
                len(list(self.repo.glob('build/*/simsong/localization/test.txt'))), 1
            )
            assemble.reset_mock()
            actions.run('package', font='all', format='zip', full=True)
            assemble.assert_called_once()
            package.assert_called_once()
            self.assertEqual(package.call_args.kwargs, {'full': True, 'format': 'zip'})
            self.assertEqual(len(list(self.repo.glob('dist/abcdef1234-*'))), 1)

    def test_failure_or_git_drift_does_not_publish(self):
        with (
            patch.object(build, 'ensure_clean', side_effect=['aa', 'bb', 'cc']),
            patch.object(build, 'assemble', side_effect=self.assemble),
            patch.object(packages, 'package', side_effect=RuntimeError('打包失败')),
        ):
            with self.assertRaisesRegex(ValueError, '提交发生变化'):
                actions.run('build', font='all')
            with self.assertRaisesRegex(RuntimeError, '打包失败'):
                actions.run('package', font='all', format='exe')
        self.assertFalse((self.repo / 'build').exists())
        self.assertFalse((self.repo / 'dist').exists())

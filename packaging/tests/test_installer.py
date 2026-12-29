import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from ss_tool import installer


class InstallerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.work = self.root / 'work'
        self.localization = self.work / 'localization'
        settings = self.localization / 'data/config/settings.json'
        settings.parent.mkdir(parents=True)
        settings.write_text(
            '{\n"cjkMode":true,\n"showCNTranslationCredits":true,\n'
            '"designTypeColors": {\n  "预览势力": [1, 2, 3, 4],\n},\n}\n',
            encoding='utf-8',
        )
        self.output = self.root / 'result.exe'
        self.iscc = self.root / 'ISCC.exe'
        self.iscc.write_bytes(b'fake compiler')
        self.run_real = subprocess.run

    def build(self, **kwargs: Any) -> None:
        args: dict[str, Any] = {
            'version': '1.0',
            'game_version': '0.98.5a-RC10',
            'font': 'lantinghei',
            'iscc': self.iscc,
            'source': Path(__file__).resolve().parents[1],
        }
        args.update(kwargs)
        installer.build_exe(self.work, self.output, **args)

    def test_real_translation_compile_without_installing(self) -> None:
        if not os.environ.get('ISCC_PATH') and not any(
            Path(path).is_file() for path in installer.ISCC_SEARCH_PATHS
        ):
            if os.environ.get('REQUIRE_ISCC') == '1':
                self.fail('Windows 打包检查需要 Inno Setup 6')
            self.skipTest('未安装 Inno Setup 6')
        (self.localization / 'payload.txt').write_text('preview', encoding='utf-8')
        self.build(iscc=installer.find_iscc(), game_version='0.98.5a-RC10')
        with self.output.open('rb') as stream:
            self.assertEqual(stream.read(2), b'MZ')
        self.assertFalse((self.work / 'packaging').exists())

    def test_translation_uses_isolated_settings_and_original_iss(self) -> None:
        def run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
            if cmd[0] != str(self.iscc):
                return self.run_real(cmd, **kwargs)
            staging = self.work / 'packaging'
            script = Path(cmd[-1])
            self.assertEqual(script.name, 'ss_translation_pack_installer.iss')
            self.assertEqual(
                script.read_bytes(),
                (Path(__file__).resolve().parents[1] / script.name).read_bytes(),
            )
            self.assertIn('settings.json', script.read_text(encoding='utf-8'))
            fragment = (staging / 'settings_patch/designTypeColors_zh.txt').read_text(
                encoding='utf-8'
            )
            self.assertIn('预览势力', fragment)
            self.assertIn('/DTranslationPackVarient=(宋体版)', cmd)
            self.assertIn('/DOutputSuffix=', cmd)
            self.assertIn(
                '/DApiSha256='
                + installer.installer_api_hash(
                    Path(__file__).resolve().parents[1], '0.98.5a-RC10'
                ),
                cmd,
            )
            self.assertNotIn('/DOriginalGameFolder=', ' '.join(cmd))
            (staging / 'compiler-output/installer.exe').write_bytes(b'exe')
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch.object(installer.subprocess, 'run', side_effect=run):
            self.build(font='simsong')
        self.assertEqual(self.output.read_bytes(), b'exe')
        self.assertFalse((self.work / 'packaging').exists())

    def test_full_uses_game_and_does_not_generate_fragment(self) -> None:
        game = self.root / 'game'
        game.mkdir()

        def run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess:
            self.assertEqual(cmd[0], str(self.iscc))
            self.assertIn(f'/DOriginalGameFolder={game}', cmd)
            self.assertIn('/DTranslationPackVarient=(综艺体版)', cmd)
            script = Path(cmd[-1])
            self.assertEqual(script.name, 'ss_translation_pack_with_game_installer.iss')
            self.assertEqual(
                script.read_bytes(),
                (Path(__file__).resolve().parents[1] / script.name).read_bytes(),
            )
            self.assertFalse((self.work / 'packaging/settings_patch').exists())
            (self.work / 'packaging/compiler-output/installer.exe').write_bytes(b'exe')
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch.object(installer.subprocess, 'run', side_effect=run):
            self.build(game=game, font='zongyi')
        self.assertEqual(self.output.read_bytes(), b'exe')

    def test_bad_inputs_and_existing_output_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.build(font='unknown')
        with self.assertRaises(ValueError):
            self.build(iscc=self.root / 'missing.exe')
        with self.assertRaises(ValueError):
            self.build(version='bad"value')
        self.output.write_bytes(b'preserve')
        with self.assertRaises(ValueError):
            self.build()
        self.assertEqual(self.output.read_bytes(), b'preserve')

    def test_failed_or_empty_compiler_output_is_rejected_and_cleaned(self) -> None:
        game = self.root / 'game'
        game.mkdir()
        for mode in ('error', 'missing', 'empty'):
            with self.subTest(mode=mode):

                def run(
                    cmd: list[str], **kwargs: object
                ) -> subprocess.CompletedProcess:
                    if mode == 'error':
                        raise subprocess.CalledProcessError(1, cmd)
                    if mode == 'empty':
                        (self.work / 'packaging/compiler-output/installer.exe').touch()
                    return subprocess.CompletedProcess(cmd, 0)

                with mock.patch.object(installer.subprocess, 'run', side_effect=run):
                    with self.assertRaises(RuntimeError):
                        self.build(game=game)
                self.assertFalse(self.output.exists())
                self.assertFalse((self.work / 'packaging').exists())

    def test_unknown_version_does_not_compile(self) -> None:
        with self.assertRaisesRegex(RuntimeError, '未登记安装目标版本'):
            self.build(game_version='0.98.5a-RC8')
        self.assertFalse(self.output.exists())
        self.assertFalse((self.work / 'packaging').exists())

    def test_existing_staging_is_preserved(self) -> None:
        staging = self.work / 'packaging'
        staging.mkdir()
        sentinel = staging / 'sentinel'
        sentinel.touch()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertTrue(sentinel.exists())


if __name__ == '__main__':
    unittest.main()

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_inno  # noqa: E402


class PreviewInnoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.work = self.root / 'work'
        self.localization = self.work / 'localization'
        settings = self.localization / 'data/config/settings.json'
        settings.parent.mkdir(parents=True)
        settings.write_text(
            '{"designTypeColors": {\n  "预览势力": [1, 2, 3],\n}}',
            encoding='utf-8',
        )
        self.output = self.root / 'result.exe'
        self.iscc = self.root / 'ISCC.exe'
        self.iscc.write_bytes(b'fake compiler')
        self.run_real = subprocess.run

    def build(self, **kwargs: Any) -> None:
        args: dict[str, Any] = {
            'version': '1.0',
            'game_version': '0.98a-RC8',
            'font': 'lantinghei',
            'iscc': self.iscc,
            'source': Path(__file__).resolve().parents[1],
        }
        args.update(kwargs)
        preview_inno.build_exe(self.work, self.output, **args)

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
            self.assertIn('/DTranslationPackVarient=(宋体版)（预览版）', cmd)
            self.assertIn('/DOutputSuffix= [预览版]', cmd)
            self.assertNotIn('/DOriginalGameFolder=', ' '.join(cmd))
            (staging / 'compiler-output/preview.exe').write_bytes(b'exe')
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch.object(preview_inno.subprocess, 'run', side_effect=run):
            self.build(font='simsong')
        self.assertEqual(self.output.read_bytes(), b'exe')
        self.assertFalse((self.work / 'packaging').exists())

    def test_full_uses_game_and_does_not_generate_fragment(self) -> None:
        game = self.root / 'game'
        game.mkdir()

        def run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess:
            self.assertEqual(cmd[0], str(self.iscc))
            self.assertIn(f'/DOriginalGameFolder={game}', cmd)
            self.assertIn('/DTranslationPackVarient=(综艺体版)（预览版）', cmd)
            script = Path(cmd[-1])
            self.assertEqual(script.name, 'ss_translation_pack_with_game_installer.iss')
            self.assertEqual(
                script.read_bytes(),
                (Path(__file__).resolve().parents[1] / script.name).read_bytes(),
            )
            self.assertFalse((self.work / 'packaging/settings_patch').exists())
            (self.work / 'packaging/compiler-output/preview.exe').write_bytes(b'exe')
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch.object(preview_inno.subprocess, 'run', side_effect=run):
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
                        (self.work / 'packaging/compiler-output/preview.exe').touch()
                    return subprocess.CompletedProcess(cmd, 0)

                with mock.patch.object(preview_inno.subprocess, 'run', side_effect=run):
                    with self.assertRaises(RuntimeError):
                        self.build(game=game)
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

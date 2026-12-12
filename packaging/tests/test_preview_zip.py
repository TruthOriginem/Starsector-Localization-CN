import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_zip  # noqa: E402


class PreviewZipTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work = self.root / 'work'
        self.localization = self.work / 'localization'
        self.game = self.root / 'game'
        self.output = self.root / 'preview.zip'
        self.localization.mkdir(parents=True)
        self.game.mkdir()
        self.put(self.localization / 'data/text.txt', '译文')
        self.put(self.localization / 'rules分段/skip.txt', '跳过')
        self.put(self.game / 'starsector-core/data/text.txt', 'English')
        self.put(self.game / 'starsector.exe', 'game')
        (self.localization / 'empty').mkdir()
        (self.game / 'mods').mkdir()

    def put(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def test_translation_and_full_layout(self):
        preview_zip.build_zip(self.work, self.output)
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(
                archive.read('localization/data/text.txt'), '译文'.encode()
            )
            self.assertIn('localization/empty/', archive.namelist())
            self.assertFalse(any('rules分段' in name for name in archive.namelist()))
        self.output.unlink()
        preview_zip.build_zip(self.work, self.output, game=self.game)
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(
                archive.read('starsector-core/data/text.txt'), '译文'.encode()
            )
            self.assertIn('starsector-core/empty/', archive.namelist())
            self.assertIn('mods/', archive.namelist())
            self.assertIn('starsector.exe', archive.namelist())
            self.assertEqual(len(archive.namelist()), len(set(archive.namelist())))
        self.assertEqual(
            (self.game / 'starsector-core/data/text.txt').read_text(encoding='utf-8'),
            'English',
        )

    def test_case_and_directory_file_conflicts(self):
        (self.game / 'starsector-core/data').rename(self.game / 'starsector-core/DATA2')
        (self.game / 'starsector-core/DATA2').rename(self.game / 'starsector-core/DATA')
        with self.assertRaises(ValueError):
            preview_zip.build_zip(self.work, self.output, game=self.game)
        self.assertFalse(self.output.exists())
        (self.game / 'starsector-core/DATA').rename(self.game / 'starsector-core/data2')
        (self.game / 'starsector-core/data2').rename(self.game / 'starsector-core/data')
        self.put(self.game / 'starsector-core/empty', 'file')
        with self.assertRaises(ValueError):
            preview_zip.build_zip(self.work, self.output, game=self.game)
        self.assertFalse(self.output.exists())

    def test_link_rejected(self):
        try:
            (self.localization / 'link').symlink_to(self.game, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f'无法创建符号链接：{exc}')
        with self.assertRaises(ValueError):
            preview_zip.build_zip(self.work, self.output)
        self.assertFalse(self.output.exists())

    def test_reparse_point_rejected(self):
        original_lstat = Path.lstat
        target = self.localization / 'data'

        def fake_lstat(path, *args, **kwargs):
            info = original_lstat(path, *args, **kwargs)
            if path == target:
                return mock.Mock(st_mode=info.st_mode, st_file_attributes=0x400)
            return info

        with mock.patch.object(Path, 'lstat', fake_lstat):
            with self.assertRaises(ValueError):
                preview_zip.build_zip(self.work, self.output)
        self.assertFalse(self.output.exists())

    def test_existing_output_and_write_failure(self):
        self.output.write_bytes(b'old')
        with self.assertRaises(FileExistsError):
            preview_zip.build_zip(self.work, self.output)
        self.assertEqual(self.output.read_bytes(), b'old')
        self.output.unlink()
        with mock.patch.object(zipfile.ZipFile, 'write', side_effect=OSError('failed')):
            with self.assertRaises(OSError):
                preview_zip.build_zip(self.work, self.output)
        self.assertFalse(self.output.exists())

    def test_readback_rejects_missing_extra_and_changed_content(self):
        entries = preview_zip._entries(self.work, None)
        for name, data in (
            ('localization/data/text.txt', b'wrong'),
            ('unexpected', b'extra'),
        ):
            with self.subTest(name=name):
                with zipfile.ZipFile(self.output, 'w') as archive:
                    archive.writestr(name, data)
                with self.assertRaises(ValueError):
                    preview_zip._verify(self.output, entries)
        preview_zip.build_zip(self.work, self.output.with_name('valid.zip'))
        valid = self.output.with_name('valid.zip')
        self.put(self.localization / 'data/text.txt', 'changed')
        with self.assertRaises(ValueError):
            preview_zip._verify(valid, entries)

    def test_readback_failure_removes_output(self):
        with mock.patch.object(preview_zip, '_verify', side_effect=ValueError('bad')):
            with self.assertRaises(ValueError):
                preview_zip.build_zip(self.work, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()

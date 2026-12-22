import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rc9_handoff as h
from windows_preview import staging


class HandoffTest(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name).resolve()
        self.output = self.root / 'delivered'
        self.copy = self.root / '验收副本'

    def prepare(self, folder, kind):
        files = {'report.json': b'{}'}
        for name in ('lantinghei', 'simsong', 'zongyi'):
            files[name + '.zip'] = name.encode()
            if kind in ('zip-exe', 'extended-zip-exe'):
                files[name + '-preview.exe'] = b'MZ' + name.encode()
        for name, raw in files.items():
            (folder / name).write_bytes(raw)
        return {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}

    def transfer(self, kind='zip-exe'):
        with staging(self.output) as (_, ready):
            expected = self.prepare(ready, kind)
            digest = h.check_staged(ready, kind, expected)
        shutil.copytree(self.output, self.copy)
        h.verify(self.copy, h.TARGET, kind, digest)
        return digest

    def test_zip_only_requires_independent_target_kind_and_digest(self):
        digest = self.transfer('zip')
        for target, kind, supplied in (
            ('0.98a-RC8/windows/x86_64', 'zip', digest),
            (h.TARGET, 'zip-exe', digest),
            (h.TARGET, 'other', digest),
            (h.TARGET, 'zip', '0' * 64),
            (h.TARGET, 'zip', ''),
        ):
            with (
                self.subTest(target=target, kind=kind, supplied=supplied),
                self.assertRaises(ValueError),
            ):
                h.verify(self.copy, target, kind, supplied)

    def test_same_files_do_not_authorize_another_preview_kind(self):
        for kind in ('zip', 'zip-exe'):
            with tempfile.TemporaryDirectory(dir=self.root) as folder:
                directory = Path(folder)
                files = self.prepare(directory, kind)
                extended = 'extended-' + kind
                for actual, other in ((kind, extended), (extended, kind)):
                    digest = h.check_staged(directory, actual, files)
                    with (
                        self.subTest(kind=actual),
                        self.assertRaisesRegex(ValueError, '摘要不符'),
                    ):
                        h.verify(directory, h.TARGET, other, digest)

    def test_changed_report_zip_or_exe_never_repairs_the_copy(self):
        digest = self.transfer()
        for path in sorted(self.copy.iterdir()):
            original = path.read_bytes()
            changed = bytes([original[0] ^ 1]) + original[1:]
            path.write_bytes(changed)
            with (
                self.subTest(file=path.name),
                self.assertRaisesRegex(ValueError, '摘要不符'),
            ):
                h.verify(self.copy, h.TARGET, 'zip-exe', digest)
            self.assertEqual(path.read_bytes(), changed)
            path.write_bytes(original)
        h.verify(self.copy, h.TARGET, 'zip-exe', digest)

    def test_exact_names_and_regular_files_only(self):
        digest = self.transfer()
        extra = self.copy / 'extra'
        extra.mkdir()
        with self.assertRaises(ValueError):
            h.verify(self.copy, h.TARGET, 'zip-exe', digest)
        extra.rmdir()
        path = self.copy / 'zongyi-preview.exe'
        path.rename(self.copy / 'ZONGYI-preview.exe')
        with self.assertRaises(ValueError):
            h.verify(self.copy, h.TARGET, 'zip-exe', digest)
        (self.copy / 'ZONGYI-preview.exe').unlink()
        with self.assertRaises(ValueError):
            h.verify(self.copy, h.TARGET, 'zip-exe', digest)
        path.mkdir()
        with self.assertRaises(ValueError):
            h.verify(self.copy, h.TARGET, 'zip-exe', digest)

    def test_hard_link_to_unchanged_artifact_is_refused(self):
        digest = self.transfer()
        path = self.copy / 'simsong.zip'
        path.unlink()
        path.hardlink_to(self.output / path.name)
        with self.assertRaisesRegex(ValueError, '链接异常'):
            h.verify(self.copy, h.TARGET, 'zip-exe', digest)

    def test_staging_drift_is_not_sealed_or_delivered(self):
        with (
            self.assertRaisesRegex(ValueError, '摘要不符'),
            staging(self.output) as (_, ready),
        ):
            expected = self.prepare(ready, 'zip')
            (ready / 'lantinghei.zip').write_bytes(b'replaced')
            h.check_staged(ready, 'zip', expected)
        self.assertEqual(list(self.root.iterdir()), [])

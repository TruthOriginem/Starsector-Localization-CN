import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rehearsal_audit as audit
from rehearsal_transaction import ChangeSet, InjectedFailure


def digest(content):
    return hashlib.sha256(content).hexdigest()


class ChangeSetTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='transaction-test-')
        self.addCleanup(self.temp.cleanup)
        self.sandbox = Path(self.temp.name).resolve(strict=True)
        self.game = self.sandbox / 'game'
        self.core = self.game / 'starsector-core'
        self.profile_root = self.sandbox / 'profile'
        (self.core / 'data').mkdir(parents=True)
        self.profile_root.mkdir()
        (self.core / 'data/one.txt').write_bytes(b'original')
        (self.game / 'saves').mkdir()
        (self.game / 'saves/player.dat').write_bytes(b'player')
        self.content = {
            'data/one.txt': b'translated',
            'data/two.txt': b'new translation',
            'localization_version.json': b'version',
        }
        for name, value in self.content.items():
            path = self.profile_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        self.before = audit.tree(self.game)
        profile = {
            name: {'sha256': digest(value)} for name, value in self.content.items()
        }
        self.after = audit.expected_tree(self.before, profile, b'settings')

    def change(self):
        return ChangeSet(self.sandbox, self.profile_root, self.before, self.after)

    def test_apply_and_restore_exact_tree(self):
        change = self.change()
        change.apply(b'settings')
        self.assertEqual(audit.tree(self.game), self.after)
        self.assertTrue((change.backup / 'journal.json').is_file())
        self.assertEqual(
            (change.backup / 'files/data/one.txt').read_bytes(), b'original'
        )
        change.restore()
        self.assertEqual(audit.tree(self.game), self.before)

    @unittest.skipUnless(sys.platform == 'win32', '需要 Windows 文件共享语义')
    def test_windows_sharing_conflict_restores_first_replacement(self):
        import ctypes
        from ctypes import wintypes
        from unittest import mock

        second = self.core / 'data/two.txt'
        second.write_bytes(b'second original')
        before = audit.tree(self.game)
        profile = {
            name: {'sha256': digest(self.content[name])}
            for name in ('data/one.txt', 'data/two.txt')
        }
        after = audit.expected_tree(before, profile, b'settings')
        change = ChangeSet(self.sandbox, self.profile_root, before, after)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        create = kernel.CreateFileW
        create.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        create.restype = wintypes.HANDLE
        close = kernel.CloseHandle
        close.argtypes = [wintypes.HANDLE]
        close.restype = wintypes.BOOL
        # Read/write sharing permits backup reads but omits FILE_SHARE_DELETE.
        handle = create(str(second), 0x80000000, 0x3, None, 3, 0, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        replaced = []
        original_replace = Path.replace

        def record_replace(source, target):
            result = original_replace(source, target)
            replaced.append((source, target))
            return result

        try:
            with (
                mock.patch.object(Path, 'replace', record_replace),
                self.assertRaises(OSError) as error,
            ):
                change.apply(b'settings')
            self.assertIn(error.exception.winerror, (5, 32))
            self.assertIn(
                (change.backup / 'payload/data/one.txt', self.core / 'data/one.txt'),
                replaced,
            )
            self.assertIn(
                (change.backup / 'restore.tmp', self.core / 'data/one.txt'), replaced
            )
            self.assertEqual(audit.tree(self.game), before)
            self.assertEqual((self.core / 'data/one.txt').read_bytes(), b'original')
            self.assertEqual(second.read_bytes(), b'second original')
        finally:
            if not close(handle):
                raise ctypes.WinError(ctypes.get_last_error())

    def test_injected_partial_failure_restores_whole_tree(self):
        for count in (1, 2):
            with self.subTest(fail_after=count):
                change = self.change()
                with self.assertRaises(InjectedFailure):
                    change.apply(b'settings', fail_after=count)
                self.assertEqual(audit.tree(self.game), self.before)

    def test_restore_rejects_player_edits_and_recreated_added_file(self):
        for name, recreate in (('data/one.txt', False), ('data/two.txt', True)):
            with (
                self.subTest(name=name),
                tempfile.TemporaryDirectory(prefix='transaction-conflict-') as folder,
            ):
                # A separate fixture prevents one conflict from masking another.
                sandbox = Path(folder)
                core = sandbox / 'game/starsector-core'
                (core / 'data').mkdir(parents=True)
                (core / 'data/one.txt').write_bytes(b'original')
                before = audit.tree(sandbox / 'game')
                profile = {p: {'sha256': digest(v)} for p, v in self.content.items()}
                after = audit.expected_tree(before, profile, b'settings')
                change = ChangeSet(sandbox, self.profile_root, before, after)
                change.apply(b'settings')
                target = core / name
                if recreate:
                    target.unlink()
                target.write_bytes(b'player changes')
                current = audit.tree(sandbox / 'game')
                with self.assertRaises((ValueError, OSError)):
                    change.restore()
                self.assertEqual(audit.tree(sandbox / 'game'), current)

    def test_restore_rejects_corrupt_backup_or_journal_without_writes(self):
        for damaged in ('backup', 'missing_backup', 'journal'):
            with (
                self.subTest(damaged=damaged),
                tempfile.TemporaryDirectory(prefix='transaction-damage-') as folder,
            ):
                sandbox = Path(folder)
                core = sandbox / 'game/starsector-core'
                (core / 'data').mkdir(parents=True)
                (core / 'data/one.txt').write_bytes(b'original')
                before = audit.tree(sandbox / 'game')
                profile = {p: {'sha256': digest(v)} for p, v in self.content.items()}
                after = audit.expected_tree(before, profile, b'settings')
                change = ChangeSet(sandbox, self.profile_root, before, after)
                change.apply(b'settings')
                backup = change.backup / 'files/data/one.txt'
                if damaged == 'backup':
                    backup.write_bytes(b'corrupt')
                elif damaged == 'missing_backup':
                    backup.unlink()
                else:
                    (change.backup / 'journal.json').write_bytes(b'{broken')
                current = audit.tree(sandbox / 'game')
                with self.assertRaises((ValueError, OSError)):
                    change.restore()
                self.assertEqual(audit.tree(sandbox / 'game'), current)

    def test_apply_rejects_source_or_original_drift_before_writing(self):
        for drift in ('source', 'original'):
            with self.subTest(drift=drift):
                path = (
                    self.profile_root if drift == 'source' else self.core
                ) / 'data/one.txt'
                original = path.read_bytes()
                path.write_bytes(b'drift')
                current = audit.tree(self.game)
                try:
                    change = self.change()
                    with self.assertRaises((ValueError, OSError)):
                        change.apply(b'settings')
                    with self.assertRaisesRegex(ValueError, '差量已经使用'):
                        change.apply(b'settings')
                    self.assertEqual(audit.tree(self.game), current)
                finally:
                    path.write_bytes(original)

    def test_rejects_new_target_directory_without_writes(self):
        profile = {'data/new/two.txt': {'sha256': digest(b'translation')}}
        after = audit.expected_tree(self.before, profile, b'settings')
        current = audit.tree(self.game)
        with self.assertRaises((ValueError, OSError)):
            ChangeSet(self.sandbox, self.profile_root, self.before, after).apply(
                b'settings'
            )
        self.assertEqual(audit.tree(self.game), current)
        self.assertFalse((self.core / 'data/new').exists())

    def test_rejects_unsafe_or_protected_tree_changes_without_writes(self):
        for name in (
            '../outside.txt',
            'starsector-core/data/../../outside.txt',
            'starsector-core/data/../escape.txt',
            'starsector-core/data/x:stream.txt',
            'starsector-core/native/windows/evil.dll',
            'starsector-core/data/saves/player.json',
            'saves/player.dat',
            'starsector.exe',
        ):
            with self.subTest(name=name):
                after = self.before.copy()
                after[name] = digest(b'hostile')
                current = audit.tree(self.game)
                with self.assertRaises((ValueError, OSError)):
                    ChangeSet(
                        self.sandbox, self.profile_root, self.before, after
                    ).apply(b'settings')
                self.assertEqual(audit.tree(self.game), current)


if __name__ == '__main__':
    unittest.main()

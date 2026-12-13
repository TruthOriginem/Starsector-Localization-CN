import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rehearsal_audit as audit  # noqa: E402


def digest(data):
    return hashlib.sha256(data).hexdigest()


def item(data=b'translation'):
    return {'sha256': digest(data), 'owner': 'mapped_file'}


class RehearsalAuditTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'starsector-core/data/config').mkdir(parents=True)
        (self.root / 'starsector-core/data/config/settings.json').write_bytes(
            b'original'
        )
        (self.root / 'mods/player').mkdir(parents=True)
        (self.root / 'mods/player/mod.jar').write_bytes(b'player')
        (self.root / 'saves/empty').mkdir(parents=True)
        (self.root / 'starsector.exe').write_bytes(b'launcher')

    def test_tree_and_overlay_preserve_player_and_empty_directories(self):
        initial = audit.tree(self.root)
        self.assertEqual(initial['saves/empty'], 'dir')
        self.assertEqual(initial['mods/player/mod.jar'], digest(b'player'))
        profile = {
            'data/config/settings.json': item(b'manifest settings'),
            'data/new/text.csv': item(),
            'data/scripts/example.java': item(),
            'starfarer.api.jar': item(),
            'localization_license.txt': item(),
        }
        expected = audit.expected_tree(initial, profile, b'patched settings')
        self.assertEqual(
            expected['starsector-core/data/config/settings.json'],
            digest(b'patched settings'),
        )
        self.assertEqual(expected['starsector-core/data/new'], 'dir')
        self.assertEqual(
            expected['starsector-core/data/new/text.csv'], digest(b'translation')
        )
        for name in ('mods/player/mod.jar', 'saves/empty', 'starsector.exe'):
            self.assertEqual(expected[name], initial[name])
        self.assertEqual(
            initial['starsector-core/data/config/settings.json'], digest(b'original')
        )
        audit.assert_tree(expected, expected.copy())

    def test_unsafe_manifest_paths(self):
        names = [
            '../starsector.exe',
            '/data/a.txt',
            'data/../x.csv',
            'data//a.csv',
            'data\\a.csv',
            'data/a.csv:stream',
            'data/CON.txt',
            'data/a. ',
            'data/launcher.exe',
            'data/lib.dll',
            'data/x.jar',
            'data/x.png',
            'data/mods/x.json',
            'data/saves/x.json',
            'mods/x.json',
            'starsector.exe',
            'graphics/ui/other.png',
            'DATA/a.csv',
        ]
        for name in names:
            with self.subTest(name=name), self.assertRaises(ValueError):
                audit.expected_tree({}, {name: item()}, b'')

    def test_conflicts_and_bad_hash(self):
        cases = [
            (
                {'starsector-core': 'dir', 'starsector-core/Data': 'dir'},
                {'data/a.csv': item()},
            ),
            ({'starsector-core': digest(b'file')}, {'data/a.csv': item()}),
            (
                {
                    'starsector-core': 'dir',
                    'starsector-core/data': 'dir',
                    'starsector-core/data/a.csv': 'dir',
                },
                {'data/a.csv': item()},
            ),
            ({}, {'data/a.csv': item(), 'data/A.csv': item()}),
            ({}, {'data/a.csv': {'sha256': 'bad'}}),
            ({'orphan/file': digest(b'x')}, {}),
        ]
        for initial, profile in cases:
            with (
                self.subTest(initial=initial, profile=profile),
                self.assertRaises(ValueError),
            ):
                audit.expected_tree(initial, profile, b'')

    def test_tree_rejects_reparse_point_and_ancestor(self):
        original = Path.lstat
        for target in (self.root, self.root / 'mods'):

            def fake_lstat(path, *args, **kwargs):
                info = original(path, *args, **kwargs)
                if path == target:
                    return mock.Mock(st_mode=info.st_mode, st_file_attributes=0x400)
                return info

            with (
                self.subTest(target=target),
                mock.patch.object(Path, 'lstat', fake_lstat),
            ):
                with self.assertRaises(ValueError):
                    audit.tree(self.root)

    def test_tree_rejects_case_collisions(self):
        with mock.patch.object(audit, '_check_path', wraps=audit._check_path):
            with self.assertRaises(ValueError):
                audit._index({'mods': 'dir', 'Mods': 'dir'})

    def test_assert_tree_checks_case_type_and_limits_report(self):
        with self.assertRaises(AssertionError) as error:
            audit.assert_tree(
                {'empty': 'dir', **{f'f{i}': digest(b'x') for i in range(20)}},
                {'EMPTY': 'dir'},
            )
        self.assertIn('共 22 项', str(error.exception))
        self.assertNotIn('f19:', str(error.exception))
        with self.assertRaises(AssertionError):
            audit.assert_tree({'x': 'dir'}, {'x': digest(b'')})


if __name__ == '__main__':
    unittest.main()

import json
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rc8_archives  # noqa: E402


class CompareJarTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.reference = Path(self.temp.name) / 'reference.jar'
        self.rebuilt = Path(self.temp.name) / 'rebuilt.jar'

    def write_jar(self, path, entries, compression=zipfile.ZIP_STORED, comment=b''):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(path, 'w', compression=compression) as archive:
                archive.comment = comment
                for name, content in entries:
                    archive.writestr(name, content)

    def test_identical_and_metadata_compression_order_changes(self):
        entries = [('dir/', b''), ('dir/a', b'a' * 200), ('b', b'b' * 200)]
        self.write_jar(self.reference, entries)
        self.rebuilt.write_bytes(self.reference.read_bytes())
        result = rc8_archives.compare_jar(self.reference, self.rebuilt)
        self.assertEqual(
            result,
            {
                'entries': 3,
                'byte_identical': True,
                'compression_changes': 0,
                'order_changed': False,
            },
        )
        json.dumps(result)

        self.write_jar(self.rebuilt, entries, comment=b'metadata')
        result = rc8_archives.compare_jar(self.reference, self.rebuilt)
        self.assertFalse(result['byte_identical'])
        self.assertEqual(result['compression_changes'], 0)
        self.assertFalse(result['order_changed'])

        self.write_jar(self.rebuilt, list(reversed(entries)), zipfile.ZIP_DEFLATED)
        result = rc8_archives.compare_jar(self.reference, self.rebuilt)
        self.assertEqual(result['entries'], 3)
        self.assertEqual(result['compression_changes'], 3)
        self.assertTrue(result['order_changed'])
        self.assertFalse(result['byte_identical'])

    def test_rejects_missing_added_and_different_content_including_directories(self):
        self.write_jar(self.reference, [('dir/', b''), ('file', b'old')])
        for entries, message in (
            ([('file', b'old')], 'dir/'),
            ([('dir/', b''), ('file', b'old'), ('new', b'')], 'new'),
            ([('dir/', b''), ('file', b'new')], 'file'),
            ([('dir/', b'content'), ('file', b'old')], 'dir/'),
        ):
            with self.subTest(entries=entries):
                self.write_jar(self.rebuilt, entries)
                with self.assertRaisesRegex(ValueError, message):
                    rc8_archives.compare_jar(self.reference, self.rebuilt)

    def test_rejects_empty_duplicate_and_invalid_archives_on_either_side(self):
        valid = [('file', b'contents')]
        for bad_entries in ([], [('file', b'one'), ('file', b'two')], None):
            for bad, good in (
                (self.reference, self.rebuilt),
                (self.rebuilt, self.reference),
            ):
                with self.subTest(bad_entries=bad_entries, bad=bad):
                    self.write_jar(good, valid)
                    if bad_entries is None:
                        bad.write_bytes(b'not a zip')
                    else:
                        self.write_jar(bad, bad_entries)
                    with self.assertRaisesRegex(ValueError, bad.name):
                        rc8_archives.compare_jar(self.reference, self.rebuilt)

    def test_rejects_corrupt_member_on_either_side(self):
        for bad in (self.reference, self.rebuilt):
            with self.subTest(bad=bad):
                self.write_jar(self.reference, [('file', b'contents')])
                self.rebuilt.write_bytes(self.reference.read_bytes())
                data = bad.read_bytes().replace(b'contents', b'corrupt!')
                bad.write_bytes(data)
                with self.assertRaisesRegex(ValueError, 'file'):
                    rc8_archives.compare_jar(self.reference, self.rebuilt)


if __name__ == '__main__':
    unittest.main()

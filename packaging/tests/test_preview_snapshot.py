import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_snapshot as preview


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work = self.root / 'source'
        self.scratch = self.root / 'scratch'
        self.scratch.mkdir()
        for name in ('original', 'localization', 'para_tranz/output'):
            (self.work / name).mkdir(parents=True)
        self.row = {
            'key': 'a',
            'original': 'old',
            'translation': '译',
            'stage': 3,
            'context': '上下文',
        }
        self.path = self.work / 'para_tranz/output/a.json'
        self.write(self.path, [self.row])

    @staticmethod
    def write(path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')

    def test_roundtrip_reports_all_differences_without_mutating_source(self):
        before = self.path.read_bytes()

        def export(copy, scratch):
            output = copy / 'para_tranz/output'
            self.write(
                output / 'a.json',
                [
                    dict(
                        self.row,
                        original='new',
                        translation='改',
                        stage=1,
                        context='changed',
                    ),
                    dict(self.row, key='b'),
                ],
            )
            self.write(output / 'new.json', [self.row])

        with patch.object(preview, '_export', side_effect=export):
            report = preview.verify_snapshot(self.work, self.scratch)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(
            (report['ok'], report['snapshot_files'], report['snapshot_entries']),
            (False, 1, 1),
        )
        self.assertEqual(
            [x['kind'] for x in report['differences']],
            ['changed_entry', 'unexpected_entry', 'unexpected_file'],
        )
        self.assertEqual(
            set(report['differences'][0]['fields']),
            {'original', 'translation', 'stage', 'context'},
        )
        self.assertEqual(report['untouched_files'], [])

    def test_untouched_files_are_reported_without_mutating_originals(self):
        reports = self.path.parent / 'data/campaign/reports.json'
        self.write(reports, [self.row])
        original_bytes = {path: path.read_bytes() for path in (self.path, reports)}

        def export(copy, scratch):
            output = copy / 'para_tranz/output'
            for name in ('a.json', 'data/campaign/reports.json'):
                content = (output / name).read_bytes()
                self.assertTrue(content.endswith(preview.SENTINEL))
                self.assertEqual(json.loads(content), [self.row])
            self.write(output / 'a.json', [self.row])

        with patch.object(preview, '_export', side_effect=export):
            report = preview.verify_snapshot(self.work, self.scratch)
        self.assertTrue(report['ok'])
        self.assertEqual(report['untouched_files'], ['data/campaign/reports.json'])
        self.assertEqual(
            {path: path.read_bytes() for path in original_bytes}, original_bytes
        )

    def test_removed_entries_and_files(self):
        self.write(self.path, [self.row, dict(self.row, key='gone')])
        self.write(self.path.parent / 'removed.json', [self.row])

        def export(copy, scratch):
            output = copy / 'para_tranz/output'
            self.write(output / 'a.json', [self.row])
            (output / 'removed.json').unlink()

        with patch.object(preview, '_export', side_effect=export):
            report = preview.verify_snapshot(self.work, self.scratch)
        self.assertEqual(
            [x['kind'] for x in report['differences']],
            ['missing_entry', 'missing_file'],
        )
        self.assertEqual(report['untouched_files'], [])

    def test_real_subprocess_success_and_export_failure(self):
        script = self.work / 'para_tranz/para_tranz_script.py'
        script.write_text(
            'import pathlib, sys\n'
            "assert sys.argv[1:] == ['1']\n"
            "p = pathlib.Path(__file__).parent / 'logs/para_tranz_script.log'\n"
            'p.parent.mkdir(exist_ok=True)\n'
            "p.write_text('ParaTranz 词条导出完成', encoding='utf-8')\n",
            encoding='utf-8',
        )
        result = preview.verify_snapshot(self.work, self.scratch)
        self.assertTrue(result['ok'])
        self.assertFalse((self.work / 'para_tranz/logs').exists())
        other = self.root / 'other'
        other.mkdir()
        script.write_text("raise RuntimeError('failed')\n", encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'Offline export failed'):
            preview.verify_snapshot(self.work, other)

    def test_invalid_and_duplicate_entries_fail(self):
        for rows in (
            [self.row, self.row],
            [dict(self.row, stage=True)],
            [{'key': 'a'}],
        ):
            with self.subTest(rows=rows):
                self.write(self.path, rows)
                with self.assertRaises(ValueError):
                    preview.verify_snapshot(self.work, self.scratch)
        self.assertFalse(any(self.scratch.iterdir()))

    def test_rejects_nonempty_and_overlapping_scratch(self):
        (self.scratch / 'occupied').touch()
        with self.assertRaises(ValueError):
            preview.verify_snapshot(self.work, self.scratch)
        inside = self.work / 'empty'
        inside.mkdir()
        with self.assertRaises(ValueError):
            preview.verify_snapshot(self.work, inside)


if __name__ == '__main__':
    unittest.main()

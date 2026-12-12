import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rc8_baseline as baseline  # noqa: E402


class ReportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.out = self.work / 'audit.json'
        self.report: dict = {
            'inputs': {'unmapped_snapshots': ['reports.json']},
            'clean_warnings': ['missing'],
            'incremental_warnings': [],
            'clean_import': {
                'counts': {'different': 1},
                'files': {'a': {'source': 'mapped_file', 'comparison': 'different'}},
            },
            'incremental_import': {
                'counts': {'line_endings': 1},
                'files': {'a': {'source': 'mapped_file', 'comparison': 'line_endings'}},
            },
        }

    def test_new_report_preserves_cold_findings_and_never_overwrites(self):
        with patch.object(baseline, 'replay', return_value=self.report) as replay:
            report = baseline.write_report({}, self.out)
            with self.assertRaises(ValueError):
                baseline.write_report({}, self.out)
            self.assertEqual(replay.call_count, 1)
        self.assertEqual(json.loads(self.out.read_text(encoding='utf-8')), report)
        self.assertEqual(
            report['review_required'],
            [
                'clean_data_differences',
                'unmapped_snapshots',
                'clean_warnings',
            ],
        )
        self.assertEqual(list(self.work.iterdir()), [self.out])

    def test_rejects_unexpected_template_or_static_changes_and_cleans_up(self):
        for mode, source in (
            ('clean_import', 'static'),
            ('incremental_import', 'mapped_file'),
        ):
            with (
                self.subTest(mode=mode),
                patch.object(baseline, 'replay', return_value=self.report),
            ):
                row = self.report[mode]['files']['a']
                with (
                    patch.dict(row, source=source, comparison='different'),
                    self.assertRaisesRegex(ValueError, 'drift'),
                ):
                    baseline.write_report({}, self.out)
                self.assertEqual(list(self.work.iterdir()), [])

    def test_rejects_repository_alias_before_creating_a_workspace(self):
        # Exercise distinct spellings even on volumes without Windows 8.3 names.
        child = self.work / 'child'
        child.mkdir()
        with (
            patch.object(baseline, 'ROOT', child / '..'),
            patch.object(
                baseline, 'replay', side_effect=AssertionError('unsafe replay')
            ),
            self.assertRaisesRegex(ValueError, 'outside the repository'),
        ):
            baseline.write_report({}, child / 'audit.json')
        self.assertEqual(list(child.iterdir()), [])

    def test_refuses_destinations_outside_temp_or_in_repo_before_replay(self):
        with patch.object(baseline, 'replay') as replay:
            with (
                patch.object(baseline, 'ROOT', self.work),
                self.assertRaises(ValueError),
            ):
                baseline.write_report({}, self.out)
            with (
                patch.object(
                    tempfile, 'gettempdir', return_value=str(self.work / 'tmp')
                ),
                self.assertRaises(ValueError),
            ):
                baseline.write_report({}, self.out)
            replay.assert_not_called()

    def test_import_requires_fresh_complete_run_and_preserves_warnings(self):
        log = self.work / 'para_tranz/logs/para_tranz_script.log'
        log.parent.mkdir(parents=True)
        ok = (
            'jar 重建导入完成：更新 1 个，内容未变化 1 个，'
            '缺少词条文件跳过 0 个\nParaTranz 词条导入到译文数据完成\n'
        )
        log.write_text(ok, encoding='utf-8')
        with patch.object(baseline, 'run'), self.assertRaises(FileNotFoundError):
            baseline.import_local(self.work, {})
        for text in (
            ok.replace('跳过 0', '跳过 1'),
            ok.replace('更新 1', '更新 0'),
            ok + '[ERROR] bad',
            ok + '未更新词条',
        ):
            with (
                patch.object(
                    baseline,
                    'run',
                    side_effect=lambda *_: log.write_text(text, encoding='utf-8'),
                ),
                self.assertRaises(ValueError),
            ):
                baseline.import_local(self.work, {})
        with patch.object(
            baseline,
            'run',
            side_effect=lambda *_: log.write_text(
                ok + '[WARNING] test', encoding='utf-8'
            ),
        ):
            self.assertEqual(baseline.import_local(self.work, {}), ['[WARNING] test'])

    def test_original_is_a_selected_subset_with_one_known_config_edit(self):
        game, original = self.work / 'game', self.work / 'original'
        for root in (game, original):
            (root / 'data/config').mkdir(parents=True)
            palette = b''.join(f'\t\t"{i}":[0,0,0,0],\n'.encode() for i in range(24))
            data = b'"designTypeColors":{\n' + palette
            if root == original:
                data += b'\n\n' + palette
            (root / 'data/config/settings.json').write_bytes(data + b'\t},')
            for name in baseline.JARS:
                (root / name).touch()
        (game / 'data/extra').touch()
        self.assertEqual(
            baseline.input_manifest(game, original)['unselected_data'], ['data/extra']
        )
        settings = original / 'data/config/settings.json'
        settings.write_bytes(settings.read_bytes().replace(b'[0,', b'[9,', 1))
        with self.assertRaisesRegex(ValueError, 'designTypeColors'):
            baseline.input_manifest(game, original)
        (original / 'data/new').touch()
        with self.assertRaisesRegex(ValueError, 'Original-only'):
            baseline.input_manifest(game, original)
        (game / 'other.jar').touch()
        with self.assertRaisesRegex(ValueError, 'Jar inventory'):
            baseline.input_manifest(game, original)

import io
import json
import shutil
import sys
import tempfile
import types
import unittest
import warnings
import zipfile
from collections.abc import Sequence
from datetime import date
from email.message import Message
from pathlib import Path
from typing import Any
from unittest import mock
from urllib.error import HTTPError

from para_tranz.utils import paratranz_api
from ss_tool import migration as ss_migration
from ss_tool import sync as ss_sync
from tests.fixtures import copy_exclusions


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=4), encoding='utf-8')


def _read_tree(root: Path) -> dict[str, bytes]:
    if not root.exists():
        return {}
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob('*'))
        if p.is_file()
    }


def _make_zip_bytes(entries: Sequence[tuple[str, bytes, int | None]]) -> bytes:
    buf = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for name, data, mode in entries:
                info = zipfile.ZipInfo(name)
                if mode is not None:
                    info.external_attr = (mode & 0xFFFF) << 16
                zf.writestr(info, data)
    return buf.getvalue()


class SyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix='ss-sync-test-')
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.repo = self.root / 'repo'
        self.game = self.root / 'game'
        self.source = self.root / 'source'
        self.game.mkdir()
        (self.game / 'starsector-core').mkdir()

        self.base_jar_rows = [
            {
                'key': 'starfarer.api.jar#000001',
                'original': 'Hello %s',
                'translation': '旧译 %s',
                'stage': 1,
                'context': '参考游戏版本：0.98.5a-RC10\n词条格式：v3',
            },
            {
                'key': 'starfarer.api.jar#000002',
                'original': 'Hidden item',
                'translation': '',
                'stage': -1,
                'context': '参考游戏版本：0.98.5a-RC10\n词条格式：v3',
            },
        ]
        self.base_csv_rows = [
            {
                'key': 'abilities.csv#burn$name',
                'original': 'Emergency Burn',
                'translation': '紧急加速',
                'stage': 5,
                'context': (
                    '版本：0.98-RC8 词条格式：v2\n文件：abilities.csv\n行：00004'
                ),
            },
            {
                'key': 'abilities.csv#burn$desc',
                'original': 'Boost burn level.',
                'translation': '旧草稿译文',
                'stage': 0,
                'context': (
                    '版本：0.98-RC8 词条格式：v2\n文件：abilities.csv\n行：00004'
                ),
            },
        ]

        _write_json(
            self.repo / 'para_tranz' / 'output' / 'starfarer.api.json',
            self.base_jar_rows,
        )
        _write_json(
            self.repo
            / 'para_tranz'
            / 'output'
            / 'data'
            / 'campaign'
            / 'abilities.json',
            self.base_csv_rows,
        )
        _write_json(self.repo / 'para_tranz' / 'para_tranz_map.json', {'keep': True})
        self.exclusions = copy_exclusions(self.repo)

        (self.repo / 'localization' / 'graphics' / 'ui').mkdir(parents=True)
        (self.repo / 'localization' / 'graphics' / 'ui' / 'keep.png').write_bytes(
            b'PNG'
        )
        self.version_path = self.repo / 'localization' / 'localization_version.json'
        self.metadata = {
            'name': '远行星号中文汉化包',
            'author': '远星汉化组',
            'version': '2026.12.31',
            'branch': 'master',
            'language': 'zh-Hans',
            'game_version': ss_sync.GAME_VERSION,
            'version_file_url': (
                'https://raw.githubusercontent.com/TruthOriginem/'
                'Starsector-Localization-CN/master/localization/localization_version.json'
            ),
            'release_url': 'https://www.fossic.org/',
        }
        _write_json(self.version_path, self.metadata)
        self.today = self.enterContext(mock.patch.object(ss_sync, 'date')).today
        self.today.return_value = date(2027, 1, 2)
        (self.repo / 'localization' / 'data' / 'campaign').mkdir(parents=True)
        (self.repo / 'localization' / 'data' / 'campaign' / 'abilities.csv').write_text(
            'old csv', encoding='utf-8'
        )

    def _install_fake_workers(
        self,
        *,
        validate_jars: Any = None,
        render_texts: Any = None,
    ) -> list[tuple[Any, ...]]:
        calls: list[tuple[Any, ...]] = []
        jars_mod: Any = types.ModuleType('ss_tool.jars')
        texts_mod: Any = types.ModuleType('ss_tool.texts')

        def _default_validate(repo: Path, snapshot: Path, work: Path) -> None:
            calls.append(('validate_jars', repo, snapshot, work, list(work.iterdir())))

        def _default_render(repo: Path, game: Path, snapshot: Path, dest: Path) -> None:
            calls.append(
                ('render_texts', repo, game, snapshot, dest, list(dest.iterdir()))
            )
            out = dest / 'data' / 'campaign' / 'abilities.csv'
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text('new csv rendered', encoding='utf-8')

        jars_mod.validate_jars = validate_jars or _default_validate
        jars_mod.refresh_contexts = mock.Mock()
        texts_mod.render_texts = render_texts or _default_render

        patcher = mock.patch.dict(
            sys.modules,
            {'ss_tool.jars': jars_mod, 'ss_tool.texts': texts_mod},
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def _write_valid_source(self, target: Path | None = None) -> Path:
        src = target or self.source
        jar_rows = [
            {
                'key': 'starfarer.api.jar#000002',
                'original': 'Hidden item',
                'translation': '隐藏但有译文',
                'stage': -1,
                'context': '参考游戏版本：0.98.5a-RC10\n词条格式：v3',
                'extra_meta': {'id': 202},
            },
            {
                'key': 'starfarer.api.jar#000001',
                'original': 'Hello %s',
                'translation': '你好 %s',
                'stage': 2,
                'context': (
                    '参考游戏版本：0.98.5a-RC10\n词条格式：v3\n'
                    '疑问说明：请核对是否与最后适用版本：0.98a-RC8 无关'
                ),
            },
            {
                'key': 'starfarer.api.jar#000999',
                'original': 'Retired old text',
                'translation': '旧版退役译文',
                'stage': 1,
                'context': '参考游戏版本：0.98a-RC8\n最后适用版本：0.98a-RC8',
            },
        ]
        csv_rows = [
            {
                'key': 'abilities.csv#burn$desc',
                'original': 'Boost burn level.',
                'translation': '保留的 stage 0 译文',
                'stage': 0,
                'context': (
                    '版本：0.98-RC8 词条格式：v2\n文件：abilities.csv\n行：00004'
                ),
            },
            {
                'key': 'abilities.csv#burn$name',
                'original': 'Emergency Burn',
                'translation': '紧急推进',
                'stage': 5,
                'context': (
                    '版本：0.98-RC8 词条格式：v2\n文件：abilities.csv\n行：00004'
                ),
            },
            {
                'key': 'abilities.csv#retired$name',
                'original': 'Old Ability',
                'translation': '旧技能',
                'stage': 5,
                'context': '版本：0.97\n最后适用版本：0.97a',
            },
        ]
        _write_json(src / 'starfarer.api.json', jar_rows)
        _write_json(src / 'data' / 'campaign' / 'abilities.json', csv_rows)
        return src

    def test_sync_checks_jar_format_characters_before_publishing(self):
        src = self._write_valid_source()
        path = src / 'starfarer.api.json'
        rows = json.loads(path.read_text(encoding='utf-8'))
        rows[1]['translation'] = '你\u200b好 %s'
        _write_json(path, rows)
        before = _read_tree(self.repo)
        calls = self._install_fake_workers()
        with self.assertRaisesRegex(ValueError, r'jar#000001.*U\+200B'):
            ss_sync.sync(self.repo, self.game, src)
        self.assertEqual(calls, [])
        self.assertEqual(before, _read_tree(self.repo))
        rows[1]['stage'] = 0
        _write_json(path, rows)
        with self.assertLogs('ss_tool.quality', level='WARNING') as logs:
            ss_sync.sync(self.repo, self.game, src)
        self.assertIn('草稿', logs.output[0])

    def test_offline_sync_filters_retired_preserves_stages_and_workspace_files(
        self,
    ) -> None:
        src = self._write_valid_source()
        calls = self._install_fake_workers()

        with mock.patch.dict(sys.modules):
            sys.modules.pop('para_tranz.utils.paratranz_api', None)
            with mock.patch(
                'ss_tool.download_credentials.load_download_credentials',
                side_effect=AssertionError('不应读取 .env'),
            ):
                ss_sync.sync(self.repo, self.game, src)
                self.assertNotIn('para_tranz.utils.paratranz_api', sys.modules)

        self.assertEqual([c[0] for c in calls], ['validate_jars', 'render_texts'])
        self.assertEqual(calls[0][4], [])
        self.assertEqual(calls[1][5], [])
        self.assertEqual(calls[1][2], self.game.resolve())

        out_jar = json.loads(
            (self.repo / 'para_tranz' / 'output' / 'starfarer.api.json').read_text(
                encoding='utf-8'
            )
        )
        self.assertEqual(
            [r['key'] for r in out_jar],
            ['starfarer.api.jar#000001', 'starfarer.api.jar#000002'],
        )
        self.assertEqual(out_jar[0]['stage'], 2)
        self.assertEqual(out_jar[0]['translation'], '你好 %s')
        self.assertEqual(out_jar[1]['stage'], -1)
        self.assertEqual(out_jar[1]['translation'], '隐藏但有译文')
        self.assertEqual(out_jar[1]['extra_meta'], {'id': 202})

        out_csv = json.loads(
            (
                self.repo
                / 'para_tranz'
                / 'output'
                / 'data'
                / 'campaign'
                / 'abilities.json'
            ).read_text(encoding='utf-8')
        )
        self.assertEqual(
            [r['key'] for r in out_csv],
            ['abilities.csv#burn$desc', 'abilities.csv#burn$name'],
        )
        self.assertEqual(out_csv[0]['stage'], 0)
        self.assertEqual(out_csv[0]['translation'], '保留的 stage 0 译文')

        self.assertEqual(
            (
                self.repo / 'localization' / 'data' / 'campaign' / 'abilities.csv'
            ).read_text(encoding='utf-8'),
            'new csv rendered',
        )
        self.assertEqual(
            (self.repo / 'localization' / 'graphics' / 'ui' / 'keep.png').read_bytes(),
            b'PNG',
        )
        expected = json.dumps(
            self.metadata | {'version': '2027.01.02'}, ensure_ascii=False, indent=2
        )
        self.assertEqual(
            self.version_path.read_bytes(), (expected + '\n').encode('utf-8')
        )
        self.assertTrue((self.repo / 'para_tranz' / 'para_tranz_map.json').is_file())

    def test_repeat_sync_updates_only_on_a_new_day_even_with_identical_text(
        self,
    ) -> None:
        src = self._write_valid_source()
        self._install_fake_workers()
        ss_sync.sync(self.repo, self.game, src)
        # 用不同的排版确认同日同步不会重新序列化版本文件。
        _write_json(self.version_path, self.metadata | {'version': '2027.01.02'})
        before = _read_tree(self.repo)
        ss_sync.sync(self.repo, self.game, src)
        self.assertEqual(_read_tree(self.repo), before)

        self.today.return_value = date(2027, 1, 3)
        ss_sync.sync(self.repo, self.game, src)
        after = _read_tree(self.repo)
        key = self.version_path.relative_to(self.repo).as_posix()
        self.assertEqual(json.loads(after.pop(key))['version'], '2027.01.03')
        before.pop(key)
        self.assertEqual(after, before)

    def test_keep_version_still_syncs_snapshot_and_text(self) -> None:
        src = self._write_valid_source()
        self._install_fake_workers()
        before = self.version_path.read_bytes()
        ss_sync.sync(self.repo, self.game, src, update_version=False)
        self.assertEqual(self.version_path.read_bytes(), before)
        snapshot = self.repo / 'para_tranz/output/starfarer.api.json'
        self.assertIn('你好 %s', snapshot.read_text(encoding='utf-8'))
        csv = self.repo / 'localization/data/campaign/abilities.csv'
        self.assertEqual(csv.read_text(encoding='utf-8'), 'new csv rendered')

    def test_invalid_version_stops_before_replacing_either_directory(self) -> None:
        src = self._write_valid_source()
        self._install_fake_workers()
        valid = json.dumps(self.metadata)
        for label, content in (
            ('缺失', None),
            ('损坏', '{'),
            ('重复字段', '{"version":"2026.12.30",' + valid[1:]),
            ('日期无效', json.dumps(self.metadata | {'version': '2026.02.29'})),
            ('字体标识不符', json.dumps(self.metadata | {'branch': 'font-simsong'})),
        ):
            with self.subTest(label=label):
                if content is None:
                    self.version_path.unlink()
                else:
                    self.version_path.write_text(content, encoding='utf-8')
                before = _read_tree(self.repo)
                for update in (True, False):
                    with self.assertRaisesRegex(
                        ValueError, r'localization_version\.json'
                    ):
                        ss_sync.sync(self.repo, self.game, src, update_version=update)
                    self.assertEqual(_read_tree(self.repo), before)

    def test_sync_rejects_missing_duplicate_unexpected_and_bad_retired_context(
        self,
    ) -> None:
        self._install_fake_workers()
        before_out = _read_tree(self.repo / 'para_tranz' / 'output')
        before_loc = _read_tree(self.repo / 'localization')

        cases: list[tuple[str, Path]] = []

        # 1. 缺少文件
        d1 = self.root / 'bad_missing_file'
        _write_json(d1 / 'starfarer.api.json', self.base_jar_rows)
        cases.append(('missing_file', d1))

        # 2. 意外空文件 / 非 JSON 文件 / 非退役额外文件
        d2 = self._write_valid_source(self.root / 'bad_extra_empty_file')
        _write_json(d2 / 'extra.json', [])
        cases.append(('extra_empty_json', d2))

        d2_non_json = self._write_valid_source(self.root / 'bad_extra_non_json')
        (d2_non_json / 'extra.txt').write_text('unexpected', encoding='utf-8')
        cases.append(('extra_non_json', d2_non_json))

        d2_unretired = self._write_valid_source(self.root / 'bad_extra_unretired')
        _write_json(
            d2_unretired / 'data' / 'campaign' / 'reports.json',
            [
                {
                    'key': 'reports.csv#food$subject',
                    'original': 'Possible food shortage',
                    'translation': '食品短缺',
                    'stage': 1,
                    'context': 'reports.csv第0001行',
                }
            ],
        )
        cases.append(('extra_unretired_file', d2_unretired))

        d2_mixed = self._write_valid_source(self.root / 'bad_extra_mixed_unknown')
        _write_json(
            d2_mixed / 'data' / 'campaign' / 'reports.json',
            [
                {
                    'key': 'reports.csv#food$subject',
                    'original': 'Possible food shortage',
                    'translation': '食品短缺',
                    'stage': 1,
                    'context': 'reports.csv第0001行\n最后适用版本：0.98a-RC8',
                },
                {
                    'key': 'reports.csv#food$summary',
                    'original': 'Summary',
                    'translation': '摘要',
                    'stage': 1,
                    'context': 'reports.csv第0001行',
                },
            ],
        )
        cases.append(('extra_file_mixed_unretired', d2_mixed))

        d2_mixed_cur = self._write_valid_source(self.root / 'bad_extra_mixed_cur')
        _write_json(
            d2_mixed_cur / 'data' / 'campaign' / 'reports.json',
            [
                {
                    'key': 'reports.csv#food$subject',
                    'original': 'Possible food shortage',
                    'translation': '食品短缺',
                    'stage': 1,
                    'context': '最后适用版本：0.98a-RC8',
                },
                {
                    'key': 'reports.csv#food$summary',
                    'original': 'Summary',
                    'translation': '摘要',
                    'stage': 1,
                    'context': '最后适用版本：0.98.5a-RC10',
                },
            ],
        )
        cases.append(('extra_file_mixed_current_ver', d2_mixed_cur))

        d2_dup_key = self._write_valid_source(self.root / 'bad_extra_dup_key')
        retired_report = {
            'key': 'reports.csv#food$subject',
            'original': 'Possible food shortage',
            'translation': '食品短缺',
            'stage': 1,
            'context': '最后适用版本：0.98a-RC8',
        }
        _write_json(
            d2_dup_key / 'data' / 'campaign' / 'reports.json',
            [retired_report, retired_report],
        )
        cases.append(('extra_file_dup_key', d2_dup_key))

        d2_dup_id = self._write_valid_source(self.root / 'bad_extra_dup_id')
        _write_json(
            d2_dup_id / 'data' / 'campaign' / 'reports.json',
            [
                dict(retired_report, id=888, key='reports.csv#food$subject'),
                dict(retired_report, id=888, key='reports.csv#food$summary'),
            ],
        )
        cases.append(('extra_file_dup_id', d2_dup_id))

        d2_dup_json = self._write_valid_source(self.root / 'bad_extra_dup_json')
        (d2_dup_json / 'data' / 'campaign' / 'reports.json').write_text(
            '[{"key": "a", "key": "b", "original": "x", '
            '"translation": "", "stage": 0, "context": "最后适用版本：0.98a-RC8"}]',
            encoding='utf-8',
        )
        cases.append(('extra_file_dup_json_member', d2_dup_json))

        # 3. 缺失 key
        d3 = self._write_valid_source(self.root / 'bad_missing_key')
        _write_json(d3 / 'starfarer.api.json', [self.base_jar_rows[0]])
        cases.append(('missing_key', d3))

        # 4. 重复 key / 重复 id
        d4 = self._write_valid_source(self.root / 'bad_dup_key')
        _write_json(
            d4 / 'starfarer.api.json',
            [self.base_jar_rows[0], self.base_jar_rows[0], self.base_jar_rows[1]],
        )
        cases.append(('dup_key', d4))

        d4_id = self._write_valid_source(self.root / 'bad_dup_id')
        _write_json(
            d4_id / 'starfarer.api.json',
            [
                dict(self.base_jar_rows[0], id=10),
                dict(self.base_jar_rows[1], id=10),
            ],
        )
        cases.append(('dup_id', d4_id))

        # 5. 原文不匹配
        d5 = self._write_valid_source(self.root / 'bad_original')
        bad_row = dict(self.base_jar_rows[0], original='Changed %s')
        _write_json(d5 / 'starfarer.api.json', [bad_row, self.base_jar_rows[1]])
        cases.append(('original_mismatch', d5))

        # 6. 意外项但仅有普通旧版 context（未标注退役）
        d6 = self._write_valid_source(self.root / 'bad_unretired_old')
        _write_json(
            d6 / 'starfarer.api.json',
            [
                *self.base_jar_rows,
                {
                    'key': 'starfarer.api.jar#000777',
                    'original': 'Unexpected',
                    'translation': '',
                    'stage': 0,
                    'context': '版本：0.98-RC8 词条格式：v2\n文件：starfarer.api.jar',
                },
            ],
        )
        cases.append(('old_without_retired', d6))

        # 7. 标注退役但写的是当前版本或未来版本（非旧版）
        d7 = self._write_valid_source(self.root / 'bad_retired_current_ver')
        _write_json(
            d7 / 'starfarer.api.json',
            [
                *self.base_jar_rows,
                {
                    'key': 'starfarer.api.jar#000778',
                    'original': 'Unexpected',
                    'translation': '',
                    'stage': 0,
                    'context': '最后适用版本：0.98.5a-RC10',
                },
            ],
        )
        cases.append(('retired_current_version', d7))

        d7_future = self._write_valid_source(self.root / 'bad_retired_future_ver')
        _write_json(
            d7_future / 'starfarer.api.json',
            [
                *self.base_jar_rows,
                {
                    'key': 'starfarer.api.jar#000780',
                    'original': 'Unexpected',
                    'translation': '',
                    'stage': 0,
                    'context': '最后适用版本：0.99a',
                },
            ],
        )
        cases.append(('retired_future_version', d7_future))

        d7_mixed = self._write_valid_source(self.root / 'bad_retired_mixed_ver')
        _write_json(
            d7_mixed / 'starfarer.api.json',
            [
                *self.base_jar_rows,
                {
                    'key': 'starfarer.api.jar#000781',
                    'original': 'Unexpected',
                    'translation': '',
                    'stage': 0,
                    'context': '最后适用版本：0.98a-RC8\n最后适用版本：0.98.5a-RC10',
                },
            ],
        )
        cases.append(('retired_mixed_versions', d7_mixed))

        # 8. 标注退役但没有旧版本号、非 migration 规范格式或只在译文引用中出现
        bad_contexts = (
            ('retired_without_version', '已退役\n译文数据："最后适用版本：0.98a-RC8"'),
            ('retired_nonstandard_paren', '已退役（最后适用游戏版本：0.98a-RC8）'),
            ('retired_nonstandard_bracket', '[已退役] 最后适用：0.97a'),
            ('retired_invalid_version', '最后适用版本：not-a-version'),
        )
        for case_name, ctx in bad_contexts:
            bad_dir = self._write_valid_source(self.root / f'bad_{case_name}')
            _write_json(
                bad_dir / 'starfarer.api.json',
                [
                    *self.base_jar_rows,
                    {
                        'key': 'starfarer.api.jar#000779',
                        'original': 'Unexpected',
                        'translation': '',
                        'stage': 0,
                        'context': ctx,
                    },
                ],
            )
            cases.append((case_name, bad_dir))

        # 9. 当前有效词条却带退役标记（无论旧版或当前版）
        d9 = self._write_valid_source(self.root / 'bad_active_marked_retired')
        _write_json(
            d9 / 'starfarer.api.json',
            [
                dict(
                    self.base_jar_rows[0],
                    context='版本：0.98-RC8\n最后适用版本：0.98a-RC8',
                ),
                self.base_jar_rows[1],
            ],
        )
        cases.append(('active_marked_retired', d9))

        d9_cur = self._write_valid_source(self.root / 'bad_active_marked_cur_retired')
        _write_json(
            d9_cur / 'starfarer.api.json',
            [
                dict(
                    self.base_jar_rows[0],
                    context='版本：0.98-RC8\n最后适用版本：0.98.5a-RC10',
                ),
                self.base_jar_rows[1],
            ],
        )
        cases.append(('active_marked_retired_current_ver', d9_cur))

        # 10. JSON 对象存在重复键
        d10 = self._write_valid_source(self.root / 'bad_dup_json_member')
        (d10 / 'starfarer.api.json').write_text(
            (
                '[{"key": "a", "key": "b", "original": "x", '
                '"translation": "", "stage": 0}]'
            ),
            encoding='utf-8',
        )
        cases.append(('dup_json_member', d10))

        for name, bad_dir in cases:
            with self.subTest(case=name):
                with self.assertRaises(ValueError):
                    ss_sync.sync(self.repo, self.game, bad_dir)
                self.assertEqual(
                    _read_tree(self.repo / 'para_tranz' / 'output'), before_out
                )
                self.assertEqual(_read_tree(self.repo / 'localization'), before_loc)

    def test_cross_module_migration_plan_apply_and_sync_excludes_retired_and_reports(
        self,
    ) -> None:
        old_jar = [
            {
                'key': 'starfarer.api.jar#000001',
                'original': 'Hello %s',
                'translation': '你好 %s',
                'stage': 5,
                'context': '参考游戏版本：0.98a-RC8\n词条格式：v3',
                'id': 1001,
                'extra': {'lock': True},
            },
            {
                'key': 'starfarer.api.jar#000002',
                'original': 'Old label',
                'translation': '旧标签',
                'stage': 1,
                'context': '参考游戏版本：0.98a-RC8\n词条格式：v3',
                'id': 1002,
            },
            {
                'key': 'starfarer.api.jar#000999',
                'original': 'Retired jar text',
                'translation': '已退役 Jar 译文',
                'stage': 5,
                'context': '参考游戏版本：0.98a-RC8\n词条格式：v3',
                'id': 1999,
            },
        ]
        cur_jar = [
            {
                'key': 'starfarer.api.jar#000001',
                'original': 'Hello %s',
                'context': '参考游戏版本：0.98.5a-RC10\n词条格式：v3',
            },
            {
                'key': 'starfarer.api.jar#000012',
                'original': 'Old label!',
                'context': '参考游戏版本：0.98.5a-RC10\n词条格式：v3',
            },
            {
                'key': 'starfarer.api.jar#000013',
                'original': 'Fresh entry',
                'context': '参考游戏版本：0.98.5a-RC10\n词条格式：v3',
            },
        ]
        jar_changes = ss_migration.plan(
            old_jar,
            cur_jar,
            renames={'starfarer.api.jar#000002': 'starfarer.api.jar#000012'},
            retire=['starfarer.api.jar#000999'],
            questions={
                'starfarer.api.jar#000001': '请复核语境，非最后适用版本：0.98a-RC8'
            },
            last_version='0.98a-RC8',
        )
        applied_jar = ss_migration.apply(old_jar, jar_changes)

        old_csv = [
            {
                'key': 'abilities.csv#burn$name',
                'original': 'Emergency Burn',
                'translation': '紧急加速',
                'stage': 5,
                'context': (
                    '版本：0.98-RC8 词条格式：v2\n文件：abilities.csv\n行：00004'
                ),
                'id': 2001,
            },
            {
                'key': 'abilities.csv#retired$desc',
                'original': 'Removed ability',
                'translation': '已移除技能',
                'stage': 5,
                'context': (
                    '版本：0.98-RC8 词条格式：v2\n文件：abilities.csv\n行：00009'
                ),
                'id': 2002,
            },
        ]
        cur_csv = [
            {
                'key': 'abilities.csv#burn$name',
                'original': 'Emergency Burn',
                'context': (
                    '版本：0.98.5a-RC10 词条格式：v2\n文件：abilities.csv\n行：00004'
                ),
            },
        ]
        csv_changes = ss_migration.plan(
            old_csv,
            cur_csv,
            retire=['abilities.csv#retired$desc'],
            last_version='0.98-RC8',
        )
        applied_csv = ss_migration.apply(old_csv, csv_changes)

        old_reports: list[dict[str, Any]] = [
            {
                'key': (
                    "reports.csv#('food_shortage', 'possible', '', 'player_intel')"
                    '$subject'
                ),
                'original': 'Possible food shortage $onOrAt $market',
                'translation': '$market 有可能出现食品短缺',
                'stage': 1,
                'context': (
                    'reports.csv第0001行\n'
                    '[本行原始数据]\n'
                    "{'event_type': 'food_shortage',\n"
                    " 'subject': 'Possible food shortage $onOrAt $market'}"
                ),
                'id': 3001,
            },
            {
                'key': (
                    "reports.csv#('food_shortage', 'possible', '', 'player_intel')"
                    '$summary'
                ),
                'original': 'Analysis suggests a food shortage.',
                'translation': '情报分析提示有可能出现食品短缺。',
                'stage': 1,
                'context': 'reports.csv第0001行',
                'id': 3002,
            },
        ]
        reports_changes = ss_migration.plan(
            old_reports,
            [],
            retire=[row['key'] for row in old_reports],
            last_version='0.98a-RC8',
        )
        applied_reports = ss_migration.apply(old_reports, reports_changes)
        self.assertEqual(
            ss_migration.export_active(applied_reports, active_keys=[]),
            [],
        )

        # 本地 RC10 基准快照仅含当前有效词条，不含已退役词条与整文件退役的 reports.json
        base_jar = ss_migration.export_active(
            applied_jar,
            active_keys=[r['key'] for r in cur_jar],
            snapshot_fields_only=True,
        )
        base_csv = ss_migration.export_active(
            applied_csv,
            active_keys=[r['key'] for r in cur_csv],
            snapshot_fields_only=True,
        )
        _write_json(
            self.repo / 'para_tranz' / 'output' / 'starfarer.api.json', base_jar
        )
        _write_json(
            self.repo
            / 'para_tranz'
            / 'output'
            / 'data'
            / 'campaign'
            / 'abilities.json',
            base_csv,
        )

        # 离线模拟平台导出：保留所有已退役记录（包括 reports.json），同时更新译文
        applied_jar[1]['translation'] = '新标签'
        applied_jar[1]['stage'] = 1
        applied_jar[3]['translation'] = '全新词条'
        applied_jar[3]['stage'] = 1
        applied_csv[0]['translation'] = '紧急推进'

        src = self.root / 'cross_module_source'
        _write_json(src / 'starfarer.api.json', applied_jar)
        _write_json(src / 'data' / 'campaign' / 'abilities.json', applied_csv)
        _write_json(src / 'data' / 'campaign' / 'reports.json', applied_reports)

        seen_snapshot_files: list[list[str]] = []

        def check_validate(repo: Path, snapshot: Path, work: Path) -> None:
            seen_snapshot_files.append(sorted(_read_tree(snapshot)))

        calls = self._install_fake_workers(validate_jars=check_validate)

        with mock.patch.dict(sys.modules):
            sys.modules.pop('para_tranz.utils.paratranz_api', None)
            with mock.patch(
                'ss_tool.download_credentials.load_download_credentials',
                side_effect=AssertionError('不应读取 .env'),
            ):
                ss_sync.sync(self.repo, self.game, src)
                self.assertNotIn('para_tranz.utils.paratranz_api', sys.modules)

        self.assertEqual(
            seen_snapshot_files,
            [['data/campaign/abilities.json', 'starfarer.api.json']],
        )
        self.assertEqual([c[0] for c in calls], ['render_texts'])

        out_dir = self.repo / 'para_tranz' / 'output'
        self.assertFalse((out_dir / 'data' / 'campaign' / 'reports.json').exists())

        synced_jar = json.loads(
            (out_dir / 'starfarer.api.json').read_text(encoding='utf-8')
        )
        self.assertEqual(
            [row['key'] for row in synced_jar],
            [
                'starfarer.api.jar#000001',
                'starfarer.api.jar#000012',
                'starfarer.api.jar#000013',
            ],
        )
        self.assertEqual(synced_jar[0]['stage'], 2)
        self.assertEqual(synced_jar[0]['extra'], {'lock': True})
        self.assertEqual(synced_jar[1]['translation'], '新标签')
        self.assertEqual(synced_jar[1]['stage'], 1)
        self.assertEqual(synced_jar[2]['translation'], '全新词条')

        synced_csv = json.loads(
            (out_dir / 'data' / 'campaign' / 'abilities.json').read_text(
                encoding='utf-8'
            )
        )
        self.assertEqual(
            [row['key'] for row in synced_csv], ['abilities.csv#burn$name']
        )
        self.assertEqual(synced_csv[0]['translation'], '紧急推进')
        self.assertEqual(
            synced_csv[0]['context'],
            '版本：0.98.5a-RC10/v3\n文件：abilities.csv\n行：00004',
        )

        # 同步产物同样可直接通过 migration.export_active 完整性校验
        self.assertEqual(
            len(
                ss_migration.export_active(
                    synced_jar, active_keys=[row['key'] for row in cur_jar]
                )
            ),
            len(cur_jar),
        )
        self.assertEqual(
            len(
                ss_migration.export_active(
                    synced_csv, active_keys=[row['key'] for row in cur_csv]
                )
            ),
            len(cur_csv),
        )

    def test_historical_retirement_is_not_a_last_used_version(self) -> None:
        key = 'starfarer_obf.jar:legacy.class#"old"'
        old = [
            dict(
                key=key,
                original='old',
                translation='旧',
                stage=1,
                id=5,
                context='旧说明',
            )
        ]
        ops = ss_migration.plan(old, [], historical_retire=[key])
        rows = ss_migration.apply(old, ops)
        context = rows[0]['context']
        self.assertEqual(
            context,
            '旧说明\n历史退役：最后收录版本：0.98a-RC8；'
            '0.98a-RC8 与 0.98.5a-RC9 均未启用',
        )
        self.assertTrue(ss_sync._is_retired_old_context(context))
        path = self.repo / 'history.json'
        _write_json(path, rows)

        check = ss_sync._validate_and_filter_file
        self.assertEqual(
            check(
                'starfarer_obf.json', path, {}, ss_sync.GAME_VERSION, self.exclusions
            ),
            [],
        )
        with self.assertRaises(ValueError):
            check('starfarer.api.json', path, {}, ss_sync.GAME_VERSION, self.exclusions)
        with self.assertRaises(ValueError):
            check(
                'starfarer_obf.json',
                path,
                {key: 'old'},
                ss_sync.GAME_VERSION,
                self.exclusions,
            )
        self.assertFalse(ss_sync._is_retired_old_context(context, '0.98a-RC8'))
        self.assertEqual(ss_migration.export_active(rows), [])
        self.assertEqual(ss_migration.apply(rows, ops, reverse=True), old)
        for bad in [
            context + '？',
            context + '\n最后适用版本：0.98a-RC8',
            context.replace('RC8', 'RC9'),
        ]:
            self.assertFalse(ss_sync._is_retired_old_context(bad))
        with self.assertRaises(ValueError):
            ss_migration.plan(old, [], historical_retire=[key], retire=[key])
        with self.assertRaises(ValueError):
            ss_migration.plan(old, [], historical_retire=[key], last_version='0.97a')

    def test_cross_module_retired_context_contract_matches_migration(self) -> None:
        base_row = {
            'key': 'rules.csv#old',
            'original': 'Legacy',
            'translation': '旧文',
            'stage': 5,
            'context': '版本：0.97\n文件：rules.csv',
        }
        for ver in ('0.97a', '0.98-RC8', '0.98a-RC8'):
            changes = ss_migration.plan(
                [base_row], [], retire=['rules.csv#old'], last_version=ver
            )
            retired_row = ss_migration.apply([base_row], changes)[0]
            self.assertTrue(ss_migration.is_retired(retired_row))
            self.assertTrue(ss_sync._is_retired_old_context(retired_row['context']))

        question_changes = ss_migration.plan(
            [base_row],
            [
                {
                    'key': 'rules.csv#old',
                    'original': 'Legacy',
                    'context': '版本：0.98.5a-RC9',
                }
            ],
            questions={'rules.csv#old': '注意：不可标注最后适用版本：0.98a-RC8'},
        )
        question_row = ss_migration.apply([base_row], question_changes)[0]
        self.assertFalse(ss_migration.is_retired(question_row))
        self.assertFalse(ss_sync._is_retired_old_context(question_row['context']))

        for nonstandard in (
            '已退役（最后适用游戏版本：0.98a-RC8）',
            '[已退役] 最后适用：0.97a',
        ):
            row = dict(base_row, context=nonstandard)
            self.assertFalse(ss_migration.is_retired(row))
            self.assertFalse(ss_sync._is_retired_old_context(nonstandard))

    def test_rollback_when_validate_jars_or_render_texts_fails(self) -> None:
        src = self._write_valid_source()
        before_out = _read_tree(self.repo / 'para_tranz' / 'output')
        before_loc = _read_tree(self.repo / 'localization')

        def boom_jars(repo: Path, snapshot: Path, work: Path) -> None:
            (work / 'partial.jar').write_bytes(b'x')
            raise RuntimeError('Jar 校验失败')

        self._install_fake_workers(validate_jars=boom_jars)
        with self.assertRaisesRegex(RuntimeError, 'Jar 校验失败'):
            ss_sync.sync(self.repo, self.game, src)
        self.assertEqual(_read_tree(self.repo / 'para_tranz' / 'output'), before_out)
        self.assertEqual(_read_tree(self.repo / 'localization'), before_loc)

        def boom_texts(repo: Path, game: Path, snapshot: Path, dest: Path) -> None:
            out = dest / 'data' / 'campaign' / 'abilities.csv'
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text('half written', encoding='utf-8')
            raise RuntimeError('文本生成失败')

        self._install_fake_workers(render_texts=boom_texts)
        with self.assertRaisesRegex(RuntimeError, '文本生成失败'):
            ss_sync.sync(self.repo, self.game, src)
        self.assertEqual(_read_tree(self.repo / 'para_tranz' / 'output'), before_out)
        self.assertEqual(_read_tree(self.repo / 'localization'), before_loc)

    def test_atomic_rollback_when_swap_fails_mid_commit(self) -> None:
        src = self._write_valid_source()
        self._install_fake_workers()
        before_out = _read_tree(self.repo / 'para_tranz' / 'output')
        before_loc = _read_tree(self.repo / 'localization')
        real_replace = ss_sync._replace_dir

        for fail_on_call in (3, 4):
            with self.subTest(fail_on_call=fail_on_call):
                counter = {'n': 0}

                def flaky_replace(src_dir: Path, dst_dir: Path) -> None:
                    counter['n'] += 1
                    if counter['n'] == fail_on_call:
                        raise PermissionError('模拟目标目录被占用')
                    real_replace(src_dir, dst_dir)

                with mock.patch.object(
                    ss_sync, '_replace_dir', side_effect=flaky_replace
                ):
                    with self.assertRaises(PermissionError):
                        ss_sync.sync(self.repo, self.game, src)

                self.assertEqual(
                    _read_tree(self.repo / 'para_tranz' / 'output'), before_out
                )
                self.assertEqual(_read_tree(self.repo / 'localization'), before_loc)
                leftovers = [
                    p.name
                    for p in (
                        *self.repo.iterdir(),
                        *(self.repo / 'para_tranz').iterdir(),
                    )
                    if p.name.startswith('.sync-')
                ]
                self.assertEqual(leftovers, [])

    def test_atomic_rollback_when_localization_did_not_exist_initially(self) -> None:
        target = self.repo / 'localization'
        staged = self.root / 'staged'
        target.rename(staged)
        src = self._write_valid_source()
        snapshot = self.repo / 'para_tranz' / 'output'
        before_out = _read_tree(snapshot)
        real_replace = ss_sync._replace_dir
        counter = {'n': 0}

        def flaky_replace(src_dir: Path, dst_dir: Path) -> None:
            counter['n'] += 1
            if counter['n'] == 3:
                raise PermissionError('模拟首次写入 localization 失败')
            real_replace(src_dir, dst_dir)

        with mock.patch.object(ss_sync, '_replace_dir', side_effect=flaky_replace):
            with self.assertRaises(PermissionError):
                ss_sync._commit_directories(src, snapshot, staged, target)

        self.assertEqual(_read_tree(snapshot), before_out)
        self.assertFalse(target.exists())

    def test_pinned_project_and_fresh_artifact(self):
        api = paratranz_api
        with (
            mock.patch.object(api, '_request') as request,
            mock.patch.object(api, 'urlopen') as download,
            mock.patch.object(api, '_extract_zip'),
            mock.patch.object(api.time, 'sleep'),
        ):
            with self.assertRaisesRegex(ValueError, '不一致'):
                api.download_paratranz_export(
                    self.repo, configured=21794, api_key='test', project=3489
                )
            request.assert_not_called()
            request.side_effect = HTTPError('test', 403, 'no', Message(), None)
            with self.assertRaisesRegex(ValueError, '未使用旧包'):
                api.download_paratranz_export(
                    self.repo, configured=21794, api_key='test', project=21794
                )
            download.assert_not_called()
            job = dict(project=21794, createdAt='2026-01-01T00:00:03Z')
            request.side_effect = [
                job,
                dict(results=[dict(job, id=1, createdAt='2026-01-01T00:00:00Z')]),
                dict(results=[dict(job, id=2)]),
            ]
            api.download_paratranz_export(
                self.repo, configured=21794, api_key='test', project=21794
            )
            req = download.call_args.args[0]
            self.assertTrue(
                req.full_url.endswith('/projects/21794/artifacts/download?id=2')
            )
            self.assertNotIn('Authorization', req.headers)
            self.assertEqual(req.unredirected_hdrs['Authorization'], 'Bearer test')
            request.side_effect = [job, dict(job, id=3, project=3489)]
            with self.assertRaisesRegex(ValueError, '不符'):
                api.download_paratranz_export(
                    self.repo, configured=21794, api_key='test', project=21794
                )
            download.assert_called_once()

    def test_download_credentials_only_use_download_settings(self):
        import os

        from ss_tool.download_credentials import load_download_credentials

        env = self.repo / '.env'
        env.write_text(
            'PARATRANZ_AGENT_API_KEY=agent-only\n'
            'PARATRANZ_PROJECT_ID=21794\nPARATRANZ_PROJECT_ID=3489\n',
            encoding='utf-8',
        )
        with mock.patch.dict(
            os.environ, {'PARATRANZ_AGENT_API_KEY': 'agent'}, clear=True
        ):
            self.assertEqual(load_download_credentials(env), (21794, ''))
            env.write_text('PARATRANZ_API_KEY=file-key\n', encoding='utf-8')
            self.assertEqual(load_download_credentials(env), (0, 'file-key'))
            os.environ.update(PARATRANZ_PROJECT_ID='3489', PARATRANZ_API_KEY='env-key')
            self.assertEqual(load_download_credentials(env), (3489, 'env-key'))

    def test_importing_paratranz_api_does_not_read_env(self) -> None:
        import importlib

        with mock.patch(
            'ss_tool.download_credentials.load_download_credentials',
            side_effect=AssertionError('不应读取 .env'),
        ):
            importlib.reload(paratranz_api)

    def test_sync_with_source_none_uses_isolated_download_and_fails_cleanly(
        self,
    ) -> None:
        src = self._write_valid_source()
        calls = self._install_fake_workers()
        self.enterContext(
            mock.patch(
                'ss_tool.download_credentials.load_download_credentials',
                return_value=(3489, 'test'),
            )
        )

        def fake_download(
            dest: Path | None = None, *, configured, api_key, project=None
        ) -> bool:
            assert dest is not None
            self.assertNotEqual(
                dest.resolve(), (self.repo / 'para_tranz' / 'output').resolve()
            )
            shutil.copytree(src, dest, dirs_exist_ok=True)
            return True

        with mock.patch.object(
            paratranz_api, 'download_paratranz_export', side_effect=fake_download
        ) as download:
            ss_sync.sync(self.repo, self.game, None)
            download.assert_called_once_with(
                dest=mock.ANY, configured=3489, api_key='test', project=None
            )
            self.assertEqual(
                json.loads(self.version_path.read_bytes())['version'], '2027.01.02'
            )
            self.today.return_value = date(2027, 1, 3)
            ss_sync.sync(self.repo, self.game, project=3489, update_version=False)
            download.assert_called_with(
                dest=mock.ANY, configured=3489, api_key='test', project=3489
            )
            self.assertEqual(
                json.loads(self.version_path.read_bytes())['version'], '2027.01.02'
            )
            ss_sync.sync(self.repo, self.game, project=3489)

        self.assertEqual(len(calls), 6)
        self.assertEqual(
            json.loads(self.version_path.read_bytes())['version'], '2027.01.03'
        )
        self.assertIn(
            '你好 %s',
            (self.repo / 'para_tranz' / 'output' / 'starfarer.api.json').read_text(
                encoding='utf-8'
            ),
        )

        # 下载返回 False 时不改动工作区
        self.today.return_value = date(2027, 1, 4)
        before = _read_tree(self.repo)
        with mock.patch.object(
            paratranz_api, 'download_paratranz_export', return_value=False
        ):
            with self.assertRaises(RuntimeError):
                ss_sync.sync(self.repo, self.game, None)

        self.assertEqual(_read_tree(self.repo), before)

    def test_paratranz_archive_extract_rejects_traversal_symlinks_and_duplicates(
        self,
    ) -> None:
        evil_cases = [
            ('dotdot_posix', [('utf8/../../evil.json', b'[]', None)]),
            ('dotdot_win', [('utf8\\..\\..\\evil.json', b'[]', None)]),
            ('abs_posix', [('/evil.json', b'[]', None)]),
            ('drive_letter', [('C:/evil.json', b'[]', None)]),
            ('symlink', [('utf8/link.json', b'target', 0o120777)]),
            (
                'dup_exact',
                [('utf8/a.json', b'[1]', None), ('utf8/a.json', b'[2]', None)],
            ),
            (
                'dup_case',
                [
                    ('utf8/Data/a.json', b'[1]', None),
                    ('utf8/data/A.json', b'[2]', None),
                ],
            ),
            (
                'dir_file_conflict',
                [('utf8/data/', b'', None), ('utf8/data', b'[1]', None)],
            ),
        ]
        for name, entries in evil_cases:
            with self.subTest(case=name):
                dest = self.root / f'extract_{name}'
                dest.mkdir()
                zip_bytes = _make_zip_bytes(entries)
                with self.assertRaises(ValueError):
                    paratranz_api._extract_zip(zip_bytes, dest)
                self.assertEqual(list(dest.iterdir()), [])

        good_bytes = _make_zip_bytes(
            [
                ('utf8/', b'', None),
                ('utf8/starfarer.api.json', b'[]', None),
                ('utf8/data/campaign/abilities.json', b'[]', None),
            ]
        )
        good_dest = self.root / 'extract_ok'
        paratranz_api._extract_zip(good_bytes, good_dest)
        self.assertEqual(
            sorted(_read_tree(good_dest)),
            ['data/campaign/abilities.json', 'starfarer.api.json'],
        )


if __name__ == '__main__':
    unittest.main()

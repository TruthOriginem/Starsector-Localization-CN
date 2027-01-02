"""全部请求由内存平台或假 HTTPS 连接接管。"""

import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from para_tranz.config import CONTEXT_HEADER
from ss_tool import cli, entries


def row(key, number):
    return dict(
        id=number,
        key=key,
        project=21794,
        fileId=42,
        stage=0,
        original='An item',
        translation='',
        context=CONTEXT_HEADER,
        updatedAt='t0',
        history=[],
        importHistory=[],
        comments=[],
    )


class EntriesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / 'one'
        self.account = dict(username='jnxyp-agent', id=87444, permissions={'21794': 3})
        self.member = dict(uid=87444, project=21794, permission=3)
        self.file = dict(id=42, name='data/test.json', project=21794, locked=1)
        self.rows: dict[int, dict[str, Any]] = {
            101: row('A', 101),
            102: dict(row('B', 102), stage=-1),
        }
        self.writes = []
        self.fault = ''
        self.request = self.enterContext(
            patch.object(entries, '_request', side_effect=self.api)
        )
        self.args = dict(
            project=21794,
            file=self.file['name'],
            key='C',
            original='A new item',
            operation='add',
            journal=self.folder,
        )
        self.local = self.root / 'repo/data/snapshots/data/test.json'
        self.local.parent.mkdir(parents=True)
        self.item = dict(
            key='C',
            original='A new item',
            stage=0,
            translation='',
            context=CONTEXT_HEADER + '\n排序键：json test.json$.item\n操作说明',
        )
        self.local.write_text(json.dumps([self.item]), encoding='utf-8')
        self.delete = dict(
            operation='delete', entry_id=101, key='A', original='An item'
        )

    def api(self, method, path, body=None):
        if path == '/account':
            return self.account
        self.assertTrue(path.startswith('/projects/21794/'))
        if path.endswith('/members'):
            return [self.member]
        if path.endswith('/files'):
            return [self.file]
        if method == 'GET':
            if '?' not in path:
                return deepcopy(self.rows[int(path.split('/')[-1])])
            query = parse_qs(urlsplit(path).query)
            self.assertEqual(query['mode'], ['4'])
            self.assertEqual(query['file'], ['42'])
            page = int(query['page'][0])
            size = len(self.rows)
            return dict(
                page=page,
                pageCount=size,
                rowCount=size + int(self.fault == 'missing'),
                results=deepcopy(list(self.rows.values())[page - 1 : page]),
            )
        self.assertTrue((self.folder / 'intent.json').is_file())
        self.writes.append((method, path, body))
        if self.fault == 'timeout':
            raise TimeoutError
        if method == 'POST':
            assert body is not None
            self.rows[103] = dict(row('C', 103), **body)
            if self.fault == 'wrong':
                self.rows[103]['translation'] = '错误'
            if self.fault == 'neighbor':
                self.rows[101]['original'] = 'drift'
            return {'id': 101 if self.fault == 'reused' else 103}
        self.assertEqual(method, 'DELETE')
        self.assertEqual(path, '/projects/21794/strings/101')
        if self.fault != 'noop':
            del self.rows[101]
        return None

    def run_action(self, **kwargs):
        entries.maintain(self.root / 'repo', self.root / 'game', **(self.args | kwargs))

    def plan(self, **kwargs):
        self.run_action(**kwargs)
        self.assertFalse(self.writes)
        return json.loads((self.folder / 'plan.json').read_text(encoding='utf-8'))

    def test_add_and_single_use_backup(self):
        saved = self.plan()
        self.assertEqual(saved['plan']['before']['B'], self.rows[102])
        self.run_action(confirm=saved['confirm'])
        self.assertEqual(
            self.writes,
            [
                (
                    'POST',
                    '/projects/21794/strings',
                    dict(
                        key='C',
                        fileId=42,
                        original='A new item',
                        stage=0,
                        translation='',
                        context=CONTEXT_HEADER
                        + '\n排序键：json test.json$.item\n操作说明',
                    ),
                )
            ],
        )
        self.assertEqual(
            {p.stem for p in self.folder.iterdir()},
            {'plan', 'intent', 'reply', 'after', 'verified'},
        )
        with self.assertRaises(ValueError):
            self.run_action(confirm=saved['confirm'])
        self.assertEqual(len(self.writes), 1)

    def test_verification_never_rewrites_or_accepts_drift(self):
        code = self.plan()['confirm']
        with self.assertRaises(ValueError):
            self.run_action(verify_only=True)
        self.run_action(confirm=code)
        self.request.reset_mock()
        logs = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        self.run_action(verify_only=True)
        with self.assertRaises(ValueError):
            self.run_action(verify_only=True, confirm=code)
        with self.assertRaises(ValueError):
            self.run_action(verify_only=True, key='other')
        self.rows[103].update(stage=1, translation='新译文')
        with self.assertRaisesRegex(ValueError, '状态 1'):
            self.run_action(verify_only=True)
        self.rows[101]['translation'] = '另一条'
        with self.assertRaisesRegex(ValueError, '非预期变化'):
            self.run_action(verify_only=True)
        self.assertTrue(
            all(call.args[0] == 'GET' for call in self.request.call_args_list)
        )
        self.assertEqual(logs, {p.name: p.read_bytes() for p in self.folder.iterdir()})
        self.assertEqual(len(self.writes), 1)

    def test_interrupted_readback_can_be_verified_without_resending(self):
        code = self.plan()['confirm']
        before = entries._snapshot(21794, 42)
        with (
            patch.object(
                entries, '_snapshot', side_effect=[before, RuntimeError('第 3 页中断')]
            ),
            self.assertRaisesRegex(RuntimeError, '第 3 页中断.*--verify-only'),
        ):
            self.run_action(confirm=code)
        self.run_action(verify_only=True)
        self.assertEqual(len(self.writes), 1)
        self.assertFalse((self.folder / 'verified.json').exists())

    def test_exact_multiline_original_from_local_only_when_adding(self):
        text = '    "Zeke" (testing)\n    Mathieu (testing)'
        self.local.write_text(
            json.dumps([self.item | dict(original=text)]), encoding='utf-8'
        )
        with self.assertRaisesRegex(ValueError, '--original'):
            self.run_action(**(self.delete | dict(original=None)))
        self.request.assert_not_called()
        saved = self.plan(original=None)
        self.assertEqual(saved['plan']['target']['original'], text)
        self.run_action(original=None, confirm=saved['confirm'])
        self.assertEqual(self.rows[103]['original'], text)

    def test_rejects_unreviewed_source_and_active_deletion(self):
        for change in [
            dict(stage=1),
            dict(translation='draft'),
            dict(context='旧版'),
            dict(context=CONTEXT_HEADER),
            dict(context=CONTEXT_HEADER + '\n排序键：待定'),
            dict(context=CONTEXT_HEADER + '\n历史退役：旧版'),
        ]:
            self.local.write_text(json.dumps([self.item | change]), encoding='utf-8')
            with self.assertRaises(ValueError):
                self.run_action()
        self.local.write_text(json.dumps([self.item | dict(key='A')]), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '仍在使用'):
            self.run_action(**self.delete)
        self.assertFalse(self.writes)

    def test_delete_rejects_old_or_incomplete_local_baseline_before_network(self):
        for rows in [
            [],
            [self.item, self.item],
            [self.item | dict(context='版本：0.98a-RC8 词条格式：v2')],
            [self.item | dict(stage=True)],
            [self.item, dict(key='B')],
        ]:
            self.local.write_text(json.dumps(rows), encoding='utf-8')
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.run_action(**self.delete)
        self.request.assert_not_called()

    def test_mixed_remote_versions_require_migration_instead(self):
        with patch.dict(self.rows[102], context='旧版本'):
            for action in ({}, self.delete):
                with self.assertRaisesRegex(ValueError, '平台文件存在其他版本'):
                    self.run_action(**action)
        with patch.dict(self.rows[102], context='旧版本\n最后适用版本：0.98a-RC8'):
            self.plan()
        self.assertFalse(self.writes)

    def test_hidden_or_active_collision(self):
        for key in ('A', 'B'):
            self.local.write_text(
                json.dumps([self.item | dict(key=key)]), encoding='utf-8'
            )
            with self.assertRaisesRegex(ValueError, '同键'):
                self.run_action(key=key)

    def test_delete_only_matched_empty_item(self):
        saved = self.plan(**self.delete)
        self.assertEqual(saved['plan']['target'], self.rows[101])
        self.run_action(**self.delete, confirm=saved['confirm'])
        self.assertEqual(list(self.rows), [102])
        self.assertEqual(len(self.writes), 1)

    def test_no_other_account_or_lower_role(self):
        for obj, attr, bad in [
            (self.account, 'username', 'other'),
            (self.account, 'id', 1),
            (self.account, 'permissions', {'21794': 2}),
            (self.member, 'permission', 1),
            (self.member, 'project', 3489),
            (self.member, 'uid', 1),
            (self.file, 'project', 3489),
        ]:
            with (
                self.subTest(attr=attr),
                patch.dict(obj, {attr: bad}),
                self.assertRaises(ValueError),
            ):
                self.run_action()
        self.assertFalse(self.writes)

    def test_invalid_targets_fail_closed(self):
        for changes in [
            dict(operation='delete'),
            dict(project=3),
            dict(journal=self.root / 'game/log'),
            dict(journal=self.root / 'repo/log'),
            dict(entry_id=4),
            dict(key='B'),
            dict(key='A'),
            dict(file='test'),
            dict(key='C', original='wrong'),
            self.delete | dict(original='wrong'),
            self.delete | dict(entry_id=102),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_action(**changes)
        self.fault = 'missing'
        with self.assertRaises(ValueError):
            self.run_action()
        self.assertFalse(self.writes)

    def test_protect_history_drafts_and_retired_items(self):
        for key, value in [
            ('stage', 1),
            ('translation', '草稿'),
            ('context', '旧版'),
            ('context', CONTEXT_HEADER + '\n历史退役：旧版'),
            ('comments', [{}]),
            ('history', [{}]),
            ('importHistory', [{}]),
            ('comments', None),
        ]:
            with (
                self.subTest(key=key),
                patch.dict(self.rows[101], {key: value}),
                self.assertRaises(ValueError),
            ):
                self.run_action(**self.delete)
        self.assertFalse(self.writes)

    def test_recheck_all_values_and_permissions(self):
        code = self.plan()['confirm']
        with self.assertRaises(ValueError):
            self.run_action(confirm='mismatch')
        with self.assertRaises(ValueError):
            self.run_action(confirm=code, original='edited')
        with patch.dict(self.member, permission=2), self.assertRaises(ValueError):
            self.run_action(confirm=code)
        self.rows[102]['updatedAt'] = 't1'
        with self.assertRaises(ValueError):
            self.run_action(confirm=code)
        self.assertFalse(self.writes)

    def test_missing_ack_or_unexpected_change_never_retries(self):
        for fault in ('timeout', 'noop', 'neighbor', 'wrong', 'reused'):
            with self.subTest(fault=fault):
                self.folder = self.root / fault
                self.args['journal'] = self.folder
                self.writes.clear()
                self.fault = fault
                self.rows.pop(103, None)
                kwargs = self.delete if fault == 'noop' else {}
                code = self.plan(**kwargs)['confirm']
                with self.assertRaisesRegex(RuntimeError, '禁止重试'):
                    self.run_action(confirm=code, **kwargs)
                with self.assertRaises(ValueError):
                    self.run_action(confirm=code, **kwargs)
                self.assertFalse((self.folder / 'verified.json').exists())
                self.assertEqual(len(self.writes), 1)

    def test_cli_preview_does_not_require_installed_game(self):
        with (
            patch.dict(os.environ, ORIGINAL_GAME_FOLDER=str(self.root / 'game')),
            patch('ss_tool.actions._REPO', self.root / 'repo'),
        ):
            self.assertEqual(
                cli.main(
                    [
                        'entries',
                        'add',
                        '--project',
                        '21794',
                        '--file',
                        'data/test.json',
                        '--key',
                        'C',
                        '--original',
                        'A new item',
                        '--journal',
                        str(self.folder),
                    ]
                ),
                0,
            )
        self.assertFalse(self.writes)
        self.assertTrue((self.folder / 'plan.json').is_file())


class TransportTest(unittest.TestCase):
    @patch.object(entries, 'HTTPSConnection')
    def test_no_personal_key_fallback_and_no_redirect_or_response_leak(self, http):
        with (
            patch.dict(os.environ, {'PARATRANZ_API_KEY': 'personal'}, clear=True),
            self.assertRaises(ValueError),
        ):
            entries._request('GET', '/account')
        http.assert_not_called()
        conn = http.return_value
        response = conn.getresponse.return_value
        response.status = 307
        response.read.return_value = b'sensitive'
        with (
            patch.dict(os.environ, {'PARATRANZ_AGENT_API_KEY': 'fake'}),
            self.assertRaisesRegex(RuntimeError, '307') as exc,
        ):
            entries._request('GET', '/account')
        self.assertNotIn('sensitive', str(exc.exception))
        self.assertNotIn('fake', str(exc.exception))
        conn.request.assert_called_once()
        conn.close.assert_called_once()
        response.read.assert_not_called()

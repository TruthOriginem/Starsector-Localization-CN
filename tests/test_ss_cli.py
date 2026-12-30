import contextlib
import io
import os
import sys
import types
import unittest
from typing import Any
from unittest import mock

from ss_tool import cli


class FakeStream(io.StringIO):
    def isatty(self):
        return True


class CliTests(unittest.TestCase):
    def setUp(self):
        self.calls: list[tuple[str, dict[str, Any]]] = []
        actions: Any = types.ModuleType('ss_tool.actions')
        actions.run = lambda command, **options: (
            self.calls.append((command, options)) or 0
        )
        self.actions = actions
        self.module_patch = mock.patch.dict(
            sys.modules, {'ss_tool.actions': self.actions}
        )
        self.module_patch.start()
        self.addCleanup(self.module_patch.stop)

    def invoke(self, argv, *, input_text='', tty=False, environment=None):
        stream = FakeStream if tty else io.StringIO
        stdin, stdout, stderr = stream(input_text), stream(), stream()
        with (
            mock.patch.object(sys, 'stdin', stdin),
            mock.patch.object(sys, 'stdout', stdout),
            mock.patch.object(sys, 'stderr', stderr),
            mock.patch.dict(os.environ, environment or {}, clear=True),
        ):
            result = cli.main(argv)
        return result, stdout.getvalue(), stderr.getvalue()

    def test_dispatch_options(self):
        cases = [
            (['sync'], 'sync', {'from_dir': None, 'update_version': True}),
            (
                ['sync', '--project', '21794'],
                'sync',
                {'from_dir': None, 'project': 21794, 'update_version': True},
            ),
            (
                ['sync', '--project', '3489', '--keep-version'],
                'sync',
                {'from_dir': None, 'project': 3489, 'update_version': False},
            ),
            (
                ['sync', '--from-dir', 'snapshot'],
                'sync',
                {'from_dir': 'snapshot', 'update_version': True},
            ),
            (
                ['sync', '--from-dir', 'snapshot', '--keep-version'],
                'sync',
                {'from_dir': 'snapshot', 'update_version': False},
            ),
            (
                ['extract', '--key', 'starfarer_obf.jar#005106'],
                'extract',
                {'key': 'starfarer_obf.jar#005106'},
            ),
            (['export', '--output', 'out'], 'export', {'output': 'out'}),
            (
                ['export', '--project', '21794'],
                'export',
                {'output': None, 'project': 21794},
            ),
            (['review-groups'], 'review-groups', {}),
            (['build'], 'build', {'font': 'all'}),
            (
                ['package', '--font', 'simsong', '--format', 'zip', '--full'],
                'package',
                {'font': 'simsong', 'format': 'zip', 'full': True},
            ),
            (['package'], 'package', {'font': 'all', 'format': 'all', 'full': False}),
            (['check', '--full'], 'check', {'full': True}),
            (['check', '--snapshot'], 'check', {'full': False, 'snapshot': True}),
            (['search', 'hello world'], 'search', {'query': 'hello world'}),
        ]
        for argv, command, options in cases:
            with self.subTest(argv=argv):
                self.assertEqual(self.invoke(argv)[0], 0)
                self.assertEqual(self.calls.pop(), (command, options))

    def test_extract_to_new_snapshot(self):
        keys = ['starfarer.api.jar#000123', 'starfarer_obf.jar#005106']
        for requested in (keys, keys[:1]):
            with self.subTest(keys=requested):
                argv = ['extract', '--key', *requested, '--output', 'out']
                self.assertEqual(self.invoke(argv)[0], 0)
                self.assertEqual(
                    self.calls.pop(), ('extract', {'key': requested, 'output': 'out'})
                )

    def test_missing_command_in_noninteractive_and_ci(self):
        for tty, environment in [(False, {}), (True, {'CI': 'true'})]:
            result, _, error = self.invoke([], tty=tty, environment=environment)
            self.assertEqual(result, 2)
            self.assertIn('请指定命令', error)
        self.assertFalse(self.calls)

    def test_missing_query_and_invalid_options(self):
        for argv in (
            ['search'],
            ['build', '--full'],
            ['check', '--full', '--snapshot'],
            ['package', '--font', 'other'],
            ['sync', '--project', '21794', '--from-dir', 'tmp'],
            ['extract'],
            ['extract', '--key'],
            ['extract', '--key', 'a', 'b'],
            ['extract', '--key', 'a', '--key', 'b'],
            ['extract', '--key', 'a', 'b', '--output', ' '],
        ):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    cli.main(argv)
                self.assertEqual(raised.exception.code, 2)
        self.assertFalse(self.calls)

    def test_menu_dispatch_return_and_exit(self):
        result, output, _ = self.invoke(
            [],
            input_text='4\n3\n3\n2\n0\n',
            tty=True,
            environment={'NO_COLOR': '1'},
        )
        self.assertEqual(result, 0)
        self.assertEqual(
            self.calls,
            [('package', {'font': 'simsong', 'format': 'zip', 'full': True})],
        )
        self.assertIn('操作完成', output)
        self.assertNotIn('\x1b[', output)

    def test_menu_sync_version_choice_and_cancel(self):
        choices = (
            '1\n1\nsnapshot\n2\n'  # 离线，保留版本号
            '1\n2\n1\n'  # 在线，更新版本号
            '1\n2\n0\n0\n'  # 返回主菜单并退出
        )
        result, _, _ = self.invoke([], input_text=choices, tty=True)
        self.assertEqual(result, 0)
        self.assertEqual(
            self.calls,
            [
                ('sync', {'from_dir': 'snapshot', 'update_version': False}),
                ('sync', {'from_dir': None, 'update_version': True}),
            ],
        )

    def test_menu_extract(self):
        result, output, _ = self.invoke(
            [], input_text='7\nstarfarer_obf.jar#005106\n0\n', tty=True
        )
        self.assertEqual(result, 0)
        self.assertIn('不上传', output)
        self.assertEqual(self.calls, [('extract', {'key': 'starfarer_obf.jar#005106'})])

    def test_menu_snapshot_check(self):
        self.assertEqual(self.invoke([], input_text='5\n3\n0\n', tty=True)[0], 0)
        self.assertEqual(self.calls, [('check', {'snapshot': True})])

    def test_menu_cancel_and_eof(self):
        self.assertEqual(self.invoke([], input_text='3\n0\n0\n', tty=True)[0], 0)
        self.assertEqual(self.invoke([], input_text='', tty=True)[0], 0)
        self.assertFalse(self.calls)

    def test_exceptions_and_action_exit_code(self):
        self.actions.run = mock.Mock(side_effect=ValueError('测试异常'))
        result, _, error = self.invoke(['build'])
        self.assertEqual(result, 1)
        self.assertIn('测试异常', error)
        self.actions.run = mock.Mock(return_value=7)
        self.assertEqual(self.invoke(['build'])[0], 7)
        self.actions.run = mock.Mock(side_effect=KeyboardInterrupt)
        self.assertEqual(self.invoke(['build'])[0], 130)

    def test_help_and_version_do_not_run_actions(self):
        for option in ('--help', '--version'):
            with (
                self.subTest(option=option),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                with self.assertRaises(SystemExit) as raised:
                    cli.main([option])
                self.assertEqual(raised.exception.code, 0)
                self.assertIn(cli.VERSION, output.getvalue())
        self.assertFalse(self.calls)


if __name__ == '__main__':
    unittest.main()

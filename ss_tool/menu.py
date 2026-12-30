"""适合窄终端的中文交互菜单。"""

import os
import sys

from para_tranz.version import GAME_VERSION as VERSION


def _heading(text):
    if (
        sys.stdout.isatty()
        and 'NO_COLOR' not in os.environ
        and os.environ.get('TERM') != 'dumb'
    ):
        return f'\033[1;36m{text}\033[0m'
    return text


def _choose(title, choices):
    print(f'\n{title}')
    for number, label, _ in choices:
        print(f'  {number}. {label}')
    print('  0. 退出' if title == '功能' else '  0. 返回')
    while True:
        value = input('请选择：').strip()
        if value == '0':
            return None
        for number, _, result in choices:
            if value == number:
                return result
        print('请输入列表中的数字。')


def _font():
    return _choose(
        '选择字体',
        [
            ('1', '全部', 'all'),
            ('2', '兰亭黑体', 'lantinghei'),
            ('3', '宋体', 'simsong'),
            ('4', '综艺体', 'zongyi'),
        ],
    )


def select_action():
    while True:
        print(f'\n{_heading("远行星号中文汉化工具")}  游戏 {VERSION}')
        command = _choose(
            '功能',
            [
                ('1', '同步译文', 'sync'),
                ('2', '导出词条', 'export'),
                ('3', '构建汉化文件', 'build'),
                ('4', '构建并打包', 'package'),
                ('5', '校验原版文件或本地快照', 'check'),
                ('6', '搜索字符串', 'search'),
                ('7', '按已审核的 Jar 映射补一条本地空译', 'extract'),
            ],
        )
        if command is None:
            return None
        if command in ('build', 'package'):
            font = _font()
            if font is None:
                continue
            options = {'font': font}
            if command == 'package':
                format_ = _choose(
                    '选择格式',
                    [('1', '全部', 'all'), ('2', 'EXE', 'exe'), ('3', 'ZIP', 'zip')],
                )
                if format_ is None:
                    continue
                kind = _choose(
                    '选择版本',
                    [('1', '独立汉化包', False), ('2', '含游戏的完整汉化版', True)],
                )
                if kind is None:
                    continue
                options.update(format=format_, full=kind)
            return command, options
        if command == 'check':
            scope = _choose(
                '选择校验范围',
                [
                    ('1', '构建所需文件', {'full': False}),
                    ('2', '整个原版目录', {'full': True}),
                    ('3', '本地快照质量（无需原版）', {'snapshot': True}),
                ],
            )
            if scope is None:
                continue
            return command, scope
        if command == 'extract':
            key = input('新 Jar 键（写入本地快照，不上传；留空返回）：').strip()
            if not key:
                continue
            return command, {'key': key}
        if command == 'search':
            query = input('搜索内容（留空返回）：').strip()
            if not query:
                continue
            return command, {'query': query}
        if command == 'sync':
            mode = _choose(
                '选择来源（校验通过后将更新本地快照和汉化文本）',
                [('1', '离线目录', 'offline'), ('2', '从 ParaTranz 下载', 'online')],
            )
            if mode is None:
                continue
            source = None
            if mode == 'offline':
                source = input('词条目录（留空返回）：').strip()
                if not source:
                    continue
            update_version = _choose(
                '汉化版本号',
                [('1', '更新为本机当天日期', True), ('2', '保留当前版本号', False)],
            )
            if update_version is None:
                continue
            return command, {'from_dir': source, 'update_version': update_version}
        return command, {'output': input('导出目录（留空自动创建）：').strip() or None}

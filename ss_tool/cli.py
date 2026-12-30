"""汉化工具的命令行入口。"""

import argparse
import os
import sys

from para_tranz.config import PROJECTS
from para_tranz.version import GAME_VERSION as VERSION

FONTS = ('all', 'lantinghei', 'simsong', 'zongyi')
FORMATS = ('all', 'exe', 'zip')


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs['add_help'] = False
        super().__init__(*args, **kwargs)
        self._optionals.title = '选项'
        self.add_argument('-h', '--help', action='help', help='显示帮助并退出')

    def format_usage(self):
        return super().format_usage().replace('usage:', '用法：', 1)

    def format_help(self):
        return super().format_help().replace('usage:', '用法：', 1)

    def error(self, message):
        message = message.replace(
            'the following arguments are required:', '缺少必要参数：'
        )
        message = message.replace('unrecognized arguments:', '无法识别的参数：')
        message = message.replace('invalid choice:', '无效选项：')
        message = message.replace('choose from', '可选值')
        message = message.replace('expected one argument', '需要一个参数')
        message = message.replace('argument ', '参数 ')
        self.print_usage(sys.stderr)
        self.exit(2, f'错误：{message}\n')


def make_parser():
    parser = Parser(
        prog='ss',
        description=f'远行星号中文汉化工具（游戏 {VERSION}）',
    )
    parser.add_argument(
        '--version', action='version', version=f'游戏 {VERSION}', help='显示版本并退出'
    )
    commands = parser.add_subparsers(
        dest='command', title='功能', metavar='命令', parser_class=Parser
    )
    extract = commands.add_parser(
        'extract',
        help='从已审核的 Jar 映射提取空译，不访问平台',
        allow_abbrev=False,
    )
    extract.add_argument(
        '--key',
        required=True,
        nargs='+',
        action='extend',
        help='新绑定的完整 Jar 键，如 starfarer_obf.jar#005106，可跨 Jar 指定多个',
    )
    extract.add_argument(
        '--output',
        metavar='PATH',
        default=argparse.SUPPRESS,
        help='完整快照的新目录；多键必填，单键省略时原地补入',
    )
    entries = commands.add_parser(
        'entries', help='预览或确认单条补词、误建空项删除', allow_abbrev=False
    )
    entries.add_argument('operation', choices=('add', 'delete'))
    entries.add_argument('--project', type=int, required=True, help='目标项目 ID')
    entries.add_argument('--file', required=True, help='平台完整文件名')
    entries.add_argument('--key', required=True, help='完整词条键')
    entries.add_argument(
        '--original', help='新增默认读取本地快照；删除必须提供精确原文'
    )
    entries.add_argument('--id', type=int, dest='entry_id', help='删除时必填的词条 ID')
    entries.add_argument('--journal', required=True, help='仓库与原版外的单次操作目录')
    mode = entries.add_mutually_exclusive_group()
    mode.add_argument('--confirm', help='核对预览后原样追加确认码；省略时只读')
    mode.add_argument(
        '--verify-only', action='store_true', help='用写入日志只读复核，不重发请求'
    )
    sync = commands.add_parser('sync', help='同步译文', description='同步译文')
    source = sync.add_mutually_exclusive_group()
    source.add_argument(
        '--from-dir', metavar='PATH', help='从本地目录同步，也会更新工作区'
    )
    source.add_argument(
        '--project',
        type=int,
        default=argparse.SUPPRESS,
        help='核对配置的项目 ID 并要求新导出，禁止回退旧包',
    )
    sync.add_argument(
        '--keep-version',
        dest='update_version',
        action='store_false',
        help='保留当前汉化版本号（默认更新为本机当天日期）',
    )
    export = commands.add_parser('export', help='导出词条', description='导出词条')
    export.add_argument('--output', metavar='PATH', help='指定导出目录')
    export.add_argument(
        '--project',
        type=int,
        choices=PROJECTS,
        default=argparse.SUPPRESS,
        help='关联词条组链接目标项目，默认正式项目 3489；只导出，不上传',
    )
    build = commands.add_parser(
        'build', help='构建汉化文件', description='构建汉化文件'
    )
    build.add_argument(
        '--font', choices=FONTS, default='all', help='选择字体（默认全部）'
    )
    package = commands.add_parser(
        'package', help='构建并打包', description='构建并打包'
    )
    package.add_argument(
        '--font', choices=FONTS, default='all', help='选择字体（默认全部）'
    )
    package.add_argument(
        '--format', choices=FORMATS, default='all', help='选择格式（默认全部）'
    )
    package.add_argument('--full', action='store_true', help='生成含游戏的完整汉化版')
    check = commands.add_parser(
        'check', help='校验原版文件或本地快照', description='校验原版文件或本地快照'
    )
    scope = check.add_mutually_exclusive_group()
    scope.add_argument('--full', action='store_true', help='校验整个原版目录')
    scope.add_argument(
        '--snapshot',
        action='store_true',
        default=argparse.SUPPRESS,
        help='仅检查本地快照的占位符、剧情变量和不可见字符，无需原版',
    )
    commands.add_parser(
        'review-groups',
        help='列出关联词条组编号、描述、文件和完整键（TSV），不访问平台',
    )
    search = commands.add_parser('search', help='搜索字符串', description='搜索字符串')
    search.add_argument('query', help='搜索内容')
    return parser


def _interactive():
    return bool(sys.stdin.isatty() and sys.stdout.isatty() and not os.environ.get('CI'))


def _run(command, options):
    # 不解析配置或加载业务模块，直到用户选择了实际操作。
    from ss_tool.actions import run

    return run(command, **options)


def main(argv=None):
    parser = make_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        if not _interactive():
            parser.print_usage(sys.stderr)
            print('错误：请指定命令；使用 ss --help 查看帮助。', file=sys.stderr)
            return 2
        from ss_tool.menu import select_action

        try:
            while True:
                selected = select_action()
                if selected is None:
                    return 0
                command, options = selected
                print('正在执行，请稍候…', flush=True)
                try:
                    result = _run(command, options)
                    print(
                        '操作完成。'
                        if result == 0
                        else f'操作失败（退出码 {result}）。'
                    )
                except Exception as exc:
                    print(f'操作失败：{exc}', file=sys.stderr)
        except EOFError, KeyboardInterrupt:
            print('\n已取消。')
            return 0

    options = vars(args).copy()
    command = options.pop('command')
    if command == 'extract':
        if 'output' in options:
            if not options['output'].strip():
                parser.error('请指定非空的 --output 目录')
        elif len(options['key']) != 1:
            parser.error('提取多个 Jar 键必须指定 --output 新目录')
        else:
            options['key'] = options['key'][0]
    try:
        return _run(command, options)
    except KeyboardInterrupt:
        print('\n已取消。', file=sys.stderr)
        return 130
    except Exception as exc:
        print(f'错误：{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

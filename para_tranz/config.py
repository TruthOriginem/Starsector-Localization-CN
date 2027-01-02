"""离线词条上下文、项目和字段契约。"""

import re
from pathlib import PurePath, PurePosixPath

from para_tranz.version import GAME_VERSION

DEFAULT_PROJECT = 3489
PROJECTS = (DEFAULT_PROJECT, 21794)
CONTEXT_HEADER = f'版本：{GAME_VERSION}/v3'
IGNORE_CONTEXT_PREFIX_MISMATCH_STRINGS = True
MAX_STRING_KEY_LENGTH = 256
UPDATE_STRING_ALLOW_EMPTY_TRANSLATION = True
REMOVE_TRANSLATION_WHEN_ORIGINAL_IS_EMPTY = True

_VERSION_LINE = re.compile(
    r'版本：[0-9]+(?:\.[0-9]+)+[a-z]?(?:-RC[0-9]+)?(?: 词条格式：v2|/v3)'
)


_FILE = r'[a-z0-9.-]+(?:/[a-z0-9.-]+)*'
_HEX = r'[0-9a-f]{6}'
_INNER = rf'(?:[0-9]{{4}}|n{_HEX})'
_JSON_SEGMENT = r'(?:\.[^\s.\[\]"$]+|\["[^\r\n]*?"\]|\[[0-9]{4}\])'
JAR_SORT_KEY = rf'(?:api|obf) {_HEX}\.{_HEX}\.{_INNER}\.{_INNER}\.{_HEX}:[0-9]{{4}}'
_SORT_KEY = re.compile(
    JAR_SORT_KEY + rf'|csv {_FILE}\.(?!00000)[0-9]{{5}}\.(?!00)[0-9]{{2}}'
    rf'|json {_FILE}\.[a-z0-9]+\${_JSON_SEGMENT}+(?:#key)?'
    rf'|java {_FILE}\.[0-9]{{4}}|txt {_FILE}\.txt'
)
_SORT_PREFIX = '排序键：'


def sort_path(path: PurePath | str, *, stem: bool = False) -> str:
    file = PurePosixPath(str(path).replace('\\', '/').lower().removeprefix('data/'))
    return (file.with_suffix('') if stem else file).as_posix().replace('_', '-')


def sort_line(value: str) -> str:
    if not _SORT_KEY.fullmatch(value):
        raise ValueError(f'排序键格式错误或数值溢出：{value!r}')
    return _SORT_PREFIX + value


def split_header(context: str) -> tuple[str, str, str]:
    """只消费版本行及紧随其后的机器排序键，正文包含原有分隔换行。"""
    first, _, rest = context.partition('\n')
    version = first.removesuffix('\r')
    if not _VERSION_LINE.fullmatch(version):
        return '', '', context
    second = rest.partition('\n')[0].removesuffix('\r')
    if re.match(r'\s*排序键\s*[:：]', second):
        value = second.removeprefix(_SORT_PREFIX)
        sort_line(value)
        return version, value, context[len(first) + 1 + len(second) :]
    return version, '', context[len(version) :]


def text_context(context: str, sort_key: str = '') -> str:
    """刷新非 Jar 版本和排序键，保留来源、空行和人工附注。"""
    version, previous, body = split_header(context)
    newline = '\r\n' if context.partition('\n')[0].endswith('\r') else '\n'
    header = CONTEXT_HEADER
    if sort_key or previous:
        header += newline + sort_line(sort_key or previous)
    if body and not version:
        body = newline + body
    return header + body


def require_sort_key(context: str) -> str:
    _, value, _ = split_header(context)
    if not value:
        raise ValueError('缺少排序键，请先从原版和映射重新提取词条')
    return value


def merge_notes(header: str, old: str, notes: str, *, previous_header: str = '') -> str:
    # 同结构的机器头也保留逐行换行符；插入排序行时沿用版本行的分隔符。
    if previous_header:
        separators = re.findall(r'\r?\n', previous_header)
        if (
            separators
            and not split_header(previous_header)[1]
            and split_header(header)[1]
        ):
            separators.insert(0, separators[0])
        if len(separators) == header.count('\n'):
            endings = iter(separators)
            header = re.sub(r'\r?\n', lambda _: next(endings), header)

    if not old:
        return header + notes
    if not notes:
        return header + old
    # 只合并完整行的重叠部分，保留附注内部的重复行、空白和原始换行符。
    prior = old.replace('\r\n', '\n') + '\n'
    incoming = notes.replace('\r\n', '\n')
    if incoming + '\n' in prior:
        return header + old
    for boundary in reversed(list(re.finditer(r'\r?\n', notes))):
        prefix = notes[: boundary.start()].replace('\r\n', '\n')
        if prior.endswith(prefix + '\n'):
            return header + old + notes[boundary.start() :]
    return header + old + notes


GROUP_DESCRIPTION = r'[A-Za-z0-9][A-Za-z0-9_:-]*'
# 整行替换，兼容演练项目中按描述检索的旧链接。人工附注原样保留。
_LINK = r'<a href="/projects/[0-9]+/strings\?context='
_LINE = re.compile(
    rf'\r?\n(?:关联词条组：{_LINK}%3E([0-9]{{5}})%3C%2Fa%3E" target="_blank">\1'
    rf'|联审组：\[RG:{GROUP_DESCRIPTION}\] {_LINK}%5BRG%3A[A-Za-z0-9_%:-]+%5D" '
    r'target="_blank">查看本组词条)</a>(?=\r?\n|\Z)'
)


def split_navigation(text: str) -> tuple[str, str]:
    """剥离整行机器链接，供迁移在合并人工附注后放回目标链接。"""
    link = ''
    for match in _LINE.finditer(text):
        link = match[0]
    return _LINE.sub('', text), link

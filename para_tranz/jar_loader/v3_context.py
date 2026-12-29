"""Jar v3 展示信息。仅用完整绑定反查，绝不从展示文本反推写入位置。"""

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

GAME_VERSION = re.compile(r'[0-9]+(?:\.[0-9]+)+[a-z]?(?:-RC[0-9]+)?')
_NAMESPACE = {
    'starfarer.api.jar': 'starfarer_api',
    'starfarer_obf.jar': 'starfarer_obf',
}
_METHOD = r'(?:[\w$]+|<(?:cl)?init>|&lt;(?:cl)?init&gt;)'
_SYMBOL = rf'(?P<ns>starfarer_api|starfarer_obf)\.[\w$.]+#{_METHOD}'
_HEADER = re.compile(
    rf'版本：{GAME_VERSION.pattern}/v3\r?\n中间名：{_SYMBOL}\r?\n'
    rf'原始名：[\w$.]+\.{_METHOD}(?=\r?\n|\Z)'
)
_TYPE = r'\[*(?:[BCDFIJSZ]|L[\w$/]+;)'
_OLD_HEADER = re.compile(
    rf'参考游戏版本：{GAME_VERSION.pattern}\r?\n词条格式：v3\r?\n'
    rf'中间名：shadow\.{_SYMBOL}\((?:{_TYPE})*\)(?:{_TYPE}|V)(?=\r?\n|\Z)'
)
_V2 = re.compile(
    rf'版本：{GAME_VERSION.pattern} 词条格式：v2\r?\n文件：(?P<jar>[^\r\n]+)\r?\n'
    r'类：[^\r\n]+\.class\r?\n常量号：[0-9]+\r?\n(?:同值序号：[0-9]+\r?\n)?'
)


def _suffix(row: Mapping[str, Any], namespace: str) -> str:
    text = row.get('context', '')
    match = _HEADER.match(text) or _OLD_HEADER.match(text)
    if match and match['ns'] == namespace:
        return text[match.end() :]
    # v2 数据含未转义的引号和换行；必须逐字核对后再移除。
    legacy = _V2.match(text)
    if legacy and _NAMESPACE.get(legacy['jar']) == namespace:
        newline = '\r\n' if legacy[0].endswith('\r\n') else '\n'
        data = f'原始数据："{row["original"]}"{newline}译文数据："{row["translation"]}"'
        if text.startswith(data, legacy.end()):
            rest = text[legacy.end() + len(data) :]
            if not rest or rest.startswith(('\n', '\r\n')):
                return rest
    return '\n' + text if text else ''


def merge_context(key: str, current: str, previous: Mapping[str, Any]) -> str:
    """只刷新可识别的 Jar 头；保留平台附注和本轮新增说明。"""
    header = _HEADER.match(current)
    if not header or _NAMESPACE.get(key.partition('#')[0]) != header['ns']:
        return current
    old = _suffix(previous, header['ns'])
    notes = current[header.end() :]
    if not old:
        return current
    if not notes:
        return header[0] + old
    # 只合并完整行的重叠部分，保留附注内部的重复行、空白和原始换行符。
    prior = old.replace('\r\n', '\n') + '\n'
    incoming = notes.replace('\r\n', '\n')
    if incoming + '\n' in prior:
        return header[0] + old
    for boundary in reversed(list(re.finditer(r'\r?\n', notes))):
        prefix = notes[: boundary.start()].replace('\r\n', '\n')
        if prior.endswith(prefix + '\n'):
            return header[0] + old + notes[boundary.start() :]
    return header[0] + old + notes


class DisplayNames:
    """仓库 Windows display Tiny v2 子集，方法描述符使用 obf 命名空间。"""

    def __init__(self, mappings: Path, version: str, jar: str) -> None:
        if not GAME_VERSION.fullmatch(version) or jar not in _NAMESPACE:
            raise ValueError(f'未知 Jar 或版本：{jar} {version}')
        self.version = version
        self.namespace = _NAMESPACE[jar]
        self.path = mappings / version / 'windows/display' / f'{jar}.tiny'
        self.classes: dict[str, str] = {}
        self.methods: dict[tuple[str, str, str], str] = {}
        physical_classes: set[str] = set()
        physical_methods: set[tuple[str, str, str]] = set()
        owner = ''
        with self.path.open(encoding='utf-8-sig') as stream:
            if stream.readline().rstrip('\n') != 'tiny\t2\t0\tobf\tintermediary':
                raise ValueError(f'{self.path}: Tiny 命名空间错误')
            for number, line in enumerate(stream, 2):
                match line.rstrip('\n').split('\t'):
                    case ['c', raw, owner] if raw and owner:
                        if owner in self.classes or raw in physical_classes:
                            raise ValueError(f'{self.path}:{number}: Tiny 类映射重复')
                        self.classes[owner] = raw
                        physical_classes.add(raw)
                    case ['', 'm', desc, name, alias] if owner and name and alias:
                        target = (owner, alias, desc)
                        source = (owner, name, desc)
                        if target in self.methods or source in physical_methods:
                            raise ValueError(f'{self.path}:{number}: Tiny 方法映射重复')
                        self.methods[target] = name
                        physical_methods.add(source)
                    case ['', 'f', _, _, _] if owner:
                        continue
                    case _:
                        raise ValueError(f'{self.path}:{number}: 不支持的 Tiny 行')

    def header(self, key: str, owner: str, method: str, descriptor: str) -> str:
        if not owner.startswith(f'shadow/{self.namespace}/'):
            raise ValueError(f'{key}: 中间名与 Jar 不匹配：{owner}')
        desc = re.sub(
            r'L([^;]+);', lambda m: 'L' + self.classes.get(m[1], m[1]) + ';', descriptor
        )
        raw = self.methods.get((owner, method, desc))
        if not raw or 'Lshadow/' in desc:
            raise ValueError(
                f'{self.path}: {key} 无法反查 {owner}#{method}{descriptor}'
            )
        symbol = owner.removeprefix('shadow/').replace('/', '.')
        original = self.classes[owner].replace('/', '.')
        text = (
            f'版本：{self.version}/v3\n中间名：{symbol}#{method}\n'
            f'原始名：{original}.{raw}'
        )
        if not _HEADER.fullmatch(text):
            raise ValueError(f'{key}: 无法展示 Tiny 名称：{original}.{raw}')
        return text

"""按快照关联设计色名称，保留原版设置。"""

import re

from para_tranz.json_loader.alexson.syntax_tree import String as AlexString
from para_tranz.json_loader.design_colors import (
    PALETTE_OPEN,
    read_palette,
)
from para_tranz.json_loader.design_colors import (
    SETTINGS as PATH,
)
from para_tranz.json_loader.json_file import _make_field_path
from para_tranz.values import has_translation

SWITCHES = ('cjkMode', 'showCNTranslationCredits')


def _rows(stock, entries):
    root, colors = read_palette(stock)
    expected = {
        _make_field_path(PATH + '$.designTypeColors', name) + '#key': name
        for name in colors
    }
    if set(entries) != set(expected):
        raise ValueError('设计色词条清单不匹配')
    aliases = {}
    used = set(colors)
    for key, name in expected.items():
        row = entries[key]
        if row.original != name:
            raise ValueError(f'词条原文不匹配：{key}')
        alias = row.translation
        if has_translation(alias, row.stage) and alias != name:
            if not alias.strip() or alias in used:
                raise ValueError(f'设计色名称冲突：{alias}')
            used.add(alias)
            aliases[name] = alias
    return root, colors, aliases


def render(stock, entries):
    root, colors, aliases = _rows(stock, entries)
    matches = list(PALETTE_OPEN.finditer(stock))
    if len(matches) != 1:
        raise ValueError('设计色写入边界不唯一')
    match = matches[0]
    newline, indent = match['newline'], match['indent'] + '\t'
    added = ''.join(
        f'{indent}{AlexString(alias).to_alexson()}:{colors[name].to_alexson()},{newline}'
        for name, alias in aliases.items()
    )
    result = stock[: match.end()] + added + stock[match.end() :]
    for key in SWITCHES:
        if (
            sum(getattr(node, 'value', None) == key for node in root.children) != 1
            or type(root.to_dict().get(key)) is not bool
        ):
            raise ValueError(f'设置开关无效：{key}')
        pattern = (
            rf'^[ \t]*"{key}"[ \t]*:[ \t]*(?P<flag>true|false)(?=[ \t]*(?:[,#}}]|\r?$))'
        )
        found = list(re.finditer(pattern, result, re.MULTILINE))
        if len(found) != 1:
            raise ValueError(f'设置开关位置不唯一：{key}')
        start, end = found[0].span('flag')
        result = result[:start] + 'true' + result[end:]
    verify(stock, result, entries)
    return result


def verify(stock, localized, entries):
    root, colors, aliases = _rows(stock, entries)
    actual_root, actual = read_palette(localized)
    expected = {name: color.to_array() for name, color in colors.items()}
    expected.update({alias: colors[name].to_array() for name, alias in aliases.items()})
    if {name: color.to_array() for name, color in actual.items()} != expected:
        raise ValueError('设计色名称或颜色与快照不匹配')
    before, after = root.to_dict(), actual_root.to_dict()
    for key in ('designTypeColors', *SWITCHES):
        before.pop(key, None)
        after.pop(key, None)
    if before != after or any(
        actual_root.to_dict().get(key) is not True for key in SWITCHES
    ):
        raise ValueError('设置内容与原版不匹配')

"""Preserve RC9 design palette lookups for localized and upstream names."""

import re
import warnings
from collections.abc import Mapping

from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.json_loader.alexson.syntax_tree import Array, Object
from para_tranz.json_loader.alexson.syntax_tree import String as AlexString
from para_tranz.json_loader.json_file import _ALEXSON_CONFIG

SETTINGS = 'data/config/settings.json'
PALETTE = 'designTypeColors'
PALETTE_OPEN = re.compile(
    rf'^(?P<indent>[ \t]*)"{PALETTE}"[ \t]*:[ \t]*\{{[ \t]*(?P<newline>\r?\n)',
    re.MULTILINE,
)


def read_palette(
    text: str, *, allow_identical_duplicates: bool = False
) -> tuple[Object, dict[str, Array]]:
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        root = AlexsonParser(text.replace('\r\n', '\n'), _ALEXSON_CONFIG).parse()
    obj = root.get_primary_obj()
    colors = obj[PALETTE] if isinstance(obj, Object) else None
    if not isinstance(obj, Object) or not isinstance(colors, Object):
        raise ValueError('未找到设计类型颜色表')
    if (
        sum(
            isinstance(node, AlexString) and node.value == PALETTE
            for node in obj.children
        )
        != 1
    ):
        raise ValueError('设计类型颜色表在顶层重复')
    # The RC8 preprocessing duplicated the English entries. Inspect every actual
    # key/value pair, because Alexson's dictionary retains only the first value.
    keys = [node.value for node in colors.children if isinstance(node, AlexString)]
    swatches = [node for node in colors.children if isinstance(node, Array)]
    entries = {}
    for key, node in zip(keys, swatches, strict=True):
        if len(node.items) != 4 or not all(
            type(channel) in (int, float)
            and channel.is_integer()
            and 0 <= channel <= 255
            for channel in node.to_array()
        ):
            raise ValueError(f'{key}：设计色不是四通道 RGBA 值')
        if key in entries and (
            not allow_identical_duplicates or entries[key].to_array() != node.to_array()
        ):
            raise ValueError(f'{key}：设计类型颜色表包含冲突重复键')
        entries.setdefault(key, node)
    return obj, entries


def add_design_type_aliases(
    source: str, localized: str, target: str, aliases: Mapping[str, str]
) -> str:
    _, old = read_palette(source, allow_identical_duplicates=True)
    _, loc = read_palette(localized)
    target_root, upstream = read_palette(target)
    names = list(upstream)
    if set(aliases) != set(old) or set(aliases) != set(upstream):
        raise ValueError('设计类型颜色表键集有增减，须先核对逐项映射')
    if len(set(aliases.values())) != len(aliases) or any(
        not alias.strip() or alias in upstream for alias in aliases.values()
    ):
        raise ValueError('中文设计类型颜色键为空或发生冲突')
    for key, alias in aliases.items():
        channels = old[key].to_array()
        if (
            alias not in loc
            or key not in loc
            or loc[alias].to_array() != channels
            or loc[key].to_array() != channels
        ):
            raise ValueError(f'{key}：旧版中英文配色无法证实为对应名称')
    matches = list(PALETTE_OPEN.finditer(target))
    if len(matches) != 1:
        raise ValueError('设计色对象没有唯一的写入边界')
    opening = matches[0]
    newline, indent = opening['newline'], opening['indent'] + '\t'
    # Keep aliases first in upstream order so the legacy JSON #key export still
    # associates each translated key by position. Each English entry stays intact.
    insertion = ''.join(
        f'{indent}{AlexString(aliases[key]).to_alexson()}:'
        f'{upstream[key].to_alexson()},{newline}'
        for key in names
    )
    cursor = opening.end()
    result = target[:cursor] + insertion + target[cursor:]
    parsed, colors = read_palette(result)
    expected = {key: node.to_array() for key, node in upstream.items()}
    ordered = {aliases[key]: expected[key] for key in names} | expected
    actual = {key: node.to_array() for key, node in colors.items()}
    if list(actual.items()) != list(ordered.items()) or {
        k: v for k, v in parsed.to_dict().items() if k != PALETTE
    } != {k: v for k, v in target_root.to_dict().items() if k != PALETTE}:
        raise ValueError('设计色回读出现未授权差异')
    return result

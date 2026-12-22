"""读取游戏设置中的设计类型配色。"""

import re
import warnings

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

"""Restore the two RC8 localization switches on a checked RC9 settings overlay."""

import argparse
import json
import re
from pathlib import Path
from tempfile import gettempdir

from .design_type_aliases import PALETTE, SETTINGS, read_palette
from .inventory_unmapped_migration import SWITCHES, settings_changes
from .migrate_data_batch import ReviewRequired, Site, splice


def materialize(old: str, donor: str, stock: str, baseline: str) -> tuple[str, int]:
    """Preserve the existing palette layer and replace only two boolean tokens."""
    if any(
        candidate.status != 'review_manual_setting'
        for candidate, _ in settings_changes(old, donor, stock)
    ):
        raise ReviewRequired('两个开关的旧原译或 RC9 原版值不符合迁移约定')
    upstream, english = read_palette(stock)
    before, palette = read_palette(baseline)
    if any(
        key not in palette or palette[key].to_array() != color.to_array()
        for key, color in english.items()
    ) or len(palette) != 2 * len(english):
        raise ReviewRequired('输入层须先保留英文设计色并迁入中文配色')
    original = upstream.to_dict()
    current = before.to_dict()
    excluded = {PALETTE, *SWITCHES}
    if {k: v for k, v in current.items() if k not in excluded} != {
        k: v for k, v in original.items() if k not in excluded
    }:
        raise ReviewRequired('输入层含其他设置变化；请用已核对的 RC9 数据层')
    vals = tuple(current.get(key) for key in SWITCHES)
    if not (
        all(value is False for value in vals) or all(value is True for value in vals)
    ):
        raise ReviewRequired('两个开关必须同时为布尔类型，且不能部分应用')
    edits = []
    for key, value in zip(SWITCHES, vals, strict=True):
        literal = 'true' if value else 'false'
        pattern = (
            rf'^[ \t]*"{key}"[ \t]*:[ \t]*(?P<flag>{literal})(?=[ \t]*(?:[,#}}]|\r?$))'
        )
        matches = list(re.finditer(pattern, baseline, re.MULTILINE))
        if (
            len(matches) != 1
            or sum(getattr(node, 'value', None) == key for node in before.children) != 1
        ):
            raise ReviewRequired(f'{key}：找不到唯一顶层布尔开关的可编辑区间')
        if value is False:
            start, end = matches[0].span('flag')
            edits.append((Site(start, end, literal), 'true'))
    result = splice(baseline, edits)
    checked, after_palette = read_palette(result)
    if checked.to_dict() != current | dict.fromkeys(SWITCHES, True) or [
        (k, v.to_array()) for k, v in after_palette.items()
    ] != [(k, v.to_array()) for k, v in palette.items()]:
        raise ReviewRequired('复读时发现设置值、配色或键顺序异常')
    return result, len(edits)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'localized', 'rc9', 'baseline', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    args = parser.parse_args()
    roots = [
        getattr(args, name).resolve()
        for name in ('original', 'localized', 'rc9', 'baseline')
    ]
    output = args.output.resolve()
    temp = Path(gettempdir()).resolve()
    repo = Path(__file__).resolve().parents[2]
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(
            output.is_relative_to(root) or root.is_relative_to(output)
            for root in (*roots, repo)
        )
    ):
        parser.error('输出须是仓库和输入目录之外的全新 TEMP 目录')
    result, writes = materialize(
        *((root / SETTINGS).read_bytes().decode('utf-8') for root in roots)
    )
    output.mkdir(parents=True, exist_ok=False)
    out = output / 'overlay' / SETTINGS
    out.parent.mkdir(parents=True, exist_ok=False)
    out.write_bytes(result.encode('utf-8'))
    (output / 'result.json').write_text(
        json.dumps(
            {'path': SETTINGS, 'keys': list(SWITCHES), 'changed': writes}, indent=2
        )
        + '\n',
        encoding='utf-8',
        newline='\n',
    )
    print(f'仅写入 settings.json 的 {writes} 个布尔值，配色层保持原样')


if __name__ == '__main__':
    main()

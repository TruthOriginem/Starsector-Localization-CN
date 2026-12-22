"""RC8 三款字体资源的只读比较。"""

from __future__ import annotations

import json
import re
import struct
import zlib
from pathlib import Path

FONT_NAMES = ('insignia15LTaa', 'insignia21LTaa', 'insignia25LTaa')
# 实际 RC8 图集最大为 2048×2048；留出余量，同时限制解压内存。
MAX_ATLAS_DIMENSION = 8192
MAX_DECOMPRESSED_BYTES = 64 * 1024 * 1024
_FIELD = re.compile(r'(\w+)=("[^"]*"|[^\s]+)')


def _read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise ValueError(f'无法读取文件：{path}') from exc


def _metadata(root: Path, branch: str) -> dict:
    path = root / 'localization_version.json'
    try:

        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError(f'重复的元数据字段：{key}')
                result[key] = value
            return result

        def invalid_constant(value):
            raise ValueError(f'无效的元数据数值：{value}')

        data = json.loads(
            _read(path).decode('utf-8-sig'),
            object_pairs_hook=unique,
            parse_constant=invalid_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'无效的元数据：{path}') from exc
    if (
        not isinstance(data, dict)
        or data.get('branch') != branch
        or data.get('game_version') != '0.98a-RC8'
    ):
        raise ValueError(f'元数据分支或游戏版本错误：{path}')
    return data


def _png(data: bytes, path: Path) -> tuple[int, int]:
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError(f'无效的 PNG 签名：{path}')
    offset = 8
    chunks = []
    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError(f'PNG 数据截断：{path}')
        length = int.from_bytes(data[offset : offset + 4], 'big')
        end = offset + 12 + length
        if end > len(data):
            raise ValueError(f'PNG 数据截断：{path}')
        kind = data[offset + 4 : offset + 8]
        content = data[offset + 8 : end - 4]
        crc = int.from_bytes(data[end - 4 : end], 'big')
        if zlib.crc32(kind + content) != crc:
            raise ValueError(f'PNG 校验失败：{path}')
        chunks.append((kind, content))
        offset = end
        if kind == b'IEND':
            break
    if (
        offset != len(data)
        or len(chunks) < 3
        or chunks[0][0] != b'IHDR'
        or chunks[-1] != (b'IEND', b'')
        or len(chunks[0][1]) != 13
        or sum(kind == b'IHDR' for kind, _ in chunks) != 1
    ):
        raise ValueError(f'PNG 结构错误：{path}')
    width, height, depth, color, compression, filtering, interlace = struct.unpack(
        '>IIBBBBB', chunks[0][1]
    )
    # RC8 字体图集均为非隔行 PNG；支持标准非隔行色彩类型。
    depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if (
        not (0 < width <= MAX_ATLAS_DIMENSION and 0 < height <= MAX_ATLAS_DIMENSION)
        or depth not in depths.get(color, ())
        or (compression, filtering, interlace) != (0, 0, 0)
    ):
        raise ValueError(f'不支持或无效的 PNG 图集：{path}')
    ids = [i for i, (kind, _) in enumerate(chunks) if kind == b'IDAT']
    if not ids or ids != list(range(ids[0], ids[-1] + 1)):
        raise ValueError(f'PNG 图像数据缺失或不连续：{path}')
    if color == 3 and not any(kind == b'PLTE' for kind, _ in chunks[1 : ids[0]]):
        raise ValueError(f'PNG 调色板缺失：{path}')
    row_size = (width * channels[color] * depth + 7) // 8 + 1
    expected = row_size * height
    if expected > MAX_DECOMPRESSED_BYTES:
        raise ValueError(f'PNG 解压尺寸超过上限：{path}')
    try:
        decoder = zlib.decompressobj()
        pixels = decoder.decompress(b''.join(chunks[i][1] for i in ids), expected + 1)
        if (
            len(pixels) != expected
            or not decoder.eof
            or decoder.unused_data
            or decoder.unconsumed_tail
        ):
            raise ValueError(f'PNG 图像数据长度错误：{path}')
    except zlib.error as exc:
        raise ValueError(f'PNG 图像数据损坏：{path}') from exc
    if any(pixels[i] > 4 for i in range(0, expected, row_size)):
        raise ValueError(f'PNG 行过滤类型错误：{path}')
    return width, height


def glyph_sizes(
    data: bytes, path: Path, png_size: tuple[int, int], page_name: str
) -> dict[int, tuple[int, int]]:
    """校验单页 BMFont 描述，返回码点到裁框尺寸的映射。"""
    try:
        lines = data.decode('utf-8-sig').splitlines()
    except UnicodeError as exc:
        raise ValueError(f'字体描述编码错误：{path}') from exc
    records = {}
    for line in lines:
        if not line.strip():
            continue
        kind, _, rest = line.strip().partition(' ')
        if kind not in ('common', 'page', 'chars', 'char'):
            continue
        fields = {}
        for match in _FIELD.finditer(rest):
            key, value = match.groups()
            if key in fields:
                raise ValueError(f'字体字段重复：{path} {key}')
            fields[key] = value[1:-1] if value.startswith('"') else value
        records.setdefault(kind, []).append(fields)

    def number(record, key):
        try:
            value = record[key]
            if not re.fullmatch(r'\d+', value):
                raise ValueError
            return int(value)
        except (KeyError, ValueError) as exc:
            raise ValueError(f'字体字段无效：{path} {key}') from exc

    if any(len(records.get(kind, [])) != 1 for kind in ('common', 'page', 'chars')):
        raise ValueError(f'字体声明缺失或重复：{path}')
    common, page, chars = (records[kind][0] for kind in ('common', 'page', 'chars'))
    if (
        number(common, 'pages') != 1
        or number(page, 'id') != 0
        or page.get('file') != page_name
        or (number(common, 'scaleW'), number(common, 'scaleH')) != png_size
    ):
        raise ValueError(f'字体图集尺寸或页面不匹配：{path}')
    glyphs = records.get('char', [])
    if number(chars, 'count') != len(glyphs) or not glyphs:
        raise ValueError(f'字体字形数量不匹配：{path}')
    sizes = {}
    for glyph in glyphs:
        ident, x, y, width, height, page_id = (
            number(glyph, key) for key in ('id', 'x', 'y', 'width', 'height', 'page')
        )
        if (
            ident in sizes
            or ident > 0x10FFFF
            or page_id != 0
            or x + width > png_size[0]
            or y + height > png_size[1]
        ):
            raise ValueError(f'字体字形重复、页面错误或超出图集：{path} id={ident}')
        sizes[ident] = (width, height)
    return sizes


def compare_fonts(default: Path, other: Path, profile: str) -> dict:
    """检查三组字体和元数据，返回可 JSON 序列化的报告；失败抛出 ValueError。"""
    if profile not in ('simsong', 'zongyi'):
        raise ValueError(f'未知字体类型：{profile}')
    default, other = Path(default), Path(other)
    left_meta = _metadata(default, 'master')
    right_meta = _metadata(other, f'font-{profile}')
    left = json.dumps(
        {k: v for k, v in left_meta.items() if k != 'branch'},
        sort_keys=True,
        ensure_ascii=False,
    )
    right = json.dumps(
        {k: v for k, v in right_meta.items() if k != 'branch'},
        sort_keys=True,
        ensure_ascii=False,
    )
    if left != right:
        raise ValueError('字体版本元数据不一致')
    report = {'profile': profile, 'game_version': '0.98a-RC8', 'fonts': {}}
    for name in FONT_NAMES:
        results = []
        contents = []
        for root in (default, other):
            folder = root / 'graphics' / 'fonts'
            fnt_path, png_path = folder / f'{name}.fnt', folder / f'{name}_0.png'
            fnt, png = _read(fnt_path), _read(png_path)
            size = _png(png, png_path)
            glyphs = glyph_sizes(fnt, fnt_path, size, png_path.name)
            results.append({'width': size[0], 'height': size[1], 'glyphs': len(glyphs)})
            contents.append((fnt, png))
        if any(a == b for a, b in zip(*contents)):
            raise ValueError(f'字体差异文件未覆盖：{name}')
        report['fonts'][name] = {'default': results[0], 'other': results[1]}
    return report

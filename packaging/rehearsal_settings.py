"""Conservative Windows settings inspection for packaging and offline rehearsal."""

import re

_PALETTE = frozenset(
    (
        '普通',
        '低端技术',
        '中线技术',
        '高新技术',
        '余辉',
        '开拓者',
        '海盗',
        '速子科技',
        '霸主',
        '第十四战斗群',
        '卢德左径',
        '卢德教会',
        '英仙座联盟',
        '狮心卫队',
        '未知',
        '人之领管制科技',
        '轨道工厂制造公司',
        '艾克索达因生物科技',
        'Ko 联合实业',
        '波江座-乌托邦地貌改造集团',
        '姆巴耶-果戈尔',
        '比莱空间集团',
        '威胁',
        '渊幕原种',
    )
)
_SWITCHES = ('cjkMode', 'showCNTranslationCredits')
_KEY = re.compile(r'^([ \t]*)"([^"\\]+)"[ \t]*:[ \t]*(.*)$')
_COLOR = re.compile(
    r'^\[[ \t]*([0-9]+)[ \t]*,[ \t]*([0-9]+)[ \t]*,'
    r'[ \t]*([0-9]+)[ \t]*,[ \t]*([0-9]+)[ \t]*\][ \t]*,[ \t]*(?:#.*)?$'
)


def _lines(data):
    if not isinstance(data, bytes):
        raise ValueError('settings must be bytes')
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        raise ValueError('settings must be UTF-8') from exc
    if any(ord(ch) < 32 and ch not in '\t\r\n' for ch in text) or any(
        ch in text for ch in '\v\f\x85\u2028\u2029'
    ):
        raise ValueError('unsupported control or line separator')
    bom = data.startswith(b'\xef\xbb\xbf')
    if '\r' in text.replace('\r\n', '') or (
        '\r\n' in text and '\n' in text.replace('\r\n', '')
    ):
        raise ValueError('unsupported line endings')
    newline = '\r\n' if '\r\n' in text else '\n'
    return text.splitlines(keepends=True), newline, bom


def _structure(line, stack):
    """Track delimiters outside double-quoted strings and # comments."""
    quoted = escaped = False
    root_colons = 0
    allowed_root_colons = 1 if stack == ['{'] else 0
    for ch in line:
        if quoted:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '#':
            break
        elif ch == '"':
            quoted = True
        elif ch == ':' and stack == ['{']:
            root_colons += 1
            if root_colons > allowed_root_colons:
                raise ValueError('multiple root entries on one line')
        elif ch in '{[':
            stack.append(ch)
        elif ch in '}]':
            if not stack or stack.pop() != ('{' if ch == '}' else '['):
                raise ValueError('unbalanced settings')
    if quoted:
        raise ValueError('multiline or unterminated string')


def _inspect(data):
    lines, newline, bom = _lines(data)
    stack = []
    switches = {}
    colors = {}
    block = None
    block_end = None
    root_seen = False
    for index, raw in enumerate(lines):
        line = raw.rstrip('\r\n')
        stripped = line.strip()
        if not stack and stripped and not stripped.startswith('#'):
            if root_seen or stripped != '{':
                raise ValueError('unsupported root object')
            root_seen = True
        before = tuple(stack)
        match = _KEY.match(line)
        if before == ('{',) and stripped and not stripped.startswith('#'):
            if stripped.startswith('}'):
                if not re.fullmatch(r'\}[ \t]*(?:#.*)?', stripped):
                    raise ValueError('unsupported root ending')
            elif not match:
                raise ValueError('unsupported root entry')
        if before == ('{',) and match:
            key, value = match.group(2), match.group(3)
            if key in _SWITCHES:
                if key in switches or not re.fullmatch(
                    r'(?:true|false)[ \t]*,[ \t]*(?:#.*)?', value
                ):
                    raise ValueError('ambiguous or invalid switch: ' + key)
                switches[key] = (index, match.start(3), value.startswith('true'))
            elif key == 'designTypeColors':
                if block is not None or not re.fullmatch(r'\{[ \t]*(?:#.*)?', value):
                    raise ValueError('ambiguous or invalid designTypeColors')
                if not raw.endswith(newline):
                    raise ValueError('palette header has no newline')
                block = index
        elif block is not None and block_end is None and before == ('{', '{'):
            if stripped.startswith('}'):
                if not re.fullmatch(r'\}[ \t]*,[ \t]*(?:#.*)?', stripped):
                    raise ValueError('unsupported palette ending')
                block_end = index
            elif stripped and not stripped.startswith('#'):
                if not match:
                    raise ValueError('unsupported palette entry')
                key, value = match.group(2), match.group(3)
                color = _COLOR.fullmatch(value)
                if (
                    key in colors
                    or not color
                    or any(int(n) > 255 for n in color.groups())
                ):
                    raise ValueError('ambiguous or invalid palette entry: ' + key)
                colors[key] = (match.group(1), value)
        _structure(line, stack)
    if (
        stack
        or not root_seen
        or set(switches) != set(_SWITCHES)
        or block is None
        or block_end is None
    ):
        raise ValueError('incomplete settings')
    return lines, newline, bom, switches, colors, block


def design_type_lines(translated: bytes) -> list[str]:
    """Extract only validated Chinese palette entries, never a lookalike in a comment."""
    _, _, _, _, colors, _ = _inspect(translated)
    return [
        f'{indent}"{name}":{value.rstrip()}'
        for name, (indent, value) in colors.items()
        if not name.isascii()
    ]


def patch_settings(player: bytes, translated: bytes) -> bytes:
    """Return patched UTF-8 bytes; reject unsupported or ambiguous input."""
    lines, newline, bom, switches, colors, block = _inspect(player)
    _, _, _, _, source_colors, _ = _inspect(translated)
    source_names = {name for name in source_colors if not name.isascii()}
    if source_names != _PALETTE:
        raise ValueError(
            'translated palette does not contain the expected 24 Chinese colors'
        )
    if not colors:
        raise ValueError('player palette is empty')
    indents = {indent for indent, _ in colors.values()}
    if len(indents) != 1:
        raise ValueError('ambiguous palette indentation')
    indent = indents.pop()
    if not indent:
        raise ValueError('unsupported palette indentation')
    for index, offset, enabled in switches.values():
        if not enabled:
            lines[index] = lines[index][:offset] + 'true' + lines[index][offset + 5 :]
    missing = [
        name for name in source_colors if name in _PALETTE and name not in colors
    ]
    additions = []
    for name in missing:
        value = source_colors[name][1].split('#', 1)[0].rstrip()
        additions.append(f'{indent}"{name}":{value}{newline}')
    lines[block + 1 : block + 1] = additions
    return (b'\xef\xbb\xbf' if bom else b'') + ''.join(lines).encode('utf-8')

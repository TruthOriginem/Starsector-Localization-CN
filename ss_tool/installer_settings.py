"""校验安装器所需的设置结构和颜色片段。"""

import re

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
    if '\r' in text.replace('\r\n', '') or (
        '\r\n' in text and '\n' in text.replace('\r\n', '')
    ):
        raise ValueError('unsupported line endings')
    newline = '\r\n' if '\r\n' in text else '\n'
    return text.splitlines(keepends=True), newline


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
    lines, newline = _lines(data)
    stack = []
    switches = set()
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
                switches.add(key)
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
    return colors


def design_type_lines(translated: bytes) -> list[str]:
    """只提取校验过的中文配色，忽略注释和嵌套同名键。"""
    colors = _inspect(translated)
    return [
        f'{indent}"{name}":{value.rstrip()}'
        for name, (indent, value) in colors.items()
        if not name.isascii()
    ]

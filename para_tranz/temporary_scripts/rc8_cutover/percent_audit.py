"""Offline percent diagnostics; classifications never authorize snapshot writes.

Tokens are verbatim percent-bearing fragments in reading order. The writer's
simple placeholder and display regexes define recognized syntax; all other
percent signs are preserved as individual suspicious tokens. Classification is
per string pair and cannot establish a call site's runtime formatting behavior.
Flags separately report writer checks and differences hidden by control markers.
"""

import re

from para_tranz.temporary_scripts import legacy_v3_snapshot as snapshot

_UNSUPPORTED_FORMAT = re.compile(r'%[0-9$+.#,\-(<]*[a-zA-Z]')


def _scan(text: str) -> tuple[list[str], list[str]]:
    display = {m.end() - 1: m for m in snapshot._DISPLAY_PERCENT.finditer(text)}
    tokens: list[str] = []
    types: list[str] = []
    pos = 0
    while pos < len(text):
        char = text[pos]
        if char not in '%％':
            pos += 1
            continue
        if char == '%':
            placeholder = snapshot._PERCENT.match(text, pos)
            if placeholder:
                tokens.append(placeholder.group())
                types.append('placeholder')
                pos = placeholder.end()
                continue
            match = display.get(pos)
            if match:
                tokens.append(match.group())
                types.append('literal' if match.group(1) is not None else 'suffix')
                pos += 1
                continue
        unsupported = _UNSUPPORTED_FORMAT.match(text, pos) if char == '%' else None
        tokens.append(unsupported.group() if unsupported else char)
        types.append('unsupported')
        pos = unsupported.end() if unsupported else pos + 1
    return tokens, types


def classify_percent(original: str, translation: str) -> dict:
    """Describe percent syntax and writer guard results, without approving writes."""
    source, source_types = _scan(original)
    target, target_types = _scan(translation)
    result = {
        'kind': 'none',
        'source_tokens': source,
        'target_tokens': target,
        'flags': [],
    }
    if not source and not target:
        return result
    flags: list[str] = result['flags']

    def flag(name: str) -> None:
        if name not in flags:
            flags.append(name)

    for text, label, types in (
        (original, 'source', source_types),
        (translation, 'target', target_types),
    ):
        try:
            snapshot._validate_controls('audit', text, label)
        except ValueError:
            flag(f'{label}_control_marker')
        if 'unsupported' in types:
            flag(f'{label}_unsupported_percent')

    try:
        snapshot._validate_write('audit', original, translation)
    except ValueError as exc:
        reason = str(exc).split(': ', 1)[-1]
        flag('default_guard_' + reason.replace(' ', '_'))
    else:
        flag('default_guard_pass')

    source_placeholders = [
        t for t, typ in zip(source, source_types, strict=True) if typ == 'placeholder'
    ]
    target_placeholders = [
        t for t, typ in zip(target, target_types, strict=True) if typ == 'placeholder'
    ]
    if source_placeholders != target_placeholders:
        if 'unsupported' in source_types or 'unsupported' in target_types:
            flag('ambiguous_placeholder_boundary')
        else:
            flag('placeholder_mismatch')

    source_unsupported = [
        t for t, typ in zip(source, source_types, strict=True) if typ == 'unsupported'
    ]
    target_unsupported = [
        t for t, typ in zip(target, target_types, strict=True) if typ == 'unsupported'
    ]
    if source_unsupported != target_unsupported:
        flag('unsupported_tokens_mismatch')

    source_display_tokens = [
        t
        for t, typ in zip(source, source_types, strict=True)
        if typ in {'literal', 'suffix'}
    ]
    target_display_tokens = [
        t
        for t, typ in zip(target, target_types, strict=True)
        if typ in {'literal', 'suffix'}
    ]
    if source_display_tokens != target_display_tokens:
        flag('display_tokens_mismatch')
    if (source_display_tokens or target_display_tokens) and original.count(
        '*'
    ) != translation.count('*'):
        flag('display_footnote_mismatch')

    try:
        source_display = snapshot._display_percents('audit', original, 'original')
        target_display = snapshot._display_percents('audit', translation, 'translation')
    except ValueError:
        flag('display_check_unavailable')
    else:
        if source_display != target_display:
            flag('display_percent_mismatch')
        elif original.count('*') != translation.count('*'):
            flag('display_footnote_mismatch')
        else:
            flag('display_check_pass')

    kinds = set(source_types + target_types)
    if 'unsupported' in kinds:
        result['kind'] = 'suspicious'
    elif len(kinds) > 1:
        result['kind'] = 'mixed'
    elif kinds == {'placeholder'}:
        result['kind'] = (
            'placeholder_match' if source == target else 'placeholder_mismatch'
        )
    elif kinds == {'literal'}:
        result['kind'] = (
            'literal_percent' if source == target else 'literal_percent_mismatch'
        )
    else:
        result['kind'] = (
            'runtime_suffix' if source == target else 'runtime_suffix_mismatch'
        )
    return result

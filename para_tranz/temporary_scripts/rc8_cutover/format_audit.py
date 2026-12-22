"""Secondary diagnostics for rejected writes. Never normalize the source or draft."""

import re

from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot

from .percent_audit import classify_percent

_VARIABLE = re.compile(r'\$[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)*')
_HIGHLIGHT = re.compile(r'</?highlight>')
_PAIR = re.compile(r'\{([^{}]*)\}')


def brace_shape(text: str) -> str:
    """Describe a literal, not a whole message assembled across several loads."""
    if not ('{' in text or '}' in text):
        return 'none'
    if '{{' in text or '}}' in text:
        return 'doubled_or_nested'
    remainder = _PAIR.sub('', text)
    left, right = '{' in remainder, '}' in remainder
    if left and right:
        return 'both_unpaired'
    if left or right:
        return 'open_fragment' if left else 'close_fragment'
    parts = _PAIR.findall(text)
    if not all(parts):
        return 'empty_pair'
    if all(v3_snapshot._PERCENT.fullmatch(p) for p in parts):
        return 'wrapped_placeholders'
    return 'marked_text'


def _queue(source: str, target: str, percent: dict, shape: str) -> str:
    # Richer syntax must not be labelled as a lost argument by the simple scanner.
    kind = percent['kind']
    if kind == 'suspicious':
        return 'percent_syntax'
    if 'placeholder_mismatch' in percent['flags']:
        return 'argument_change'
    if 'display_footnote_mismatch' in percent['flags']:
        return 'footnote_change'
    if 'display_tokens_mismatch' in percent['flags']:
        return 'percent_change'
    if 'display_check_pass' in percent['flags']:
        return 'percent_display_candidate'
    if _VARIABLE.search(source) or _VARIABLE.search(target):
        return 'variables'
    if _HIGHLIGHT.search(source) or _HIGHLIGHT.search(target):
        return 'highlight_tags'
    if shape in {'wrapped_placeholders', 'marked_text'}:
        return shape
    if shape == 'doubled_or_nested':
        return 'double_brace_markup'
    if shape != 'none' or brace_shape(source) != 'none':
        return 'brace_structure'
    if any(
        match[0].startswith(('<', '['))
        for text in (source, target)
        for match in v3_snapshot._MARKUP.finditer(text)
    ):
        return 'ui_or_markup'
    return 'other_control'


def diagnose(row: dict, resolved: dict) -> dict:
    """Attach a single review queue and independent evidence to one blocked key."""
    source, target = row['original'], row['translation']
    percent = classify_percent(source, target)
    shape = brace_shape(target)
    (load,) = resolved['loads']
    result = dict(
        queue=_queue(source, target, percent, shape),
        owner=resolved['class'].removesuffix('.class'),
        method=load['method'],
        descriptor=load['descriptor'],
        ldc=load['instruction'],
        sourceBraces=brace_shape(source),
        targetBraces=shape,
    )
    if percent['kind'] != 'none':
        result['percent'] = percent
    for name, pattern in (('variables', _VARIABLE), ('highlightTags', _HIGHLIGHT)):
        old, new = pattern.findall(source), pattern.findall(target)
        if old or new:
            result[name] = dict(source=old, target=new, sameSequence=old == new)
    return result

"""Local use evidence for original-percent rejections, never a display allowlist."""

import re

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require
from para_tranz.temporary_scripts.legacy_v3_snapshot import _DISPLAY_PERCENT

_HEADER = 'key\tldc\tprefix'
_PREFIXES = {
    'int_append',
    'int_constructor',
    'object_constructor',
    'string_append',
    'unproven',
}
_REJECTION = 'default_guard_unsupported_percent_sequence_in_original'
_FORMAT = (
    'java/lang/String#format#(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;'
)
_APPEND = 'java/lang/StringBuilder#append#(Ljava/lang/String;)Ljava/lang/StringBuilder;'


def rejected(site: dict) -> bool:
    return _REJECTION in site.get('percent', {}).get('flags', ())


def classify(site: dict, graph: dict) -> dict:
    """Distinguish source spelling from the method-local uses of the shadow text."""
    percent = site['percent']
    tokens = percent['source_tokens']
    direct = [
        (use, operand, consumer, via, merged)
        for (start, use, operand), (consumer, via, merged) in graph.items()
        if start == site['ldc']
    ]
    unsupported = 'source_unsupported_percent' in percent['flags']
    display = (
        not unsupported
        and tokens
        and all(_DISPLAY_PERCENT.fullmatch(t) for t in tokens)
    )
    if display and '%' not in tokens:
        return {'kind': 'fixed'}
    suffix = display and tokens[0] == '%' and '%' not in tokens[1:]
    if len(direct) == 1:
        call, operand, consumer, via, merged = direct[0]
        if not merged and operand == 1 and consumer == _APPEND and via is not None:
            if suffix and via < site['ldc'] and call == site['ldc'] + 1:
                return {'kind': 'suffix', 'call': call, 'builder': via}
            if (
                unsupported
                and tokens == ['%s']
                and 'ambiguous_placeholder_boundary' in percent['flags']
            ):
                return {'kind': 'ambiguous_append', 'call': call}
        if (
            unsupported
            and tokens == percent['target_tokens']
            and len(tokens) == 1
            and re.fullmatch(r'%[1-9][0-9]*[sd]', tokens[0])
            and operand == 0
            and consumer == _FORMAT
            and via == call
            and not merged
        ):
            return {'kind': 'width_format', 'call': call}
    return {'kind': 'unproven_suffix' if suffix else 'unclassified'}


def read_prefixes(text: str, suffixes: dict[str, dict]) -> dict[str, str]:
    lines = iter(text.splitlines())
    require(next(lines, None) == _HEADER, 'Missing percent prefix header')
    result = {}
    for line in lines:
        key, ldc, prefix = line.split('\t')
        require(
            key in suffixes
            and key not in result
            and ldc == str(suffixes[key]['ldc'])
            and prefix in _PREFIXES,
            f'Invalid percent prefix: {key}',
        )
        result[key] = prefix
    require(result.keys() == suffixes.keys(), 'Missing percent prefix evidence')
    return result

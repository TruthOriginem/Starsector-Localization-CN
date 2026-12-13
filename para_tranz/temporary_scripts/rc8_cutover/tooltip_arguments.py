"""Narrow read-only diagnostics for plain RC8 TooltipMakerAPI format arguments."""

import base64

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

_HEADER = 'key\tldc\tcall\tcolors\tstatus\tarray\tlength\tstores\tformat'
_SIGNATURES = {
    'com/fs/starfarer/api/ui/TooltipMakerAPI#addPara#(Ljava/lang/String;F'
    + 'Ljava/awt/Color;' * colors
    + '[Ljava/lang/String;)Lcom/fs/starfarer/api/ui/LabelAPI;': colors
    for colors in (1, 2)
}
_UNPROVEN = {'indirect_template', 'indirect_array', 'unknown_length', 'unproven_stores'}
_SAMPLES = {
    'unsupported_format',
    'collision',
    'format_error',
    'empty_array',
    'unused_argument',
    'literal_highlight_candidate',
    'reordered_or_repeated',
    'unwrapped',
    'wrapped_in_order',
}


def select(
    reviews: dict[str, dict], uses: dict[str, dict]
) -> dict[str, tuple[int, int, int]]:
    targets = {}
    for key, site in reviews.items():
        evidence = uses[key]
        if (
            site.get('queue') != 'wrapped_placeholders'
            or evidence['flags']
            or evidence.get('sharedOperandWith')
            or len(evidence['terminals']) != 1
        ):
            continue
        (end,) = evidence['terminals']
        colors = _SIGNATURES.get(end['consumer'])
        if end['operand'] == 1 and colors:
            targets[key] = site['ldc'], end['instruction'], colors
    return targets


def _natural(token: str) -> int:
    require(
        token.isascii() and token.isdecimal() and token == str(int(token)),
        'Invalid tooltip index',
    )
    return int(token)


def parse_arguments(
    text: str, targets: dict[str, tuple[int, int, int]]
) -> dict[str, dict]:
    lines = iter(text.splitlines())
    require(next(lines, None) == _HEADER, 'Missing tooltip evidence header')
    result = {}
    for line in lines:
        key, ldc, call, colors, status, start, length, stores, sample = line.split('\t')
        expected = _natural(ldc), _natural(call), _natural(colors)
        require(
            key not in result and targets.get(key) == expected,
            f'Unexpected tooltip site: {key}',
        )
        info: dict = dict(call=expected[1], colors=expected[2], status=status)
        if status == 'inline':
            array, count = _natural(start), _natural(length)
            indexes = [_natural(i) for i in stores.split(',')] if stores else []
            sample, separator, payload = sample.partition(':')
            if sample == 'literal_highlight_candidate':
                position, payload = payload.split(':')
                ordinal = _natural(position)
                word = base64.b64decode(payload, validate=True).decode('utf-8')
                require(
                    bool(word.strip())
                    and len(indexes) >= 2
                    and indexes[-2] + 2 < ordinal < indexes[-1],
                    f'Invalid tooltip literal: {key}',
                )
                info.update(literal=word, literalLdc=ordinal)
            else:
                require(not separator, f'Unexpected tooltip literal: {key}')
            require(
                expected[0] < array < expected[1]
                and count == len(indexes)
                and all(i - prev >= 4 for prev, i in zip([array, *indexes], indexes))
                and (indexes[-1] if indexes else array) + 1 == expected[1]
                and sample in _SAMPLES
                and (
                    count > 0
                    or sample in {'empty_array', 'format_error', 'unsupported_format'}
                )
                and (count == 0 or sample != 'empty_array')
                and (count >= 2 or sample != 'literal_highlight_candidate'),
                f'Invalid inline tooltip evidence: {key}',
            )
            info.update(array=array, length=count, stores=indexes, sample=sample)
        else:
            require(
                status in _UNPROVEN and not any((start, length, stores, sample)),
                f'Unexpected tooltip evidence: {key}',
            )
        result[key] = info
    require(result.keys() == targets.keys(), 'Missing tooltip evidence')
    return result

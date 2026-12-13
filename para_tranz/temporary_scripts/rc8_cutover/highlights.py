"""Compare synthetic tooltip ranges with the RC8 stock and patched matchers only."""

import base64
import os
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

_MAIN = 'org.fossic.starsector.preprocessing.Rc8HighlightProbe'
# Values representative of the six unwrapped and two fixed-word calls. They
# exercise signs and numeric prefixes, not runtime calculations or game state.
_EXAMPLES = {
    'starfarer.api.jar#001189': ['-1', '-3', '365'],
    'starfarer.api.jar#001190': ['+3', '+10', '365'],
    'starfarer.api.jar#001191': ['+5%', '+25%', '365'],
    'starfarer.api.jar#006168': ['25%', '25'],
    'starfarer.api.jar#006328': ['10%', '5'],
    'starfarer.api.jar#006354': ['50%', '100'],
    'starfarer.api.jar#003464': ['将生产能力降低', '4'],
    'starfarer.api.jar#006946': ['20', '40'],
}
_FIXED_KEYS = {
    'starfarer.api.jar#003464': 'starfarer.api.jar#003466',
    'starfarer.api.jar#006946': 'starfarer.api.jar#006947',
}


def _check_literal(key: str, info: dict, resolved: dict) -> None:
    donor = _FIXED_KEYS.get(key)
    require(bool(donor) == ('literal' in info), f'Unexpected fixed highlight: {key}')
    if not donor:
        return
    source, target = resolved[donor], resolved[key]
    (word,) = source['loads']
    (body,) = target['loads']
    require(
        info['length'] == 3
        and source['translation'] == info['literal']
        and source['class'] == target['class']
        and word['method'] == body['method']
        and word['descriptor'] == body['descriptor']
        and word['instruction'] == info['literalLdc'],
        f'Wrong RC8 fixed highlight source: {key}',
    )


def _units(text: str) -> int:
    return len(text.encode('utf-16-le')) // 2


def _expected(template: str, substitutions: list[str], literal: str) -> tuple[str, str]:
    """Mark the holes themselves, never the first occurrence of a sampled value."""
    parts = template.split('%s')
    require(
        len(parts) == len(substitutions) + 1 and not any('%' in p for p in parts),
        'Expected plain sequential %s substitutions',
    )
    text = parts[0]
    mask = '.' * _units(text)
    slot = 0
    for value, tail in zip(substitutions, parts[1:], strict=True):
        text += value + tail
        mask += str(slot) * _units(value) + '.' * _units(tail)
        # The matcher skips empty values without advancing the color index.
        slot += bool(value)
    if literal:
        require(
            text.count(literal) == 1 and f' {literal} ' in parts[-1],
            'Ambiguous or misplaced fixed highlight',
        )
        start = _units(text[: text.index(literal)])
        end = start + _units(literal)
        mask = mask[:start] + str(slot) * (end - start) + mask[end:]
    return text, mask


def _cases(key: str, template: str, info: dict):
    literal = info.get('literal', '')
    count = info['length'] - bool(literal)
    require(
        info['status'] == 'inline'
        and 1 <= count <= info['length'] <= 5
        and info['sample']
        in {'wrapped_in_order', 'unwrapped', 'literal_highlight_candidate'}
        and (info['sample'] == 'literal_highlight_candidate') == bool(literal),
        'Unproven RC8 tooltip arguments',
    )
    distinct = [f'样本{i}星' for i in range(count)]
    if key in _EXAMPLES:
        yield 'example', template, _EXAMPLES[key]
    yield 'distinct', template, distinct
    yield 'empty_first', template, ['', *distinct[1:]]
    if count > 1:
        yield 'equal', template, ['10'] * count
        yield 'nested', template, ['1' + '0' * i for i in range(count)]
    # Counterfactuals only: neither form is a candidate translation.
    yield 'removed', template.replace('{%s}', '%s'), distinct
    yield 'spaces', template.replace('{%s}', ' %s '), distinct


def invoke(cp: str, core: Path, request: Path, mode: str, font: Path | None = None):
    common = (
        core if mode == 'shadow' else PROJECT_DIRECTORY / 'game data'
    ) / 'fs.common_obf.jar'
    paths = [
        *(Path(p) for p in cp.split(os.pathsep)),
        common,
        *(core / s for s in ('lwjgl.jar', 'lwjgl_util.jar', 'log4j-1.2.9.jar')),
    ]
    classpath = os.pathsep.join(str(p.resolve(strict=True)) for p in paths)
    # Dotted RC8 member names fail the stock JDK verifier. Only this opt-in
    # child loads the game renderer. No launcher settings or Jar writes.
    run = subprocess.run(
        [
            'java',
            '-Xverify:none',
            '-Dfile.encoding=UTF-8',
            f'-Duser.home={request.parent}',
            f'-Djava.io.tmpdir={request.parent}',
            '-cp',
            classpath,
            _MAIN,
            str(common.resolve(strict=True)),
            mode,
            str(request),
            *([str(font)] if font else []),
        ],
        cwd=request.parent,
        check=True,
        stdout=subprocess.PIPE,
        timeout=120,
    )
    lines = iter(run.stdout.decode('utf-8').splitlines())
    header = 'RC8\t' + mode + ('\tlayout' if font else '')
    require(next(lines, '') == header, 'Missing RC8 renderer controls')
    return lines


def _run(cp: str, core: Path, request: Path, mode: str) -> dict[tuple[str, str], str]:
    masks = {}
    for line in invoke(cp, core, request, mode):
        key, case, mask = line.split('\t')
        require((key, case) not in masks, f'Duplicate highlight: {key} {case}')
        masks[key, case] = mask
    return masks


def samples(request: Path, targets: dict, resolved: dict, *, layout: bool = False):
    expected = {}
    with request.open('w', encoding='utf-8', newline='\n') as out:
        for key, info in sorted(targets.items()):
            _check_literal(key, info, resolved)
            literal = info.get('literal', '')
            body = resolved[key]['translation']
            cases = list(_cases(key, body, info))
            if layout:
                count = info['length'] - bool(literal)
                cases = [c for c in cases if c[0] in {'distinct', 'spaces', 'example'}]
                cases.append(('phrase', body, [f'New 星系{i}' for i in range(count)]))
            for case, template, values in cases:
                text, mask = _expected(template, values, literal)
                expected[key, case] = (text, mask)
                fields = [template, text, *values]
                if literal:
                    fields.append(literal)
                encoded = [base64.b64encode(v.encode()).decode('ascii') for v in fields]
                out.write('\t'.join([key, case, *encoded]) + '\n')
    return expected


def classify(actual: str, wanted: str) -> str:
    if actual == wanted:
        return 'exact'
    if all(a == '.' or a == b for a, b in zip(actual, wanted, strict=True)):
        return 'missing'
    return 'misplaced_or_wrong_slot'


def probe(cp: str, shadow: Path, work: Path, reviews: dict, resolved: dict) -> dict:
    targets = {
        key: site['uses']['tooltipArguments']
        for key, site in reviews.items()
        if 'tooltipArguments' in site['uses']
    }
    require(bool(targets), 'No RC8 tooltip sites')
    request = work / 'highlight-samples.tsv'
    expected = samples(request, targets, resolved)
    core = shadow / 'game-rc8/starsector-core'
    observed = _run(cp, core, request, 'stock')
    require(observed.keys() == expected.keys(), 'Incomplete RC8 highlight evidence')
    require(observed == _run(cp, core, request, 'shadow'), 'RC8 renderer disagreement')
    totals: dict[str, Counter] = defaultdict(Counter)
    results: dict[str, dict] = defaultdict(dict)
    for (key, case), (_, wanted) in expected.items():
        actual = observed[key, case]
        require(
            len(actual) == len(wanted) and set(actual) <= set('.01234'),
            f'Invalid RC8 highlight mask: {key} {case}',
        )
        status = classify(actual, wanted)
        totals[case][status] += 1
        results[key][case] = status
    for key, info in targets.items():
        if key in _FIXED_KEYS:
            info['literalKey'] = _FIXED_KEYS[key]
        info['highlights'] = results[key]
    return dict(matchedRenderers=['stock', 'shadow'], cases=dict(totals))

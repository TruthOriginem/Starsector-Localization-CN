"""Compare wrapped RC8 tooltip text and native highlight slots, without drawing."""

import base64
import math
from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

from . import highlights

_WIDTHS = (200, 300, 400)


def _project(text: str, mask: str) -> tuple[str, str]:
    """Retain ordered non-space UTF-16 units; wrapping can insert LF and drop spaces."""
    units = text.encode('utf-16-le')
    require(
        len(mask) * 2 == len(units) and set(mask) <= set('.01234'),
        'Invalid layout mask',
    )
    visible = ''.join(
        slot
        for i, slot in enumerate(mask)
        if units[i * 2 : i * 2 + 2] not in (b' \0', b'\n\0')
    )
    return text.replace(' ', '').replace('\n', ''), visible


def _breaks(wrapped: str) -> list[int]:
    # Compare boundaries after removing zero-width delimiters and ordinary spaces.
    positions = []
    offset = 0
    for line in wrapped.split('\n')[:-1]:
        offset += highlights._units(line.translate(str.maketrans('', '', ' {}')))
        positions.append(offset)
    return positions


def _gaps(text: str) -> Counter[int]:
    """RC8 searches with LF replaced by one space, even after an existing space."""
    gaps: Counter[int] = Counter()
    offset = 0
    for char in text:
        if char in ' \n':
            gaps[offset] += 1
        else:
            offset += highlights._units(char)
    return gaps


def _split_slots(original: str, wrapped: str, wanted: str) -> set[str]:
    """Which arguments gained whitespace between two of their non-space units?"""
    return {
        wanted[i]
        for i in _gaps(wrapped) - _gaps(original)
        if 0 < i < len(wanted) and wanted[i] == wanted[i - 1] != '.'
    }


def _read(lines, expected: dict) -> dict:
    records = {}
    for line in lines:
        key, case, width, text, mask, maximum, missing, outcome, trial = line.split(
            '\t'
        )
        index = key, case, int(width)
        require(index not in records, f'Duplicate layout sample: {index}')
        wrapped = base64.b64decode(text, validate=True).decode()
        absent = base64.b64decode(missing, validate=True).decode()
        size = float(maximum)
        require(math.isfinite(size) and size > 0, f'Invalid measured width: {index}')
        require(set(absent) <= set(wrapped), f'Unexpected missing glyph: {index}')
        records[index] = wrapped, mask, size, absent, outcome, trial
    require(
        records.keys() == {(k, c, w) for k, c in expected for w in _WIDTHS},
        'Incomplete RC8 layout evidence',
    )
    return records


def _retry(
    original: str, wrapped: str, wanted: str, actual: str, outcome: str, trial: str
) -> str:
    """Check a second native read against the template holes, not its hit count."""
    if outcome == 'unchanged':
        require(not trial, 'Unexpected retry mask')
        return 'unchanged' if actual == wanted else 'skipped'
    split = _split_slots(original, wrapped, wanted)
    require(
        bool(split)
        and '\n' not in original
        and '\r' not in original
        and '\n' in wrapped
        and actual == ''.join('.' if s in split else s for s in wanted),
        'Retry outside wholly missing split slots',
    )
    # The native search treats each LF as one space. Check those units as well:
    # only whitespace bounded by two glyphs of the same slot may be highlighted.
    _project(wrapped, trial)  # Validate the length and slot alphabet before comparison.
    expected = list(wanted)
    for i, length in reversed(_gaps(wrapped).items()):
        inside = 0 < i < len(wanted) and wanted[i - 1] == wanted[i]
        expected[i:i] = [wanted[i] if inside else '.'] * length
    exact = trial == ''.join(expected)
    require(outcome == ('recovered' if exact else 'rejected'), 'Invalid retry verdict')
    return outcome


def _summarize(records: dict, expected: dict, targets: dict, profile: str) -> dict:
    cases: dict[str, Counter] = defaultdict(Counter)
    retries: dict[str, Counter] = defaultdict(Counter)
    issues: dict[str, list] = defaultdict(list)
    for (key, case, width), record in records.items():
        wrapped, mask, size, absent, outcome, trial = record
        plain, wanted = _project(*expected[key, case])
        current, actual = _project(wrapped, mask)
        require(plain == current, f'RC8 changed non-space text: {key} {case} {width}')
        status = highlights.classify(actual, wanted)
        retry = _retry(expected[key, case][0], wrapped, wanted, actual, outcome, trial)
        retries[case][retry] += 1
        stats = cases[case]
        stats[status] += 1
        if '\n' in wrapped:
            stats['multiline'] += 1
        if size > width:
            stats['overWidth'] += 1
        if absent:
            stats['missingGlyph'] += 1
        changed = case == 'spaces' and _breaks(wrapped) != _breaks(
            records[key, 'distinct', width][0]
        )
        if changed:
            stats['changedBreaks'] += 1
        if status != 'exact' or size > width or absent or changed:
            item = dict(
                case=case,
                width=width,
                status=status,
                maxLineWidth=size,
                breaks=_breaks(wrapped),
            )
            if changed:
                item['originalBreaks'] = _breaks(records[key, 'distinct', width][0])
            if absent:
                item['missingGlyphs'] = absent
            if status != 'exact':
                item['wrapRetry'] = retry
                split = _split_slots(expected[key, case][0], wrapped, wanted)
                item['splitSlots'] = sorted(split)
                item['wrongUnits'] = [
                    i
                    for i, (a, b) in enumerate(zip(actual, wanted, strict=True))
                    if a != b
                ]
                if status == 'missing' and split == {
                    wanted[i] for i in item['wrongUnits']
                }:
                    stats['missingAtSplit'] += 1
            issues[key].append(item)
    for key, info in targets.items():
        info.setdefault('layout', {})[profile] = issues.get(key, [])
    return dict(
        cases=dict(cases), keysWithFindings=len(issues), wrapRetry=dict(retries)
    )


def probe(
    cp: str,
    shadow: Path,
    work: Path,
    reviews: dict,
    resolved: dict,
    fonts: dict[str, Path],
) -> dict:
    targets = {
        key: site['uses']['tooltipArguments']
        for key, site in reviews.items()
        if 'tooltipArguments' in site['uses']
    }
    require(
        bool(targets) and all('highlights' in t for t in targets.values()),
        'Missing RC8 matcher evidence',
    )
    request = work / 'layout-samples.tsv'
    expected = highlights.samples(request, targets, resolved, layout=True)
    core = shadow / 'game-rc8/starsector-core'
    for mode in ('stock', 'shadow'):
        require(
            highlights._run(cp, core, request, mode)
            == {key: mask for key, (_, mask) in expected.items()},
            f'RC8 unwrapped layout controls failed: {mode}',
        )
    profiles = {}
    require(set(fonts) == {'lantinghei', 'simsong', 'zongyi'}, 'Incomplete RC8 fonts')
    for name, font in sorted(fonts.items()):
        stock = _read(highlights.invoke(cp, core, request, 'stock', font), expected)
        patched = _read(highlights.invoke(cp, core, request, 'shadow', font), expected)
        require(stock == patched, f'RC8 layout disagreement: {name}')
        profiles[name] = _summarize(stock, expected, targets, name)
    return dict(widths=list(_WIDTHS), cjkMode=True, profiles=profiles)

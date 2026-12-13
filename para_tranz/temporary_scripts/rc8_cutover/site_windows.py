"""Optional symbolic-window evidence for the sealed RC8 pair, not v3 bindings."""

from base64 import b64decode
from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

from .keyboard import _java

_SCANNER = 'org.fossic.starsector.preprocessing.ScanRc8Windows'
_POSITION = tuple[str, str, str, int]
_SCAN = dict[_POSITION, tuple[str, str]]


def _read(path: Path, count: int) -> _SCAN:
    result = {}
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            owner, method, desc, index, encoded, window = line.rstrip('\n').split('\t')
            position = owner, method, desc, int(index)
            literal = b64decode(encoded, validate=True).decode('utf-8')
            fingerprint = b64decode(window, validate=True).decode('utf-8')
            require(
                all((owner, method, desc))
                and index == str(position[-1])
                and 0 <= position[-1] <= 2_147_483_647
                and position not in result
                and fingerprint.startswith('rc8-window-v1;B'),
                f'Bad window evidence: {position}',
            )
            result[position] = literal, fingerprint
    require(len(result) == count, 'Incomplete string scan')
    return result


def _summarize(
    original: _SCAN,
    shadow: _SCAN,
    rows: dict,
    entries: dict,
    *,
    include_sites: bool = False,
) -> dict:
    """Look up the shadow witness in the complete English method, without text."""
    require(
        original.keys() == shadow.keys() and rows.keys() == entries.keys(),
        'Window inventory mismatch',
    )
    groups = defaultdict(list)
    changed = set()
    for position, (text, signature) in original.items():
        other, witness = shadow[position]
        require(signature == witness, f'Window drift at {position}')
        groups[position[:3], signature].append(position)
        if other != text:
            changed.add(position)
    seen = set()
    evidence: dict[str, dict] = {}
    for key, row in rows.items():
        (load,) = row['loads']
        pos = (
            row['class'].removesuffix('.class'),
            load['method'],
            load['descriptor'],
            load['instruction'],
        )
        require(
            pos in changed
            and pos not in seen
            and original[pos][0] == row['original']
            and shadow[pos][0] == row['translation'],
            f'Wrong shadow site: {key}',
        )
        seen.add(pos)
        entry = entries[key]
        if entry['decision'] == 'strict_unique':
            continue
        witness = shadow[pos][1]
        candidates = groups[pos[:3], witness]
        if len(candidates) == 1:
            (target,) = candidates
            require(
                target == pos and original[target][0] == row['original'],
                f'Window disagrees with baseline: {key}',
            )
        if entry['decision'] == 'same_build_candidate':
            outcome = 'already_candidate'
        elif entry['strict'] == 'no_consumer':
            outcome = 'no_consumer_review'
        elif len(candidates) != 1:
            outcome = 'window_tie'
        elif {'unknown', 'merged', 'no_terminal'}.intersection(entry['flags']):
            outcome = 'flow_review'
        else:
            outcome = 'window_candidate'
        evidence[key] = dict(matches=len(candidates), outcome=outcome)
        if include_sites and outcome == 'window_tie':
            evidence[key]['competingLoads'] = sorted(
                p[-1] for p in candidates if p != pos
            )
    require(seen == changed, 'Unmanaged shadow edit')
    return dict(
        profile='rc8-window-v1',
        counts=dict(Counter(e['outcome'] for e in evidence.values())),
        entries=evidence,
    )


def compare(
    work: Path,
    cp: str,
    archive: Path,
    translated: Path,
    rows: dict,
    audit: dict,
    *,
    include_sites: bool = False,
) -> dict:
    def scan(path: Path, suffix: str) -> _SCAN:
        output = work / f'{archive.name}.{suffix}.tsv'
        _java(work, cp, _SCANNER, str(path), str(output))
        return _read(output, audit['stringLoads'])

    return _summarize(
        scan(archive, 'en'),
        scan(translated, 'zh'),
        rows,
        audit['entries'],
        include_sites=include_sites,
    )

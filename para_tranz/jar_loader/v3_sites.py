"""Read-only v3 site candidates. Structural matches never authorize a write."""

import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from .v3_catalog import _DESCRIPTOR, _KEY, _METHOD, _ORDINAL, _OWNER, _StableMethod
from .v3_snapshot import _decode, _unique_members


def _fields(value: object, names: str) -> dict:
    if not isinstance(value, dict) or value.keys() != set(names.split()):
        raise ValueError(f'Expected exactly these site fields: {names}')
    return value


def _method(owner: str, name: str, descriptor: str) -> _StableMethod:
    if not (
        isinstance(owner, str)
        and re.fullmatch(_OWNER, owner)
        and isinstance(name, str)
        and _METHOD.fullmatch(name)
        and isinstance(descriptor, str)
        and _DESCRIPTOR.fullmatch(descriptor)
    ):
        raise ValueError('Invalid intermediary method')
    return owner, name, descriptor


def _opcodes(values: list) -> tuple[int, ...]:
    if not (
        isinstance(values, list)
        and len(values) <= 6
        and all(type(v) is int and 0 <= v <= 199 for v in values)
    ):
        raise ValueError('Invalid opcode window')
    return tuple(values)


@dataclass(frozen=True)
class Anchor:
    before: tuple[int, ...]
    after: tuple[int, ...]
    uses: tuple[str, ...]

    @classmethod
    def parse(cls, raw: object) -> Anchor:
        obj = _fields(raw, 'kind before after uses')
        uses = obj['uses']
        if not (
            obj['kind'] == 'ldc-context'
            and isinstance(uses, list)
            and all(
                isinstance(u, str)
                and re.fullmatch(
                    r'(?:[0-9]|[1-9][0-9]|1[0-9]{2}):[0-9]+:(?:true|false)', u
                )
                for u in uses
            )
            and uses == sorted(uses)
        ):
            raise ValueError('Invalid LDC use evidence')
        return cls(_opcodes(obj['before']), _opcodes(obj['after']), tuple(uses))


@dataclass(frozen=True)
class Load:
    method: _StableMethod
    ordinal: int
    original: str
    anchor: Anchor

    def candidate(self) -> dict:
        owner, method, descriptor = self.method
        return dict(
            owner=owner,
            method=method,
            descriptor=descriptor,
            writer='ldc-string',
            expectedOriginal=self.original,
            anchor=dict(kind='ldc-context', **asdict(self.anchor)),
        )


def read_evidence(path: Path) -> list[Load]:
    """Consume a fresh TargetSiteEvidence scan, including unselected competitors."""
    loads = []
    seen = set()
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            owner, name, desc, number, original, anchor = line.rstrip('\n').split('\t')
            method = _method(owner, name, desc)
            if not _ORDINAL.fullmatch(number) or int(number) > 2_147_483_647:
                raise ValueError('Invalid scan ordinal')
            location = method, int(number)
            if location in seen:
                raise ValueError(f'Duplicate scanned load: {location}')
            seen.add(location)
            data = json.loads(_decode(anchor), object_pairs_hook=_unique_members)
            loads.append(Load(*location, _decode(original), Anchor.parse(data)))
    if not loads:
        raise ValueError('Empty LDC scan')
    return loads


@dataclass(frozen=True)
class Result:
    status: str
    loads: tuple[Load, ...] = ()


def _match(
    raw: object, index: dict[tuple[_StableMethod, Anchor], list[Load]]
) -> Result:
    site = _fields(raw, 'owner method descriptor writer expectedOriginal anchor')
    method = _method(site['owner'], site['method'], site['descriptor'])
    original = site['expectedOriginal']
    if site['writer'] != 'ldc-string' or not isinstance(original, str):
        raise ValueError('Invalid LDC candidate')
    anchor = Anchor.parse(site['anchor'])
    matches = index.get((method, anchor), [])
    if not matches:
        return Result('missing_anchor')
    if not anchor.uses:
        return Result('no_consumer')
    # Never break a structural tie with text, even if just one branch kept it.
    if len(matches) > 1:
        same = sum(m.original == original for m in matches)
        return Result('ambiguous_same_text' if same > 1 else 'ambiguous_shape')
    (load,) = matches
    if load.original != original:
        return Result('changed_source')
    return Result('unique', (load,))


def resolve(
    path: Path, loads: list[Load], *, jar: str, version: str, platform: str
) -> dict[str, Result]:
    """Resolve one provisional Windows baseline, not a cross-version identity."""
    data = _fields(
        json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members),
        'schemaVersion status jar version platform nextEntryId entries',
    )
    entries = data['entries']
    counter = data['nextEntryId']
    if not (
        _KEY.fullmatch(jar + '#000001')
        and path.name == jar + '.sites.json'
        and type(data['schemaVersion']) is int
        and data['schemaVersion'] == 1
        and data['status'] == 'provisional_shadow_only'
        and (data['jar'], data['version'], data['platform']) == (jar, version, platform)
        and platform == 'windows'
        and type(counter) is int
        and 1 < counter <= 1_000_000
        and isinstance(entries, dict)
        and entries
    ):
        raise ValueError('Invalid or mismatched provisional Windows baseline')
    index = defaultdict(list)
    for load in loads:
        index[load.method, load.anchor].append(load)
    results = {}
    claimed = set()
    for number, entry in entries.items():
        key = f'{jar}#{number}'
        if not _KEY.fullmatch(key) or not 0 < int(number) < counter:
            raise ValueError(f'Invalid local ID or nextEntryId: {key}')
        if not isinstance(entry, dict):
            raise ValueError(f'Invalid entry: {key}')
        state = entry.get('state')
        if state in ('absent', 'retain_original', 'unresolved'):
            _fields(entry, 'state')
            results[key] = Result(state)
            continue
        sites = _fields(entry, 'state sites')['sites']
        if state != 'candidate' or not isinstance(sites, list) or not sites:
            raise ValueError(f'Invalid candidate sites: {key}')
        matches = [_match(site, index) for site in sites]
        if len({s['expectedOriginal'] for s in sites}) != 1:
            raise ValueError(f'Inconsistent originals: {key}')
        found = tuple(load for match in matches for load in match.loads)
        for load in found:
            location = load.method, load.ordinal
            if location in claimed:
                raise ValueError(f'Load claimed more than once: {key}')
            claimed.add(location)
        # Report a failed multi-site entry as a whole. Never expose partial bindings.
        results[key] = next(
            (m for m in matches if m.status != 'unique'), Result('unique', found)
        )
    return results

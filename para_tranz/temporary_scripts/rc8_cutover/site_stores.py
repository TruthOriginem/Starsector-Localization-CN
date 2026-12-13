"""Independent local-slot observations, never binding or retirement decisions."""

from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

from . import format_uses

_MAIN = 'org.fossic.starsector.preprocessing.TraceRc8Stores'
_HEADER = 'key\tldc\tstore\tslot\tstatus\treads\tkills'


def select(rows: dict, entries: dict) -> dict:
    require(rows.keys() == entries.keys(), 'Store inventory mismatch')
    selected = {}
    for key, entry in entries.items():
        missing = entry['strict'] == 'no_consumer'
        require(
            missing == (entry['decision'] == 'no_consumer_review'),
            f'Wrong scope: {key}',
        )
        if missing:
            require(entry['evidence']['edges'] == [], f'Unexpected use: {key}')
            selected[key] = rows[key]
    return selected


def _indices(raw: str) -> list[int]:
    values = [format_uses._index(v) for v in raw.split(',')] if raw else []
    require(values == sorted(set(values)), 'Noncanonical CFG indices')
    return values


def parse(text: str, requests: dict) -> dict:
    lines = iter(text.splitlines())
    require(next(lines, None) == _HEADER, 'Invalid store header')
    entries = {}
    for line in lines:
        key, ldc, store, slot, status, reads, kills = line.split('\t')
        index = format_uses._index(ldc)
        require(
            key in requests and key not in entries and requests[key]['ldc'] == index,
            f'Wrong store site: {key}',
        )
        item: dict = dict(ldc=index, status=status)
        if status == 'unproven':
            require(not any((store, slot, reads, kills)), f'Partial store: {key}')
        else:
            at, local = format_uses._index(store), format_uses._index(slot)
            uses = _indices(reads)
            require(
                at == index + 1
                and local < 65535
                and status == ('read' if uses else 'unread'),
                f'Invalid store trace: {key}',
            )
            item.update(store=at, slot=local, reads=uses, kills=_indices(kills))
        entries[key] = item
    require(entries.keys() == requests.keys(), 'Incomplete store evidence')
    return entries


def compare(
    work: Path, cp: str, archive: Path, translated: Path, requests: dict, rows: dict
) -> dict:
    def trace(jar: Path, literals: dict) -> dict:
        return parse(
            format_uses._probe(cp, jar, work, requests, literals, probe_class=_MAIN),
            requests,
        )

    english = {k: {'translation': row['original']} for k, row in rows.items()}
    entries = trace(archive, english)
    require(entries == trace(translated, rows), f'Store graph drift: {archive.name}')
    counts = Counter(item['status'] for item in entries.values())
    with_kill = sum(
        item['status'] == 'unread' and bool(item['kills']) for item in entries.values()
    )
    return dict(counts=dict(counts), unreadWithKill=with_kill, entries=entries)

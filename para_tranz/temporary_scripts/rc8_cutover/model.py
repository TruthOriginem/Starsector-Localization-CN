"""Pure in-memory model for an offline, append-only cutover rehearsal.

Every snapshot contains both target files, including empty lists where needed.
This model makes no claims about ParaTranz's actual behavior.
"""

import re
from copy import deepcopy
from typing import Any

Snapshot = dict[str, list[dict[str, Any]]]

_FILES = {
    'starfarer.api.json': 'starfarer.api.jar',
    'starfarer_obf.json': 'starfarer_obf.jar',
}
_FIELDS = ('key', 'original', 'translation', 'stage', 'context')
_STAGES = frozenset({-1, 0, 1, 2, 3, 5, 9})


def _same(left: Any, right: Any) -> bool:
    """Compare recursively without Python's bool/int or int/float coercion."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _same(value, right[key]) for key, value in left.items()
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _same(a, b) for a, b in zip(left, right, strict=True)
        )
    return bool(left == right)


def _index(
    snapshot: Snapshot, *, additions: bool = False
) -> dict[str, dict[str, dict[str, Any]]]:
    if not isinstance(snapshot, dict) or set(snapshot) != set(_FILES):
        raise ValueError('snapshot must contain exactly the two target files')
    indexed: dict[str, dict[str, dict[str, Any]]] = {}
    for filename, jar in _FILES.items():
        rows = snapshot[filename]
        if not isinstance(rows, list):
            raise ValueError(f'{filename}: expected a list')
        entries: dict[str, dict[str, Any]] = {}
        for row in rows:
            if not isinstance(row, dict) or any(field not in row for field in _FIELDS):
                raise ValueError(f'{filename}: missing required entry fields')
            key = row['key']
            if not isinstance(key, str):
                raise ValueError(f'{filename}: invalid key')
            old = key.startswith(jar + ':') and len(key) > len(jar) + 1
            new = re.fullmatch(
                re.escape(jar) + r'#[0-9]{6}', key
            ) is not None and not key.endswith('#000000')
            if not new and (additions or not old):
                raise ValueError(f'{filename}: invalid or misplaced key {key!r}')
            if key in entries:
                raise ValueError(f'{filename}: duplicate key {key!r}')
            if any(
                not isinstance(row[field], str)
                for field in ('original', 'translation', 'context')
            ):
                raise ValueError(f'{filename}: invalid text field for {key!r}')
            if type(row['stage']) is not int or row['stage'] not in _STAGES:
                raise ValueError(f'{filename}: invalid stage for {key!r}')
            entries[key] = row
        indexed[filename] = entries
    return indexed


def append_safe(before: Snapshot, additions: Snapshot) -> Snapshot:
    """Return a detached snapshot after adding only new-format entries.

    Existing identical new entries are accepted to make retries idempotent.
    Any conflicting entry or malformed snapshot raises ValueError.
    """
    existing = _index(before)
    pending = _index(additions, additions=True)
    after = deepcopy(before)
    for filename in _FILES:
        for key, row in pending[filename].items():
            if key in existing[filename]:
                if not _same(existing[filename][key], row):
                    raise ValueError(f'{filename}: conflicting entry {key!r}')
            else:
                after[filename].append(deepcopy(row))
    return after


def verify_after(before: Snapshot, additions: Snapshot, observed: Snapshot) -> None:
    """Require observed content to equal the expected append, ignoring row order."""
    expected = _index(append_safe(before, additions))
    actual = _index(observed)
    for filename in _FILES:
        if expected[filename].keys() != actual[filename].keys():
            raise ValueError(f'{filename}: missing or unexpected keys')
        for key, row in expected[filename].items():
            if not _same(row, actual[filename][key]):
                raise ValueError(f'{filename}: modified entry {key!r}')


def restore(before: Snapshot, additions: Snapshot, observed: Snapshot) -> Snapshot:
    """Reconcile, then select observed baseline entries in their original order."""
    verify_after(before, additions, observed)
    actual = _index(observed)
    return {
        filename: [deepcopy(actual[filename][row['key']]) for row in before[filename]]
        for filename in before
    }

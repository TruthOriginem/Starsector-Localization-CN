"""Offline round-trip verification of the fixed ParaTranz snapshot."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

FIELDS = ('key', 'original', 'translation', 'stage', 'context')
SENTINEL = b'\n\t \t\n\t  \t\n'


def _snapshot(root: Path, *, allow_empty: bool = False) -> dict:
    if not root.is_dir():
        raise ValueError(f'Missing snapshot directory: {root}')
    result = {}
    for path in sorted(root.rglob('*')):
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        if path.suffix.lower() != '.json':
            raise ValueError(f'Unexpected snapshot file: {name}')
        rows = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(rows, list):
            raise ValueError(f'Invalid snapshot array: {name}')
        entries = {}
        for row in rows:
            if not isinstance(row, dict) or any(field not in row for field in FIELDS):
                raise ValueError(f'Invalid snapshot entry: {name}')
            if (
                any(
                    not isinstance(row[field], str)
                    for field in FIELDS
                    if field != 'stage'
                )
                or type(row['stage']) is not int
            ):
                raise ValueError(f'Invalid snapshot field type: {name}')
            key = row['key']
            if key in entries:
                raise ValueError(f'Duplicate snapshot key in {name}: {key}')
            entries[key] = {field: row[field] for field in FIELDS}
        result[name] = entries
    if not result and not allow_empty:
        raise ValueError(f'Empty snapshot directory: {root}')
    return result


def _export(copy: Path, scratch: Path) -> None:
    env = os.environ.copy()
    for name in ('PYTHONPATH', 'PARATRANZ_PROJECT_ID', 'PARATRANZ_API_KEY'):
        env.pop(name, None)
    env.update(TEMP=str(scratch), TMP=str(scratch), PYTHONIOENCODING='utf-8')
    log = copy / 'para_tranz' / 'logs' / 'para_tranz_script.log'
    log.unlink(missing_ok=True)
    result = subprocess.run(
        [sys.executable, '-I', '-X', 'utf8', 'para_tranz/para_tranz_script.py', '1'],
        cwd=copy,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    text = log.read_text(encoding='utf-8') if log.is_file() else ''
    if (
        result.returncode
        or 'ParaTranz 词条导出完成' not in text
        or '[ERROR]' in text
        or '[CRITICAL]' in text
    ):
        details = (text + result.stdout)[-4000:]
        message = f'Offline export failed (exit {result.returncode})'
        raise RuntimeError(f'{message}:\n{details}')


def verify_snapshot(work: Path, scratch: Path) -> dict:
    """Export in a private copy and compare every fixed snapshot entry by key.

    Drift is returned in ``differences``; invalid inputs and export errors raise.
    """
    work, scratch = Path(work).resolve(strict=True), Path(scratch).resolve(strict=True)
    if not work.is_dir() or not scratch.is_dir() or any(scratch.iterdir()):
        raise ValueError('work must exist and scratch must be an empty directory')
    if work == scratch or work in scratch.parents or scratch in work.parents:
        raise ValueError('work and scratch must be separate directories')
    for name in ('original', 'localization', 'para_tranz'):
        if not (work / name).is_dir():
            raise ValueError(f'Missing work directory: {name}')
    expected = _snapshot(work / 'para_tranz' / 'output')
    copy = scratch / 'work'
    copy.mkdir()
    for name in ('original', 'localization', 'para_tranz'):
        shutil.copytree(work / name, copy / name)
    output = copy / 'para_tranz' / 'output'
    marked = {}
    for name in expected:
        path = output / name
        marked[name] = path.read_bytes() + SENTINEL
        path.write_bytes(marked[name])
    _export(copy, scratch)
    actual = _snapshot(output, allow_empty=True)
    untouched = [
        name
        for name, content in marked.items()
        if (output / name).is_file() and (output / name).read_bytes() == content
    ]
    differences = []
    for name in sorted(expected.keys() | actual.keys()):
        if name not in expected or name not in actual:
            differences.append(
                {
                    'file': name,
                    'kind': 'unexpected_file'
                    if name not in expected
                    else 'missing_file',
                }
            )
            continue
        old, new = expected[name], actual[name]
        for key in sorted(old.keys() | new.keys()):
            if key not in old or key not in new:
                differences.append(
                    {
                        'file': name,
                        'key': key,
                        'kind': 'unexpected_entry'
                        if key not in old
                        else 'missing_entry',
                    }
                )
                continue
            fields = {
                field: {'expected': old[key][field], 'actual': new[key][field]}
                for field in FIELDS
                if old[key][field] != new[key][field]
            }
            if fields:
                differences.append(
                    {
                        'file': name,
                        'key': key,
                        'kind': 'changed_entry',
                        'fields': fields,
                    }
                )
    return {
        'ok': not differences,
        'snapshot_files': len(expected),
        'snapshot_entries': sum(map(len, expected.values())),
        'differences': differences,
        'untouched_files': untouched,
    }

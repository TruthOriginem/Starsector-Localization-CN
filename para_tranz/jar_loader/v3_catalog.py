"""Compile or bootstrap per-Jar ParaTranz v3 mapping data, without platform I/O.

Both inputs are UTF-8 TSV (no BOM, exact header, no blank rows). Text cells
are JSON strings: Chinese stays readable and tabs, line breaks, quotes and
backslashes are escaped. A blank draft_json cell is equivalent to "".

Stable catalog header (one file per Jar):
    key  owner  method  descriptor  original_json  draft_json
Post-patch bindings header (one file per Jar and baseline):
    key  owner  method  descriptor  ordinal  expected_original_json

key is <Jar filename>#<six ASCII digits>. owner, method and descriptor are
in the intermediary namespace; owner is a slash-separated JVM internal name
and descriptor is a JVM method descriptor. ordinal is the zero-based index
among opcode-bearing ASM instructions after applying the baseline's patches.
Keep baseline identity in the bindings path (game version and patch set),
not in the stable catalog. These files neither supply nor verify a binary.

Merge requires exactly the same keys, intermediary methods and original text
in both files. No fuzzy matching, implicit subset or translation activation.
It emits the existing headerless seven-column manifest in bindings row order:
    key  owner  method  descriptor  ordinal  original_b64  draft_b64
The final columns use canonical standard base64 of UTF-8; output uses LF.
Split accepts an already verified manifest and preserves all seven columns
and row order.
Tiny resolution and String LDC validation against the Jar belong to the ASM
pipeline; this sidecar checks only the data contract.
"""

import argparse
import base64
import json
import re
import tempfile
from collections.abc import Iterator
from contextlib import ExitStack
from pathlib import Path

_COLUMNS = 'key\towner\tmethod\tdescriptor'
_CATALOG_HEADER = f'{_COLUMNS}\toriginal_json\tdraft_json'
_BINDINGS_HEADER = f'{_COLUMNS}\tordinal\texpected_original_json'
_KEY = re.compile(r'([^/\\:#\s*?"<>|]+\.jar)#[0-9]{6}')
_OWNER = r'[\w$]+(?:/[\w$]+)*'
_METHOD = re.compile(r'[\w$]+|<init>|<clinit>')
_FIELD_TYPE = rf'\[*(?:[BCDFIJSZ]|L{_OWNER};)'
_DESCRIPTOR = re.compile(rf'\((?:{_FIELD_TYPE})*\)(?:{_FIELD_TYPE}|V)')
_ORDINAL = re.compile(r'0|[1-9][0-9]{0,9}')

type _StableMethod = tuple[str, str, str]
type _Location = tuple[_StableMethod, int]


def _rows(
    path: Path, header: str | None = None
) -> Iterator[tuple[str, str, _StableMethod, list[str]]]:
    keys: set[str] = set()
    jar: str | None = None
    with path.open(encoding='utf-8') as stream:
        if header is not None and stream.readline().removesuffix('\n') != header:
            raise ValueError(f'{path}:1: expected TSV header {header!r}')
        columns = 7 if header is None else 6
        for number, line in enumerate(stream, 1 if header is None else 2):
            label = f'{path}:{number}'
            fields = line.removesuffix('\n').split('\t')
            if len(fields) != columns:
                raise ValueError(f'{label}: expected {columns} TSV columns')
            key, owner, method, descriptor, *data = fields
            match = _KEY.fullmatch(key)
            if match is None or not key.isprintable():
                raise ValueError(f'{label}: invalid key {key!r}')
            if key in keys:
                raise ValueError(f'{label}: duplicate key {key!r}')
            if jar is not None and jar != match[1]:
                raise ValueError(f'{label}: expected one Jar ({jar}), got {match[1]}')
            keys.add(key)
            jar = match[1]
            if not (
                re.fullmatch(_OWNER, owner)
                and _METHOD.fullmatch(method)
                and _DESCRIPTOR.fullmatch(descriptor)
            ):
                raise ValueError(f'{label}: invalid stable method for {key}')
            yield label, key, (owner, method, descriptor), data
    if not keys:
        raise ValueError(f'{path}: expected at least one mapping row')


def _location(
    label: str, key: str, method: _StableMethod, raw: str, used: set[_Location]
) -> int:
    if _ORDINAL.fullmatch(raw) is None or (ordinal := int(raw)) > 2_147_483_647:
        raise ValueError(f'{label}: invalid ordinal for {key}')
    target = method, ordinal
    if target in used:
        raise ValueError(f'{label}: duplicate use site for {key}')
    used.add(target)
    return ordinal


def _parse_text(label: str, field: str, raw: str) -> str:
    try:
        value = json.loads(raw)
        if not isinstance(value, str):
            raise ValueError('not a string')
        value.encode('utf-8')  # Reject unpaired surrogates, including escaped ones.
    except (ValueError, RecursionError) as exc:
        raise ValueError(f'{label}: {field} must be a UTF-8 JSON string') from exc
    return value


def _decode(label: str, key: str, raw: str) -> str:
    try:
        text = base64.b64decode(raw, validate=True).decode('utf-8')
    except ValueError as exc:
        raise ValueError(f'{label}: invalid base64 UTF-8 for {key}') from exc
    if _encode(text) != raw:
        raise ValueError(f'{label}: non-canonical base64 for {key}')
    return text


def _encode(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _line(*fields: str) -> str:
    return '\t'.join(fields) + '\n'


def _write_outputs(outputs: tuple[tuple[Path, str], ...], *inputs: Path) -> None:
    paths = {path.resolve() for path in inputs}
    for output, _ in outputs:
        resolved = output.resolve()
        if resolved in paths:
            raise ValueError('output paths must be distinct from inputs and each other')
        paths.add(resolved)
        if output.is_dir():
            raise IsADirectoryError(output)

    # Stage all contents before replacing any destination. Replacements are atomic
    # per file; split's two output files are not a filesystem transaction.
    with ExitStack() as cleanup:
        staged: list[tuple[Path, Path]] = []
        for output, text in outputs:
            with tempfile.NamedTemporaryFile(
                mode='w',
                encoding='utf-8',
                newline='\n',
                dir=output.parent,
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                cleanup.callback(temporary.unlink, missing_ok=True)
                stream.write(text)
            staged.append((temporary, output))
        for temporary, output in staged:
            temporary.replace(output)


def merge_manifest(catalog: Path, bindings: Path, output: Path) -> int:
    """Validate the complete pair and write one single-Jar v3 manifest."""
    entries: dict[str, tuple[_StableMethod, str, str]] = {}
    for label, key, method, data in _rows(catalog, _CATALOG_HEADER):
        original, draft = data
        entries[key] = (
            method,
            _parse_text(label, 'original_json', original),
            _parse_text(label, 'draft_json', draft) if draft else '',
        )

    remaining = set(entries)
    used: set[_Location] = set()
    lines: list[str] = []
    for label, key, method, data in _rows(bindings, _BINDINGS_HEADER):
        if key not in entries:
            raise ValueError(f'{label}: unknown catalog key {key!r}')
        stable_method, original, draft = entries[key]
        if stable_method != method:
            raise ValueError(f'{label}: stable method mismatch for {key}')
        raw_ordinal, expected = data
        ordinal = _location(label, key, method, raw_ordinal, used)
        if _parse_text(label, 'expected_original_json', expected) != original:
            raise ValueError(f'{label}: original mismatch for {key}')
        remaining.remove(key)
        lines.append(
            _line(key, *method, str(ordinal), _encode(original), _encode(draft))
        )

    if remaining:
        example = ', '.join(sorted(remaining)[:3])
        raise ValueError(
            f'{bindings}: missing {len(remaining)} catalog key(s): {example}'
        )
    _write_outputs(((output, ''.join(lines)),), catalog, bindings)
    return len(lines)


def split_manifest(manifest: Path, catalog: Path, bindings: Path) -> int:
    """Bootstrap a catalog and bindings from an already verified manifest."""
    catalog_rows = [_CATALOG_HEADER + '\n']
    binding_rows = [_BINDINGS_HEADER + '\n']
    used: set[_Location] = set()
    for label, key, method, data in _rows(manifest):
        raw_ordinal, original_b64, draft_b64 = data
        ordinal = _location(label, key, method, raw_ordinal, used)
        original = json.dumps(_decode(label, key, original_b64), ensure_ascii=False)
        draft = _decode(label, key, draft_b64)
        catalog_rows.append(
            _line(
                key,
                *method,
                original,
                json.dumps(draft, ensure_ascii=False) if draft else '',
            )
        )
        binding_rows.append(_line(key, *method, str(ordinal), original))

    _write_outputs(
        ((catalog, ''.join(catalog_rows)), (bindings, ''.join(binding_rows))), manifest
    )
    return len(used)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    commands = parser.add_subparsers(dest='command', required=True)
    merge = commands.add_parser('merge', help='validate and compile one Jar manifest')
    merge.add_argument('catalog', type=Path)
    merge.add_argument('bindings', type=Path)
    merge.add_argument('manifest', type=Path)
    split = commands.add_parser('split', help='bootstrap data from a verified manifest')
    split.add_argument('manifest', type=Path)
    split.add_argument('catalog', type=Path)
    split.add_argument('bindings', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'merge':
            count = merge_manifest(args.catalog, args.bindings, args.manifest)
        else:
            count = split_manifest(args.manifest, args.catalog, args.bindings)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')
    print(f'{args.command}: {count} entries')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

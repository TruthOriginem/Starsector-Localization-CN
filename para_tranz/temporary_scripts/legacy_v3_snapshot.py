"""Frozen historical rehearsal semantics; never use for current build decisions."""

import argparse
import base64
import json
import re
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import (
    _BINDINGS_HEADER,
    _location,
    _parse_text,
    _rows,
)

_KEY = re.compile(r'([^/\\:#\s*?"<>|]+\.jar)#[0-9]{6}')
_OWNER = r'[\w$]+(?:/[\w$]+)*'
_METHOD = re.compile(r'[\w$]+|<init>|<clinit>')
_FIELD_TYPE = rf'\[*(?:[BCDFIJSZ]|L{_OWNER};)'
_DESCRIPTOR = re.compile(rf'\((?:{_FIELD_TYPE})*\)(?:{_FIELD_TYPE}|V)')
_REVIEW_GROUP = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
_DEPLOY_KEYS = {'starfarer_obf.jar#004217', 'starfarer_obf.jar#004887'}
_GAME_VERSION = re.compile(r'[0-9]+(?:\.[0-9]+)+[a-z]?(?:-RC[0-9]+)?')
_STAGES = {-1, 0, 1, 2, 3, 5, 9}
# Default guard supports simple placeholders only.
_PERCENT = re.compile(r'%[sdf%](?![a-zA-Z0-9_])')
# Reviewed display sites: a signed number, an unsigned range, or a runtime suffix.
_DECIMAL = r'[0-9]+(?:\.[0-9]+)?'
_DISPLAY_PERCENT = re.compile(
    rf'(?:(?<![A-Za-z0-9_.+-])({_DECIMAL}-{_DECIMAL}|[+-]?{_DECIMAL})|^)'
    r'%(?![A-Za-z0-9_%+#-]|\.[0-9])'
)
_MARKUP = re.compile(r'[{}\\^]|\$[\w$]|<[!?/a-zA-Z]|\[[/a-zA-Z][^\]\r\n]*\]')


@dataclass(frozen=True)
class _Site:
    key: str
    owner: str
    method: str
    descriptor: str
    ordinal: int
    original: str
    draft: str

    def render_write(self, translation: str) -> str:
        return (
            '\t'.join(
                (
                    self.key,
                    self.owner,
                    self.method,
                    self.descriptor,
                    str(self.ordinal),
                    _encode(self.original),
                    _encode(translation),
                )
            )
            + '\n'
        )


def _encode(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _decode(value: str) -> str:
    return base64.b64decode(value, validate=True).decode('utf-8')


def _read_manifest(path: Path) -> dict[str, _Site]:
    sites: dict[str, _Site] = {}
    targets: set[tuple[str, str, str, int]] = set()
    jar: str | None = None
    with path.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            label = f'{path}:{number}'
            fields = line.removesuffix('\n').split('\t')
            if len(fields) != 7:
                raise ValueError(f'{label}: expected seven TSV columns without header')
            key, owner, method, descriptor, ordinal, original, draft = fields
            match = _KEY.fullmatch(key)
            if match is None or key in sites:
                raise ValueError(f'{label}: invalid or duplicate key {key!r}')
            if jar is not None and jar != match[1]:
                raise ValueError(f'{label}: expected one Jar ({jar}), got {match[1]}')
            jar = match[1]
            if not (
                re.fullmatch(_OWNER, owner)
                and _METHOD.fullmatch(method)
                and _DESCRIPTOR.fullmatch(descriptor)
                and re.fullmatch(r'[0-9]{1,10}', ordinal)
                and int(ordinal) <= 2_147_483_647
            ):
                raise ValueError(f'{label}: invalid stable use site for {key}')
            target = (owner, method, descriptor, int(ordinal))
            if target in targets:
                raise ValueError(f'{label}: duplicate use site for {key}')
            targets.add(target)
            try:
                sites[key] = _Site(key, *target, _decode(original), _decode(draft))
            except ValueError as exc:
                raise ValueError(f'{label}: invalid base64 UTF-8 for {key}') from exc
    return sites


def _unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON member {key!r}')
        result[key] = value
    return result


def _read_display_percent_sites(path: Path, sites: dict[str, _Site]) -> set[str]:
    approved: set[str] = set()
    used: set[tuple[tuple[str, str, str], int]] = set()
    for label, key, method, data in _rows(path, _BINDINGS_HEADER):
        if (site := sites.get(key)) is None:
            raise ValueError(f'{label}: unknown literal percent site {key}')
        raw_ordinal, expected = data
        ordinal = _location(label, key, method, raw_ordinal, used)
        original = _parse_text(label, 'expected_original_json', expected)
        if (method, ordinal, original) != (
            (site.owner, site.method, site.descriptor),
            site.ordinal,
            site.original,
        ):
            raise ValueError(f'{label}: literal percent binding mismatch for {key}')
        if not _display_percents(key, original, 'original'):
            raise ValueError(f'{label}: expected a literal percent in {key}')
        approved.add(key)
    return approved


def _read_review_groups(path: Path, sites: dict[str, _Site]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    membership: dict[str, str] = {}
    with path.open(encoding='utf-8') as stream:
        if stream.readline().removesuffix('\n') != 'group\tkey':
            raise ValueError(f'{path}:1: expected TSV header group<TAB>key')
        for number, line in enumerate(stream, 2):
            label = f'{path}:{number}'
            fields = line.removesuffix('\n').split('\t')
            if len(fields) != 2:
                raise ValueError(f'{label}: expected group and key TSV columns')
            group, key = fields
            if not _REVIEW_GROUP.fullmatch(group):
                raise ValueError(f'{label}: invalid review group ID {group!r}')
            if key not in sites:
                raise ValueError(f'{label}: unknown review group key {key!r}')
            if (previous := membership.get(key)) is not None:
                if previous == group:
                    raise ValueError(f'{label}: duplicate member {key} in {group!r}')
                raise ValueError(
                    f'{label}: {key} belongs to both {previous!r} and {group!r}'
                )
            membership[key] = group
            groups.setdefault(group, []).append(key)
    if not groups:
        raise ValueError(f'{path}: expected at least one review group member')
    if 'tutorial-deploy' in groups or _DEPLOY_KEYS.intersection(membership):
        if set(groups.get('tutorial-deploy', ())) != _DEPLOY_KEYS or any(
            sites[key].original != 'Deploy' for key in _DEPLOY_KEYS
        ):
            raise ValueError(f'{path}: tutorial-deploy requires both Deploy sites')
    return groups


def _read_snapshot(
    path: Path, sites: dict[str, _Site], display_percent_sites: set[str]
) -> dict[str, str]:
    rows = json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members
    )
    if not isinstance(rows, list):
        raise ValueError(f'{path}: expected a ParaTranz JSON array')
    translations: dict[str, str] = {}
    seen: set[str] = set()
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(key := row.get('key'), str):
            raise ValueError(f'{path}: entry {number} requires a string key')
        if key in seen:
            raise ValueError(f'{path}: duplicate key {key!r}')
        if key not in sites:
            raise ValueError(f'{path}: unknown key {key!r}')
        seen.add(key)
        original = row.get('original')
        translation = row.get('translation')
        stage = row.get('stage')
        if not isinstance(original, str) or original != sites[key].original:
            raise ValueError(f'{path}: original mismatch for {key}')
        if not isinstance(translation, str):
            raise ValueError(f'{path}: translation must be a string for {key}')
        if type(stage) is not int or stage not in _STAGES:
            raise ValueError(f'{path}: invalid stage for {key}')
        if 'context' in row and not isinstance(row['context'], str):
            raise ValueError(f'{path}: context must be a string for {key}')
        if stage > 0 and translation != original:
            if key in display_percent_sites:
                if _display_percents(key, original, 'original') != _display_percents(
                    key, translation, 'translation'
                ):
                    raise ValueError(f'{key}: ordered literal percentages differ')
                if original.count('*') != translation.count('*'):
                    raise ValueError(f'{key}: display footnote markers differ')
            else:
                _validate_write(key, original, translation)
            translations[key] = translation
    missing = sites.keys() - seen
    if missing:
        example = ', '.join(sorted(missing)[:3])
        raise ValueError(f'{path}: missing {len(missing)} manifest key(s): {example}')
    return translations


def _placeholders(key: str, text: str, field: str) -> list[str]:
    tokens: list[str] = []
    next_percent = text.find('%')
    while next_percent != -1:
        match = _PERCENT.match(text, next_percent)
        if match is None:
            raise ValueError(f'{key}: unsupported percent sequence in {field}')
        tokens.append(match[0])
        next_percent = text.find('%', match.end())
    _validate_controls(key, text, field)
    return tokens


def _validate_controls(key: str, text: str, field: str) -> None:
    if _MARKUP.search(text) or any(
        unicodedata.category(char) in {'Cc', 'Cf', 'Cs'} and char not in '\n\t'
        for char in text
    ):
        raise ValueError(f'{key}: unsupported control marker in {field}')


def _display_percents(key: str, text: str, field: str) -> list[str | None]:
    _validate_controls(key, text, field)
    tokens = [match[1] for match in _DISPLAY_PERCENT.finditer(text)]
    if len(tokens) != text.count('%') or '％' in text:
        raise ValueError(f'{key}: unsupported literal percent in {field}')
    return tokens


def _validate_write(key: str, original: str, translation: str) -> None:
    if _placeholders(key, original, 'original') != _placeholders(
        key, translation, 'translation'
    ):
        raise ValueError(f'{key}: ordered percent placeholders differ')


def _write_output(output: Path, text: str, *inputs: Path) -> None:
    if any(output.resolve() == path.resolve() for path in inputs):
        raise ValueError('output must be distinct from every input')
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', encoding='utf-8', newline='\n', dir=output.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        temporary.replace(output)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def export_snapshot(
    manifest: Path,
    output: Path,
    *,
    reference_version: str,
    include_drafts: bool = False,
) -> int:
    """Export ParaTranz JSON. Optional manifest drafts always start at stage 0."""
    if not _GAME_VERSION.fullmatch(reference_version):
        raise ValueError('reference_version must be a game version such as 0.98a-RC8')
    sites = _read_manifest(manifest)
    rows = [
        {
            'key': site.key,
            'original': site.original,
            'translation': site.draft if include_drafts else '',
            'stage': 0,
            'context': (
                f'参考游戏版本：{reference_version}\n词条格式：v3\n'
                f'中间名：{site.owner.replace("/", ".")}#{site.method}{site.descriptor}'
            ),
        }
        for site in sites.values()
    ]
    text = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
    _write_output(output, text, manifest)
    return len(rows)


def import_snapshot(
    manifest: Path,
    snapshot: Path,
    output: Path,
    *,
    literal_percent_sites: Path | None = None,
    review_groups: Path | None = None,
) -> int:
    """Emit BuildShadow TSV for active changes; check the whole snapshot first.

    Stage 0 and hidden entries keep the original, even if they have draft text.
    Outside review groups, a positive stage can write an empty string (as in Jar v2).
    If any group member would emit a write, all members must emit nonempty writes.
    An optional reviewed binding subset permits literal percentages at those sites.
    The pilot does not infer review status or support markup / advanced formatting.
    The snapshot must cover exactly the keys of the single-Jar manifest.
    """
    sites = _read_manifest(manifest)
    approved = (
        _read_display_percent_sites(literal_percent_sites, sites)
        if literal_percent_sites is not None
        else set()
    )
    translations = _read_snapshot(snapshot, sites, approved)
    if review_groups is not None:
        for group, members in _read_review_groups(review_groups, sites).items():
            if any(key in translations for key in members):
                incomplete = ', '.join(
                    key for key in members if not translations.get(key)
                )
                if incomplete:
                    raise ValueError(
                        f'{review_groups}: review group {group!r} requires nonempty '
                        f'approved rewrites for: {incomplete}'
                    )
                if group == 'tutorial-deploy':
                    # findButtonWithText compares the renderer text with String.equals.
                    lookup, button = (translations[key] for key in members)
                    if lookup != button or lookup.isspace():
                        raise ValueError(
                            f'{review_groups}: tutorial-deploy requires identical '
                            'nonblank translations'
                        )
    writes = ''.join(
        site.render_write(translations[key])
        for key, site in sites.items()
        if key in translations
    )
    inputs = (manifest, snapshot)
    if literal_percent_sites is not None:
        inputs += (literal_percent_sites,)
    if review_groups is not None:
        inputs += (review_groups,)
    _write_output(output, writes, *inputs)
    return len(translations)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    export = commands.add_parser('export', help='export a ParaTranz JSON snapshot')
    export.add_argument('manifest', type=Path)
    export.add_argument('output', type=Path)
    export.add_argument('--game-version', required=True)
    export.add_argument('--include-drafts', action='store_true')
    load = commands.add_parser('import', help='validate a snapshot and emit writes TSV')
    load.add_argument('manifest', type=Path)
    load.add_argument('snapshot', type=Path)
    load.add_argument('output', type=Path)
    load.add_argument('--literal-percent-sites', type=Path)
    load.add_argument(
        '--review-groups', type=Path, help='optional same-Jar review groups TSV'
    )
    args = parser.parse_args(argv)
    try:
        if args.command == 'export':
            count = export_snapshot(
                args.manifest,
                args.output,
                reference_version=args.game_version,
                include_drafts=args.include_drafts,
            )
        else:
            count = import_snapshot(
                args.manifest,
                args.snapshot,
                args.output,
                literal_percent_sites=args.literal_percent_sites,
                review_groups=args.review_groups,
            )
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')
    print(f'{args.command}: {count} entries')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

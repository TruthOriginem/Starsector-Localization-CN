"""Trace the two provisional RC8 shadow manifests back to exact v2 loads.

This is a read-only audit of the historical Windows rehearsal, not an ID
allocator. Never use sameBaselineOrdinal to pick a target in another version.
"""

import argparse
import json
import re
from pathlib import Path

from para_tranz.jar_loader.v3_snapshot import _read_manifest, _unique_members

JARS = {'starfarer.api.jar': 7468, 'starfarer_obf.jar': 5050}
STATUS = 'provisional_shadow_only'


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_json(path: Path):
    return json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members
    )


def crosswalk(rows: list[dict]) -> dict[str, str]:
    result = {}
    used = set()
    for row in rows:
        old, new = row['oldKey'], row['newKey']
        jar, _, number = new.partition('#')
        require(
            jar in JARS
            and old.startswith(jar + ':')
            and re.fullmatch('[0-9]{6}', number) is not None
            and row['status'] == STATUS
            and old not in used
            and new not in result,
            f'Invalid, duplicate or cross-Jar identity: {old} -> {new}',
        )
        result[new] = old
        used.add(old)
    return result


def mapped_descriptor(desc: str, classes: dict[str, str]) -> str:
    return re.sub(r'L([^;]+);', lambda m: f'L{classes.get(m[1], m[1])};', desc)


def symbols(path: Path):
    """Read only the class/method subset emitted by the RC8 rehearsal."""
    lines = path.read_text(encoding='utf-8').splitlines()
    require(
        bool(lines) and lines[0] == 'tiny\t2\t0\tobf\tintermediary',
        f'Wrong namespaces: {path}',
    )
    classes: dict[str, str] = {}
    methods = {}
    owner = ''
    for line in lines[1:]:
        parts = line.split('\t')
        if parts[0] == 'c':
            _, owner, stable = parts
            require(owner not in classes, f'Duplicate class: {owner}')
            classes[owner] = stable
        else:
            require(
                bool(owner) and parts[:2] == ['', 'm'], f'Unexpected Tiny row: {line}'
            )
            _, _, desc, name, stable = parts
            key = owner, name, desc
            require(key not in methods, f'Duplicate method: {key}')
            methods[key] = stable
    require(len(set(classes.values())) == len(classes), 'Ambiguous intermediary class')
    # Descriptors may reference a mapped class declared later in the file.
    inverse = {
        (classes[owner], stable, mapped_descriptor(desc, classes))
        for (owner, _, desc), stable in methods.items()
    }
    require(len(inverse) == len(methods), 'Ambiguous intermediary method')
    return classes, methods


def verify_jar(
    shadow: Path, report: dict, jar: str, links: dict[str, str]
) -> dict[str, dict]:
    require(report['jar'] == jar and report['schema'] == 1, f'Wrong report: {jar}')
    entries = {r['oldKey']: r for r in report['entries']}
    require(
        len(entries) == len(report['entries']) == report['total'],
        f'Duplicate or missing v2 rows: {jar}',
    )
    catalog = read_json(shadow / f'{jar}.sites.json')
    sites = catalog['sites']
    writes = _read_manifest(shadow / f'{jar}.draft-writes.tsv')
    keys = {k for k in links if k.startswith(jar + '#')}
    require(
        catalog['schema'] == 1
        and catalog['jar'] == jar
        and catalog['status'] == STATUS
        and catalog['target'] == '0.98a-RC8'
        and catalog['platform'] == 'windows'
        and writes.keys() == keys == {f'{jar}#{n}' for n in sites}
        and len(keys) == JARS[jar]
        and catalog['nextEntryId'] == JARS[jar] + 1
        and all(0 < int(n) < catalog['nextEntryId'] for n in sites),
        f'Incomplete RC8 shadow or invalid counter: {jar}',
    )
    classes, methods = symbols(shadow / f'{jar}.tiny')
    resolved = {}
    for key, write in writes.items():
        old = links[key]
        if old not in entries:
            raise ValueError(f'{key}: missing v2 key {old}')
        row = entries[old]
        require(
            row['status'] == 'candidate' and len(row['loads']) == 1,
            f'{key}: no unique baseline load for {old}',
        )
        (load,) = row['loads']
        owner = row['class'].removesuffix('.class')
        desc = load['descriptor']
        mapped = mapped_descriptor(desc, classes)
        site = sites[key.split('#')[1]]
        require(
            load['equivalentMethod'] is True
            and load['utf8Index'] == row['legacyUtf8Index']
            and classes.get(owner) == site['owner'] == write.owner
            and methods.get((owner, load['method'], desc))
            == site['method']
            == write.method
            and mapped == site['descriptor'] == write.descriptor
            and load['instruction'] == site['sameBaselineOrdinal'] == write.ordinal
            and site['write'] == 'ldc'
            and row['original'] == site['expectedOriginal'] == write.original
            and row['translation'] == write.draft,
            f'{key}: source, load or draft drift for {old}',
        )
        resolved[key] = row
    return resolved


def skill_commas(
    report: dict, resolved: dict[str, dict]
) -> dict[str, tuple[int, int, int]]:
    """Recover same-text occurrences by their exact v2 indices, not file order."""
    owner = 'com/fs/starfarer/ui/impl/StandardTooltipV2$3.class'
    rows = [
        r for r in report['entries'] if r['class'] == owner and r['original'] == ', '
    ]
    active = {r['oldKey']: k for k, r in resolved.items()}
    require(
        len(rows) == 11 and {r['occurrence'] for r in rows} == set(range(11)),
        'Unexpected skill punctuation occurrences',
    )
    result = {}
    for row in rows:
        old = row['oldKey']
        if row['occurrence'] == 0:
            require(
                row['legacyUtf8Index'] == 585
                and row['loads'] == []
                and old not in active
                and row['reason'] == 'no_legacy_ldc_for_exact_utf8',
                'Retired comma slot changed',
            )
            continue
        require(old in active, f'Missing skill comma: {old}')
        (load,) = row['loads']
        require(
            (load['method'], load['descriptor']) == ('createImpl', '(Z)V'),
            f'Unexpected method: {old}',
        )
        result[active[old]] = (
            row['occurrence'],
            row['legacyUtf8Index'],
            load['instruction'],
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shadow', required=True, type=Path)
    parser.add_argument('--api-report', required=True, type=Path)
    parser.add_argument('--obf-report', required=True, type=Path)
    args = parser.parse_args()
    links = crosswalk(read_json(args.shadow / 'paratranz-v3-keys.provisional.json'))
    for jar, path in (
        ('starfarer.api.jar', args.api_report),
        ('starfarer_obf.jar', args.obf_report),
    ):
        report = read_json(path)
        resolved = verify_jar(args.shadow, report, jar, links)
        print(f'{jar}: {len(resolved)} RC8 loads verified')
        if jar == 'starfarer_obf.jar':
            for key, origin in sorted(skill_commas(report, resolved).items()):
                print(key, *origin)


if __name__ == '__main__':
    main()

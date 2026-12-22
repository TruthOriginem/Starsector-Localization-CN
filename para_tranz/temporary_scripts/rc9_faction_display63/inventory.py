"""Read-only inventory for the RC8 -> RC9 unmapped faction display cohort."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from para_tranz.json_loader.alexson.parser import AlexsonParser

ROOT = Path(__file__).resolve().parents[3]
LEDGER = ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
PATTERN = re.compile(
    r'\.faction\$\.(?:ranks\.(?:posts|ranks)\.|entityNamePrefix$|'
    r'personNamePrefix$|fleetCompositions\.[^.]+\.displayName$)'
)
EXPECTED = {
    'posts': 37,
    'ranks': 14,
    'entityNamePrefix': 3,
    'personNamePrefix': 5,
    'fleetCompositions': 4,
}


def parse(path: Path) -> dict:
    result = (
        AlexsonParser(path.read_text(encoding='utf-8-sig')).parse().to_dict_or_array()
    )
    if not isinstance(result, dict):
        raise ValueError(f'not an object: {path}')
    return result


def fields(data: dict) -> dict[str, str]:
    result = {}
    for key in ('entityNamePrefix', 'personNamePrefix'):
        if isinstance(data.get(key), str):
            result[key] = data[key]
    for group in ('posts', 'ranks'):
        for key, value in data.get('ranks', {}).get(group, {}).items():
            if isinstance(value, dict) and isinstance(value.get('name'), str):
                result[f'ranks.{group}.{key}.name'] = value['name']
    for key, value in data.get('fleetCompositions', {}).items():
        if isinstance(value, dict) and isinstance(value.get('displayName'), str):
            result[f'fleetCompositions.{key}.displayName'] = value['displayName']
    return result


def group(key: str) -> str:
    parts = key.split('.')
    return parts[1] if parts[0] == 'ranks' else parts[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', required=True, type=Path, help='RC9 starsector-core')
    parser.add_argument(
        '--overlay', required=True, type=Path, help='DATA candidate overlay directory'
    )
    args = parser.parse_args()
    stock_dir = args.core / 'data/world/factions'
    with LEDGER.open(encoding='utf-8-sig', newline='') as handle:
        rows = [
            r
            for r in csv.DictReader(handle, delimiter='\t')
            if PATTERN.search(r['stable_key_or_path'])
        ]
    counts = Counter(group(r['stable_key_or_path'].split('$.', 1)[1]) for r in rows)
    if counts != EXPECTED or len({r['stable_key_or_path'] for r in rows}) != 63:
        raise ValueError(f'cohort changed: {counts}')
    old_cache, translation_cache, stock_cache, overlay_cache = {}, {}, {}, {}
    results = []
    for row in rows:
        path, key = row['stable_key_or_path'].split('$.', 1)
        filename = Path(path).name
        for cache, root in (
            (old_cache, ROOT / 'original'),
            (translation_cache, ROOT / 'localization'),
            (stock_cache, args.core),
            (overlay_cache, args.overlay),
        ):
            if filename not in cache:
                cache[filename] = fields(parse(root / path))
        old, translated, stock, overlay = (
            cache[filename][key]
            for cache in (old_cache, translation_cache, stock_cache, overlay_cache)
        )
        ledger_translation = (
            '' if row['rc8_localization'] == '""' else row['rc8_localization']
        )
        if (
            old != row['rc8_original']
            or translated != ledger_translation
            or stock != old
            or overlay != stock
        ):
            raise ValueError(
                f'input drift: {row["stable_key_or_path"]}: '
                f'{old!r}, {translated!r}, {stock!r}, {overlay!r}'
            )
        results.append(
            {
                'key': row['stable_key_or_path'],
                'source': old,
                'rc8_translation': translated,
                'status': 'unverified',
            }
        )
    new_fields = []
    for path in sorted(stock_dir.glob('*.faction')):
        old_path = ROOT / 'original/data/world/factions' / path.name
        old = fields(parse(old_path)) if old_path.is_file() else {}
        for key, value in fields(parse(path)).items():
            if key not in old:
                new_fields.append(
                    {'key': f'data/world/factions/{path.name}$.{key}', 'source': value}
                )
    print(
        json.dumps(
            {
                'counts': dict(counts),
                'cohort': results,
                'new_field_candidates': new_fields,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == '__main__':
    main()

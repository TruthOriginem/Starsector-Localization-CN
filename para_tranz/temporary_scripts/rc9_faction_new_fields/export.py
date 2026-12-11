"""Export untranslated RC9 reformer display names and prefixes."""

import argparse
import csv
import json
from pathlib import Path

from para_tranz.json_loader.alexson.parser import AlexsonParser

ROOT = Path(__file__).resolve().parents[3]
REL = 'data/world/factions/diktat_achilles.faction'
FIELDS = {
    'entityNamePrefix': 'Sindrian Reformer',
    'personNamePrefix': 'Sindrian Reformer',
    'displayName': 'Sindrian Reformers',
    'displayNameWithArticle': 'the Reformed Sindrian Diktat',
}
OLD_NAME_FIELDS = (*FIELDS, 'displayNameLong', 'displayNameLongWithArticle')


def parse(path: Path) -> dict:
    value = (
        AlexsonParser(path.read_text(encoding='utf-8-sig')).parse().to_dict_or_array()
    )
    if not isinstance(value, dict):
        raise ValueError(f'not an object: {path}')
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument(
        '--output',
        type=Path,
        required=True,
        help='new JSON file outside the repository',
    )
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT.resolve()) or output.exists():
        raise ValueError('output must be a new file outside the repository')
    if (ROOT / 'original' / REL).exists() or (ROOT / 'localization' / REL).exists():
        raise ValueError('RC8 faction now exists; re-evaluate')
    stock = parse(args.core / REL)
    if stock.get('id') != 'diktat_achilles' or any(
        stock.get(k) != value for k, value in FIELDS.items()
    ):
        raise ValueError('RC9 faction or display text drift')
    sources = {value.casefold() for value in FIELDS.values()}
    # Check each RC8 faction value, not merely the absent file path.
    for path in (ROOT / 'original/data/world/factions').glob('*.faction'):
        data = parse(path)
        if any(str(data.get(k, '')).casefold() in sources for k in OLD_NAME_FIELDS):
            raise ValueError(f'RC8 display source already exists: {path}')
    keys = {f'{REL}$.{field}' for field in FIELDS}
    if len(keys) != 4:
        raise ValueError('duplicate keys')
    for path in (ROOT / 'docs/paratranz').glob('*.tsv'):
        with path.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.reader(handle, delimiter='\t'):
                if keys.intersection(row):
                    raise ValueError(f'key already in ledger: {path}')
    for path in (ROOT / 'para_tranz/output').rglob('*.json'):
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        if isinstance(data, list) and any(
            isinstance(r, dict) and r.get('key') in keys for r in data
        ):
            raise ValueError(f'key already in export: {path}')
    rows = [
        {
            'key': f'{REL}$.{field}',
            'original': value,
            'translation': '',
            'stage': 0,
            'context': '\n'.join(
                (
                    '版本：0.98.5a-RC9 词条格式：v2',
                    f'源文件：{REL}',
                    f'数据路径：$.{field}',
                )
            ),
        }
        for field, value in FIELDS.items()
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=4)
        handle.write('\n')
    print(f'{len(rows)} entries: {output}')


if __name__ == '__main__':
    main()

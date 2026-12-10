"""Apply approved RC9 description revisions to an isolated merged layer."""

import argparse
import csv
import json
import shutil
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_nonrule_display import REPO, read, require
from para_tranz.temporary_scripts.migrate_nonrule_followup import (
    DESCRIPTIONS,
    HULLMODS,
    WEAPONS,
    Entry,
    active_rows,
    edit_file,
    map_paths,
    read_base,
    read_followup,
)

LEDGER = Path(__file__).with_name('nonrule_lore_rc9.tsv')
PARAMETER_LEDGER = Path(__file__).with_name('nonrule_parameter_notes_rc9.tsv')
SPECIAL_ITEMS = 'data/campaign/special_items.csv'
LORE_NUMBERS = {3, 27, 39, 42, 43, 44, 45}
PARAMETER_NUMBERS = {9, 13, 14, 15, 17, 19, 21, 24, 25, 54}
MIN_BASE_COUNT = 13_244


def read_revisions(
    path: Path | None = None, *, parameter_notes: bool = False
) -> dict[int, Entry]:
    numbers = PARAMETER_NUMBERS if parameter_notes else LORE_NUMBERS
    paths = {HULLMODS, WEAPONS} if parameter_notes else {SPECIAL_ITEMS, DESCRIPTIONS}
    path = path or (PARAMETER_LEDGER if parameter_notes else LEDGER)
    candidates = read_followup()
    revisions = {}
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        require(
            next(rows, []) == ['number', 'reason', 'translation_json'],
            '描述修订表列名不符',
        )
        for row in rows:
            require(len(row) == 3 and row[0].isdecimal(), '描述修订表行格式不符')
            number = int(row[0])
            require(
                number in numbers and number not in revisions,
                f'无效或重复的描述编号：{number}',
            )
            e = candidates[number]
            translation = json.loads(row[2])
            require(
                e.status == '暂挂'
                and e.kind == 'csv'
                and e.path in paths
                and bool(row[1].strip())
                and isinstance(translation, str)
                and translation == translation.strip()
                and bool(translation)
                and translation.count('\n\n') == e.vanilla.count('\n\n'),
                f'描述修订条件或段落变化：{number}',
            )
            revisions[number] = replace(
                e, status='按RC9微调', reason=row[1], translation=translation
            )
    require(revisions.keys() == numbers, '缺少批准的描述修订')
    return revisions


def verify_weapon_params(vanilla: str, before: str, after: str) -> None:
    def row(text: str) -> dict[str, str]:
        matches = [
            entry for entry in active_rows(text) if entry['id'] == 'disintegrator'
        ]
        require(len(matches) == 1, '裂解炮的武器 ID 未唯一命中')
        return matches[0]

    original, overlay, translated = map(row, (vanilla, before, after))
    require(
        original['customPrimaryHL']
        == overlay['customPrimaryHL']
        == translated['customPrimaryHL']
        == '1000 | 10',
        '裂解炮的伤害或时长高亮参数发生变化',
    )


def replay(
    old: Path,
    localized: Path,
    rc9: Path,
    base: Path,
    output: Path,
    *,
    parameter_notes: bool = False,
) -> int:
    old, localized, rc9, base, output = (
        p.resolve() for p in (old, localized, rc9, base, output)
    )
    for source in (REPO, old, localized, rc9, base):
        require(
            not output.is_relative_to(source) and not source.is_relative_to(output),
            '输出必须在仓库和所有输入之外',
        )
    if output.exists():
        raise FileExistsError(output)
    rows, keys = read_base(base, expected_counts=None)
    require(len(rows) >= MIN_BASE_COUNT, '请使用包含最新规则批次的完整合并层')
    revisions = read_revisions(parameter_notes=parameter_notes)
    require(
        keys.isdisjoint(e.identity for e in revisions.values()), '合并层已覆盖本批旧键'
    )
    by_path: dict[str, list[Entry]] = defaultdict(list)
    for e in revisions.values():
        by_path[e.path].append(e)
    mapping = map_paths(rc9, set(by_path))
    overlay = base / 'overlay'
    files = {}
    changes = []
    for path, entries in by_path.items():
        files[path], delta = edit_file(
            path,
            mapping[path],
            (
                read(old / path),
                read(localized / path),
                read(rc9 / path),
                read(overlay / path),
            ),
            entries,
        )
        changes.extend(delta)
    if parameter_notes:
        verify_weapon_params(
            read(rc9 / WEAPONS), read(overlay / WEAPONS), files[WEAPONS]
        )
    writes = [[e.kind, e.path, e.key, 'verified_write'] for e in revisions.values()]
    require(len(changes) == len(writes) == len(revisions), '描述修订覆盖不符')
    with TemporaryDirectory(prefix='.starsector-rc9-lore-', dir=output.parent) as temp:
        stage = Path(temp) / 'merged'
        shutil.copytree(overlay, stage / 'overlay')
        for path, text in files.items():
            (stage / 'overlay' / path).write_bytes(
                text.encode('utf-8', 'surrogateescape')
            )
        for name, content in (
            ('result.json', writes),
            ('changes.json', changes),
            ('verified-mapped.json', rows + writes),
        ):
            (stage / name).write_text(
                json.dumps(content, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
                newline='\n',
            )
        stage.rename(output)
    return len(rows) + len(writes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('old', 'localized', 'rc9', 'base', 'output'):
        parser.add_argument(arg, type=Path)
    parser.add_argument(
        '--parameter-notes', action='store_true', help='应用设备面板参数说明批次'
    )
    args = parser.parse_args()
    total = replay(
        args.old,
        args.localized,
        args.rc9,
        args.base,
        args.output,
        parameter_notes=args.parameter_notes,
    )
    count = len(PARAMETER_NUMBERS if args.parameter_notes else LORE_NUMBERS)
    print(f'合并台账：{total} 条（本批 {count} 条描述修订）')


if __name__ == '__main__':
    main()

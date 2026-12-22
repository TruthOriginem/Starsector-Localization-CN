"""Materialize the RC8 name pool translations on the pinned RC9 CSV."""

import argparse
import io
import json
import re
from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.inventory_unmapped_migration import (
    NAMES,
    name_changes,
    name_rows,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    ReviewRequired,
    b64_tsv,
    csv_fields,
    splice,
)

VARIABLE = re.compile(r'\$[A-Za-z_][A-Za-z_0-9]*')


JAVA_TRIM = ''.join(map(chr, range(33)))


def name_key(name: str) -> str:
    return name.strip(JAVA_TRIM).lower()


def effective_names(rows: list[tuple[int, tuple[str, ...]]]) -> Counter[str]:
    return Counter(
        name_key(row[0])
        for _, row in rows
        if row and name_key(row[0]) and not name_key(row[0]).startswith('#')
    )


def materialize(old: str, localized: str, rc9: str):
    # This one-off batch is pinned to the verified identical original files.
    # Re-audit name references and the name pool before writing to a different baseline.
    if old != rc9:
        raise ReviewRequired('RC9 命名表与已核对的 RC8 原文不一致')
    rows = name_rows(rc9)
    candidates = list(name_changes(old, localized, rc9))
    places = {line: row for line, row in rows}
    other_columns = [
        value
        for _, row in rows
        if len(row) == 6 and not name_key(row[0]).startswith('#')
        for column in (row[1], row[3])
        for value in map(name_key, column.split(','))
        if value
    ]
    references = set(other_columns)
    source_counts = effective_names(rows)
    lines = io.StringIO(rc9, newline='').readlines()
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    boundaries = [line for line, _ in rows[1:]] + [len(lines) + 1]
    ends = dict(zip(places, boundaries, strict=True)) if rows else {}
    edits = []
    result: dict[int, tuple[str, ...]] = {}
    witnesses = []
    for candidate, evidence in candidates:
        if candidate.status != 'review_same_record':
            raise ReviewRequired(f'{candidate.key} 无唯一完整记录')
        (line,) = evidence['target_lines']
        row = places[line]
        after = candidate.translation
        if (candidate.source, row[2], after) == (
            'Asteroid Field',
            'asteroid_field',
            '小行星带',
        ):
            # The old Belt and Field shared 小行星带; isUsed() checks name across tags.
            # Keep them distinct with the RC8 NameAssigner rendering.
            after = '小行星群'
        src_key, dst_key = name_key(candidate.source), name_key(after)
        if (
            line in result
            or row[0] != candidate.source
            or not src_key
            or source_counts[src_key] != 1
            or not dst_key
            or src_key in references
            or dst_key in references
            or dst_key in source_counts
            or dst_key.startswith('#')
            or any(ch in after for ch in '\r\n\0')
            or VARIABLE.findall(row[0]) != VARIABLE.findall(after)
            or any(token not in ('$parent', '$L') for token in VARIABLE.findall(after))
        ):
            raise ReviewRequired(f'{candidate.key} 名称、父对象引用或变量不一致')
        start, end = offsets[line - 1], offsets[ends[line] - 1]
        raw = rc9[start:end].rstrip('\r\n')
        name, *_ = csv_fields(raw, start, list(row))
        # Retain existing quoting if possible; only the first field changes bytes.
        replacement = after
        if rc9[name.start : name.end].startswith('"') or any(
            ch in after for ch in ',"'
        ):
            replacement = '"' + after.replace('"', '""') + '"'
        edits.append((name, replacement))
        result[line] = (after, *row[1:])
        witnesses.append(
            (candidate.key, str(line), candidate.source, candidate.translation, after)
        )
    output = splice(rc9, edits)
    verified = name_rows(output)
    if verified != [(line, result.get(line, row)) for line, row in rows]:
        raise ReviewRequired('复读发现未批准的 CSV 差异')
    expected_names = effective_names(rows)
    for _, _, before, _, after in witnesses:
        expected_names[name_key(before)] -= 1
        expected_names[name_key(after)] += 1
        if expected_names[name_key(after)] != 1:
            raise ReviewRequired(f'翻译后的名称冲突：{after}')
    if effective_names(verified) != +expected_names:
        raise ReviewRequired('复读名称索引不一致')
    return output, witnesses


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('original', 'localized', 'rc9', 'output'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    roots = [arg.resolve() for arg in (args.original, args.localized, args.rc9)]
    dest = args.output.resolve()
    if any(dest.is_relative_to(root) or root.is_relative_to(dest) for root in roots):
        parser.error('输出必须在输入目录之外')
    inputs = [(root / NAMES).read_bytes().decode('utf-8') for root in roots]
    result, witnesses = materialize(*inputs)
    if len(witnesses) != 35:
        raise ReviewRequired(f'预期 35 处 RC8 译名，实际 {len(witnesses)} 处')
    dest.mkdir(exist_ok=False)
    overlay = dest / 'overlay' / NAMES
    overlay.parent.mkdir(parents=True)
    overlay.write_bytes(result.encode('utf-8'))
    (dest / 'name-gen.tsv').write_text(
        ''.join(b64_tsv(witness) for witness in witnesses),
        encoding='utf-8',
        newline='\n',
    )
    (dest / 'result.json').write_text(
        json.dumps(witnesses, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )
    print(f'隔离试写并回读 {len(witnesses)} 处名称')


if __name__ == '__main__':
    main()

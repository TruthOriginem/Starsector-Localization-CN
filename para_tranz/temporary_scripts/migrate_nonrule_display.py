"""重放 RC9 的 32 条非规则显示译文，输出叠加在数据 v6 上的 8 个文件。"""

import argparse
import base64
import csv
import io
import json
import os
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import (
    ReviewRequired,
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.utils.mapping import PARA_TRANZ_MAP, CsvMapItem
from para_tranz.utils.util import replace_weird_chars

REPO = Path(__file__).resolve().parents[2]
LEDGER = Path(__file__).with_name('nonrule_display_rc9.tsv')
SCANNER = Path(__file__).with_name('ScanNonruleDisplay.java')
SKILLS = 'data/characters/skills/skill_data.csv'
DESCRIPTIONS = 'data/strings/descriptions.csv'
V6_COUNT = 4973
V6_CSV_COUNTS = {SKILLS: 153, DESCRIPTIONS: 1109}
COUNTS = {
    SKILLS: 5,
    DESCRIPTIONS: 12,
    'data/hullmods/FrontShieldGenerator.java': 3,
    'data/hullmods/OmniShieldEmitter.java': 3,
    'data/hullmods/SafetyOverrides.java': 3,
    'data/missions/direstraits/MissionDefinition.java': 4,
    'data/shipsystems/scripts/FortressShieldStats.java': 1,
    'data/shipsystems/scripts/MicroBurnStats.java': 1,
}
# RC8 部分 CSV 中的 CP1252 字节只用于原文比对，绝不回写到 RC9。
PUNCTUATION = {
    **str.maketrans(
        {'’': "'", '‘': "'", '“': '"', '”': '"', '–': '-', '—': '-', '…': '...'}
    ),
    0xDC91: "'",
    0xDC92: "'",
    0xDC93: '"',
    0xDC94: '"',
    0xDC96: '-',
    0xDC85: '...',
}
CONTROLS = re.compile(r'[%$^\\]')
PARAGRAPH = re.compile(r'\n[ \t]*\n')


@dataclass(frozen=True)
class Entry:
    kind: str
    path: str
    old_key: str
    anchor: str
    rc8_en: str
    rc8_zh: str
    rc9_en: str


@dataclass(frozen=True)
class JavaSlot:
    anchor: str
    start: int
    end: int
    value: str


@dataclass(frozen=True)
class JavaMethod:
    body: str
    slots: tuple[JavaSlot, ...]


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ReviewRequired(reason)


def read_ledger(file: Path) -> dict[str, list[Entry]]:
    entries: dict[str, list[Entry]] = defaultdict(list)
    keys = set()
    with file.open(encoding='utf-8', newline='') as stream:
        parser = csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        require(next(parser, []) == list(Entry.__dataclass_fields__), '证据表列名不符')
        for raw in parser:
            require(len(raw) == len(Entry.__dataclass_fields__), '证据表字段数不符')
            labels = [json.loads(value) for value in raw[4:]]
            require(all(isinstance(value, str) for value in labels), '证据表缺少文本')
            row = Entry(*raw[:4], *labels)
            require(row.path in COUNTS, f'证据表含未批准的文件：{row.path}')
            key = row.path, row.old_key
            require(key not in keys, f'证据表旧键重复：{row.old_key}')
            keys.add(key)
            if row.path in V6_CSV_COUNTS:
                columns = (
                    ('$description',) if row.path == SKILLS else ('$text1', '$text3')
                )
                require(
                    row.kind == 'csv'
                    and row.anchor == 'csv typographic only'
                    and row.old_key.startswith(f'{Path(row.path).name}#')
                    and row.old_key.endswith(columns),
                    f'CSV 显示字段不符：{row.old_key}',
                )
            else:
                require(
                    row.kind == 'java'
                    and row.rc8_en == row.rc9_en
                    and row.old_key == f'{row.path}#{json.dumps(row.rc8_en)}',
                    f'Java 旧键或原文不符：{row.old_key}',
                )
            entries[row.path].append(row)
    require(
        {path: len(rows) for path, rows in entries.items()} == COUNTS, '证据表覆盖不符'
    )
    return entries


def read_v6(batch: Path, entries: dict[str, list[Entry]]) -> dict[str, set[str]]:
    ledger = json.loads((batch / 'result.json').read_text(encoding='utf-8'))
    verified = [tuple(row[:3]) for row in ledger if row[3] == 'verified_write']
    require(len(verified) == len(set(verified)) == V6_COUNT, '不是完整的数据 v6 台账')
    by_path: dict[str, set[str]] = defaultdict(set)
    for kind, path, key in verified:
        require(path != 'data/campaign/rules.csv', 'v6 基线不能包含规则写入')
        if path in V6_CSV_COUNTS:
            require(kind == 'csv', f'v6 台账字段类型不符：{path}')
            by_path[path].add(key)
        elif path in entries:
            raise ReviewRequired(f'v6 已覆盖本批 Java 文件：{path}')
    require(
        {path: len(keys) for path, keys in by_path.items()} == V6_CSV_COUNTS,
        'v6 相关 CSV 台账覆盖不符',
    )
    for path, keys in by_path.items():
        require(
            not keys.intersection(e.old_key for e in entries[path]),
            f'与 v6 字段重叠：{path}',
        )
    return by_path


def read(path: Path) -> str:
    return path.read_bytes().decode('utf-8', errors='surrogateescape')


def raw_at(text: str, site: Site) -> str:
    return text[site.start : site.end]


def rewrite(text: str, edits: list[tuple[Site, str]]) -> str:
    written = splice(text, edits)
    offset = 0
    undo = []
    for site, new in sorted(edits, key=lambda edit: edit[0].start):
        start = site.start + offset
        undo.append((Site(start, start + len(new), new), raw_at(text, site)))
        offset += len(new) - (site.end - site.start)
    require(splice(written, undo) == text, '逆替换未逐字节还原基线')
    return written


def typography(value: str) -> str:
    return re.sub(r'[ \t\r\n]+', ' ', value.translate(PUNCTUATION)).strip()


def migrate_csv(
    path: str,
    rows: list[Entry],
    inputs: tuple[str, str, str, str],
    v6_keys: set[str],
) -> str:
    old, localized, rc9, v6 = inputs
    (item,) = (
        x for x in PARA_TRANZ_MAP if isinstance(x, CsvMapItem) and x.path == path
    )
    require(
        item.id_column_name == ('id' if path == SKILLS else ['id', 'type']),
        f'CSV ID 列变化：{path}',
    )
    source_sites, zh_sites, rc9_sites, baseline = (
        csv_sites(text, path, item) for text in inputs
    )
    require(
        rc9_sites.keys() == baseline.keys() and v6_keys <= baseline.keys(),
        f'v6 CSV 字段布局不符：{path}',
    )
    # 这些 v6 文件只在已验证字段有差异，不接受额外的非显示或布局修改。
    restored = []
    for key in v6_keys:
        require(
            key in zh_sites
            and baseline[key].value != rc9_sites[key].value
            and raw_at(v6, baseline[key]) == raw_at(localized, zh_sites[key]),
            f'v6 已验证字段与原批次旧译不符：{key}',
        )
        restored.append((baseline[key], raw_at(rc9, rc9_sites[key])))
    require(splice(v6, restored) == rc9, f'v6 除台账字段外有字节变化：{path}')

    # 和旧盘点 loader 一样，先修正 CP1252 的 CSV 引号再分列。不用此流生成输出。
    audits = tuple(
        csv_sites(replace_weird_chars(text).replace('\\n', '^n'), path, item)
        for text in (old, localized, rc9)
    )
    edits = []
    expected = {key: site.value for key, site in baseline.items()}
    for row in rows:
        key = row.old_key
        require(
            all(
                key in sites
                for sites in (*audits, source_sites, zh_sites, rc9_sites, baseline)
            ),
            f'显示字段缺失：{key}',
        )
        require(
            tuple(normalize(sites[key].value) for sites in audits)
            == (row.rc8_en, row.rc8_zh, row.rc9_en),
            f'原文或旧译不符：{key}',
        )
        source, zh, target, prev = (
            sites[key] for sites in (source_sites, zh_sites, rc9_sites, baseline)
        )
        require(
            key not in v6_keys
            and raw_at(v6, prev) == raw_at(rc9, target)
            and source.value != target.value
            and zh.value != target.value
            and typography(source.value) == typography(target.value)
            and len(PARAGRAPH.findall(normalize(source.value)))
            == len(PARAGRAPH.findall(normalize(target.value)))
            and all(
                not CONTROLS.search(value)
                for value in (source.value, target.value, zh.value)
            ),
            f'CSV 排版、占位符或基线守卫失败：{key}',
        )
        edits.append((prev, raw_at(localized, zh)))
        expected[key] = zh.value

    result = rewrite(v6, edits)
    require(
        {key: site.value for key, site in csv_sites(result, path, item).items()}
        == expected,
        f'CSV 词条回读不符：{path}',
    )
    before, after = (
        list(csv.reader(io.StringIO(text, newline=''), strict=True))
        for text in (v6, result)
    )
    require(
        [len(row) for row in before] == [len(row) for row in after],
        f'CSV 版式变化：{path}',
    )
    count = sum(
        a != b
        for x, y in zip(before, after, strict=True)
        for a, b in zip(x, y, strict=True)
    )
    require(count == len(rows), f'CSV 实际变化字段数不符：{path}')
    return result


def run_java(*args: str) -> str:
    result = subprocess.run(
        args, capture_output=True, encoding='utf-8', errors='replace', check=False
    )
    if result.returncode:
        raise ReviewRequired(f'{args[0]} 校验失败：{result.stderr.strip()}')
    return result.stdout


def compile_scanner(classes: Path) -> None:
    run_java(
        'javac',
        '-J-Dfile.encoding=UTF-8',
        '--release',
        '17',
        '-encoding',
        'UTF-8',
        '-d',
        str(classes),
        str(SCANNER),
    )


def scan_java(root: Path, paths: list[str], classes: Path) -> dict[str, JavaMethod]:
    output = run_java(
        'java',
        '-Dfile.encoding=UTF-8',
        '-cp',
        str(classes),
        SCANNER.stem,
        *(str(root / path) for path in paths),
    )
    methods: dict[str, str] = {}
    slots: dict[str, list[JavaSlot]] = defaultdict(list)
    for line in output.splitlines():
        filename, kind, *fields = [
            base64.b64decode(f, validate=True).decode('utf-8') for f in line.split('\t')
        ]
        path = Path(filename).relative_to(root).as_posix()
        if kind == 'method':
            require(
                path not in methods and len(fields) == 1,
                f'重复或无效 Java 方法：{path}',
            )
            methods[path] = fields[0]
        else:
            require(kind == 'slot' and len(fields) == 4, f'无效 Java 字面量：{path}')
            anchor, start, end, value = fields
            slots[path].append(JavaSlot(anchor, int(start), int(end), value))
    require(set(methods) == set(slots) == set(paths), 'Java 扫描文件集合不符')
    return {
        path: JavaMethod(body, tuple(slots[path])) for path, body in methods.items()
    }


def java_site(source: str, slot: JavaSlot) -> Site:
    # Javac 报 UTF-16 code-unit；与 Python 字符索引不能直接混用。
    units = source.encode('utf-16-le')
    require(0 <= slot.start < slot.end <= len(units) // 2, '无效 Java 区间')
    start, end = (
        len(units[: pos * 2].decode('utf-16-le')) for pos in (slot.start, slot.end)
    )
    return Site(start, end, slot.value)


def migrate_java(
    path: str,
    rows: list[Entry],
    texts: tuple[str, str, str],
    methods: tuple[JavaMethod, JavaMethod, JavaMethod],
) -> tuple[str, str]:
    old, zh, rc9 = methods
    is_mission = path.endswith('/MissionDefinition.java')
    require(is_mission or old.body == rc9.body, f'Java 返回语境变化：{path}')
    approved = {row.rc8_en: row for row in rows}
    require(
        len(approved) == len(old.slots) == len(zh.slots) == len(rc9.slots) == len(rows)
        and {slot.value for slot in old.slots} == approved.keys(),
        f'Java 显示字面量覆盖不符：{path}',
    )
    edits = []
    expected_method = rc9.body
    for source, translated, target in zip(old.slots, zh.slots, rc9.slots, strict=True):
        row = approved[source.value]
        require(
            source.anchor == translated.anchor == target.anchor == row.anchor
            and (source.value, translated.value, target.value)
            == (row.rc8_en, row.rc8_zh, row.rc9_en),
            f'Java 实际字面量或显示实参不符：{row.old_key}',
        )
        for value in (source.value, translated.value):
            # 唯一的百分号是任务文字的“25%”，不进入 formatter。
            require(
                not CONTROLS.search(value.replace('25%', '') if is_mission else value),
                f'Java 格式标记：{row.old_key}',
            )
        require(
            source.value.count('25%') == translated.value.count('25%'),
            f'任务百分比变化：{row.old_key}',
        )
        sites = tuple(
            java_site(text, slot)
            for text, slot in zip(texts, (source, translated, target), strict=True)
        )
        require(
            all(
                raw_at(text, site) == json.dumps(site.value, ensure_ascii=False)
                for text, site in zip(texts, sites, strict=True)
            ),
            f'Java 字面量编码或边界不符：{row.old_key}',
        )
        edits.append((sites[2], raw_at(texts[1], sites[1])))
        literal = json.dumps(target.value)
        require(
            expected_method.count(literal) == 1,
            f'Java AST 内字面量不唯一：{row.old_key}',
        )
        expected_method = expected_method.replace(
            literal, json.dumps(translated.value), 1
        )
    require(
        is_mission or zh.body == expected_method,
        f'RC8 旧译变更了 Java 返回语境：{path}',
    )
    return rewrite(texts[2], edits), expected_method


def materialize(
    old: Path,
    localized: Path,
    rc9: Path,
    v6_batch: Path,
    output: Path,
    *,
    verified_overlay: Path | None = None,
    compile_sources: bool = False,
) -> int:
    old, localized, rc9, v6_batch, output = (
        p.resolve() for p in (old, localized, rc9, v6_batch, output)
    )
    for root in (REPO, old, localized, rc9, v6_batch, verified_overlay):
        if root is not None:
            root = root.resolve()
            require(
                not output.is_relative_to(root) and not root.is_relative_to(output),
                '输出必须在仓库与输入之外',
            )
    if output.exists():
        raise FileExistsError(output)
    entries = read_ledger(LEDGER)
    v6_keys = read_v6(v6_batch, entries)
    baseline = v6_batch / 'overlay'
    files: dict[str, str] = {}
    for path in v6_keys:
        inputs = (
            read(old / path),
            read(localized / path),
            read(rc9 / path),
            read(baseline / path),
        )
        files[path] = migrate_csv(path, entries[path], inputs, v6_keys[path])
    java_paths = sorted(set(entries) - v6_keys.keys())
    for path in java_paths:
        require(not (baseline / path).exists(), f'v6 Java 路径不应存在：{path}')
    with TemporaryDirectory(prefix='rc9-nonrule-display-') as directory:
        temp = Path(directory).resolve()
        classes = temp / 'ast'
        compile_scanner(classes)
        old_methods, zh_methods, rc9_methods = (
            scan_java(root, java_paths, classes) for root in (old, localized, rc9)
        )
        expected: dict[str, str] = {}
        shadow = temp / 'shadow'
        for path in java_paths:
            methods = old_methods[path], zh_methods[path], rc9_methods[path]
            texts = read(old / path), read(localized / path), read(rc9 / path)
            files[path], expected[path] = migrate_java(
                path, entries[path], texts, methods
            )
            new_file = shadow / path
            new_file.parent.mkdir(parents=True, exist_ok=True)
            new_file.write_bytes(files[path].encode('utf-8'))
        for path, method in scan_java(shadow, java_paths, classes).items():
            require(
                method.body == expected[path]
                and [(s.anchor, s.value) for s in method.slots]
                == [(s.anchor, s.value) for s in zh_methods[path].slots],
                f'Java 试写后 AST 或实参不符：{path}',
            )
        if compile_sources:
            classpath = os.pathsep.join(str(path) for path in sorted(rc9.glob('*.jar')))
            for root, name in ((rc9, 'original'), (shadow, 'localized')):
                run_java(
                    'javac',
                    '-J-Dfile.encoding=UTF-8',
                    '--release',
                    '17',
                    '-encoding',
                    'UTF-8',
                    '-proc:none',
                    '-cp',
                    classpath,
                    '-d',
                    str(temp / name),
                    *(str(root / path) for path in java_paths),
                )

    encoded = {
        path: text.encode('utf-8', errors='surrogateescape')
        for path, text in files.items()
    }
    if verified_overlay is not None:
        for path, data in encoded.items():
            require(
                data == (verified_overlay / path).read_bytes(),
                f'与已验证输出字节不符：{path}',
            )
    # 仅在所有守卫通过后创建补充 overlay。不改 v6 的任何文件。
    output.mkdir(exist_ok=False)
    for path, data in sorted(encoded.items()):
        target = output / 'overlay' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        require(target.read_bytes() == data, f'文件回读不一致：{path}')
    report = [
        [row.kind, row.path, row.old_key, 'verified_write']
        for rows in entries.values()
        for row in rows
    ]
    (output / 'result.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )
    return len(report)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path, help='RC8 原文目录')
    parser.add_argument('localized', type=Path, help='RC8 旧译目录')
    parser.add_argument('rc9', type=Path, help='RC9 原版 starsector-core')
    parser.add_argument(
        'v6_batch', type=Path, help='数据 v6 批次目录，包含 result.json 和 overlay/'
    )
    parser.add_argument('output', type=Path, help='仓库及各输入之外尚不存在的目录')
    parser.add_argument(
        '--verified-overlay', type=Path, help='可选：与已核验的 8 个文件逐字节对比'
    )
    parser.add_argument(
        '--compile',
        action='store_true',
        help='用 RC9 原版依赖编译原文和试写 Java，不运行游戏',
    )
    args = parser.parse_args()
    try:
        count = materialize(
            args.old,
            args.localized,
            args.rc9,
            args.v6_batch,
            args.output,
            verified_overlay=args.verified_overlay,
            compile_sources=args.compile,
        )
    except (OSError, ValueError, csv.Error, KeyError, TypeError) as exc:
        parser.exit(1, f'停止生成：{exc}\n')
    print(f'基于数据 v6 写入并回读 {count} 条非规则译文：{args.output / "overlay"}')


if __name__ == '__main__':
    main()

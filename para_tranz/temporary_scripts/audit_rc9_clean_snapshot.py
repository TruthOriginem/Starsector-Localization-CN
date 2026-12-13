"""只读核对 Windows RC9 首次非 Jar 导出，不判定译审或写入许可。"""

import argparse
import json
import logging
import sys
from collections import Counter
from collections.abc import Iterable
from contextlib import ExitStack
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.java_loader.java_file import JavaSourceFile
from para_tranz.json_loader.json_file import JsonFile
from para_tranz.txt_loader.txt_file import TxtFile
from para_tranz.utils.mapping import (
    PARA_TRANZ_MAP,
    CsvMapItem,
    JarMapItem,
    JavaMapItem,
    JsonMapItem,
    ParaTranzMapItem,
    TxtMapItem,
)
from para_tranz.utils.util import DataFile

# 固定当前映射范围，避免少挂一个目录时将两个不完整的输入判为相同。
SOURCE_COUNTS = {'csv': 16, 'json': 644, 'java': 66, 'txt': 20}
RULES = Path('data/campaign/rules.csv')
RC8_RULES = Path(__file__).resolve().parents[2] / 'original' / RULES
RULE_COUNTS = (9749, 10627, 199)  # RC8、RC9 有效 ID 数，同 ID 脚本改源数
GROUPS = 100
TERMS = 25_324
FIELDS = ('key', 'original', 'translation', 'stage', 'context')
type Snapshot = dict[str, dict[str, dict]]


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('JSON 存在重复属性')
    return obj


def _index(rows: list, group: str) -> dict[str, dict]:
    if not isinstance(rows, list):
        raise ValueError(f'{group} 需要词条数组')
    result = {}
    for number, row in enumerate(rows, 1):
        if (
            not isinstance(row, dict)
            or set(row) != set(FIELDS)
            or any(type(row[f]) is not (int if f == 'stage' else str) for f in FIELDS)
            or not row['key']
        ):
            raise ValueError(f'{group} 第 {number} 条字段或类型异常')
        if row['key'] in result:
            raise ValueError(f'{group} 重复词条：{row["key"]}')
        result[row['key']] = row
    return result


def _files(root: Path) -> Iterable[Path]:
    for child in root.iterdir():
        if child.is_symlink() or child.is_junction():
            raise ValueError(f'输入不接受链接：{child}')
        if child.is_dir():
            yield from _files(child)
        elif child.is_file():
            yield child
        else:
            raise ValueError(f'输入不是普通文件：{child}')


def compare_snapshot(expected: Snapshot, snapshot: Path) -> list[dict]:
    """严格比较导出 JSON，不经 String 二次规范化或将缺失字段补默认值。"""
    if not expected or not all(expected.values()):
        raise ValueError('参考快照或分组为空')
    for group, terms in expected.items():
        if not isinstance(terms, dict) or _index(list(terms.values()), group) != terms:
            raise ValueError(f'{group} 参考词条索引不一致')
    if snapshot.is_symlink() or snapshot.is_junction() or not snapshot.is_dir():
        raise ValueError('需要独立的快照目录')
    paths = {p.relative_to(snapshot).as_posix(): p for p in _files(snapshot)}
    changes = []
    for group in sorted(expected.keys() | paths.keys()):
        if group not in expected or group not in paths:
            reason = 'missing_file' if group not in paths else 'extra_file'
            changes.append({'file': group, 'reason': reason})
            continue
        try:
            rows = json.loads(
                paths[group].read_text(encoding='utf-8'),
                object_pairs_hook=_unique_object,
            )
        except ValueError as exc:
            raise ValueError(f'{group}: {exc}') from exc
        actual = _index(rows, group)
        wanted = expected[group]
        for key in sorted(actual.keys() | wanted.keys()):
            if key not in actual or key not in wanted:
                reason = 'missing_key' if key not in actual else 'extra_key'
                changes.append({'file': group, 'key': key, 'reason': reason})
                continue
            fields = [f for f in FIELDS if actual[key][f] != wanted[key][f]]
            if fields:
                changes.append({'file': group, 'key': key, 'fields': fields})
    return changes


def _check_scripts(table: CsvFile) -> None:
    """即使快照与候选同时污染，也拒绝把改源脚本原样退回 RC8。"""
    old = CsvFile.load_csv(RC8_RULES, 'id')[2]
    current = table.original_id_data
    changed = {
        key
        for key in old.keys() & current.keys()
        if old[key]['script'] != current[key]['script']
    }
    if (len(old), len(current), len(changed)) != RULE_COUNTS:
        raise ValueError('RC8 / RC9 规则范围或同 ID 改源脚本数变化')
    for key in sorted(changed):
        if table.translation_id_data[key]['script'] == old[key]['script']:
            raise ValueError(f'改源脚本退回 RC8：{key[0]}')


class _RejectWarning(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        raise ValueError(f'{record.name} 提取告警：{record.getMessage()}')


def _loader(item: ParaTranzMapItem, path: Path, src: Path, dst: Path) -> DataFile:
    if isinstance(item, CsvMapItem):
        table = CsvFile(
            path, item.id_column_name, set(item.text_column_names), src, dst
        )
        if list(table.original_id_data) != list(table.translation_id_data):
            raise ValueError(f'CSV 有效行 ID 或顺序变化：{path}')
        if path == RULES:
            _check_scripts(table)
        return table
    if isinstance(item, JavaMapItem):
        java = JavaSourceFile(
            path, item.include_strings, original_path=src, translation_path=dst
        )
        if len(java.original_literals) != len(java.translation_literals):
            raise ValueError(f'Java 字符串数量变化：{path}')
        return java
    if isinstance(item, JsonMapItem):
        obj = JsonFile(path, item.text_paths, src, dst)
        if obj._original_root is None or obj._translation_root is None:
            raise ValueError(f'无法解析 JSON：{path}')
        return obj
    if isinstance(item, TxtMapItem):
        text = TxtFile(path, src, dst)
        if text._original_text is None or text._translation_text is None:
            raise ValueError(f'无法读取文本：{path}')
        return text
    raise ValueError(f'未知映射类型：{item.type}')


def _input(root: Path, relative: Path) -> Path:
    path = root / relative
    if (
        relative.anchor
        or '..' in relative.parts
        or not path.is_file()
        or path.resolve(strict=True) != path
    ):
        raise ValueError(f'输入缺失或路径异常：{path}')
    return path


def extract(core: Path, candidate: Path, items: Iterable[ParaTranzMapItem]) -> Snapshot:
    """用给定原版展开 glob；仅读 get_strings，不从已有输出继承 stage。"""
    # 正常导出允许部分映射告警后继续；核对不能接受这些跳过。
    with ExitStack() as stack:
        reject = _RejectWarning(logging.WARNING)
        for cls in (CsvFile, JsonFile, TxtFile, JavaSourceFile):
            cls.logger.addHandler(reject)
            stack.callback(cls.logger.removeHandler, reject)
        return _extract(core, candidate, items)


def _extract(
    core: Path, candidate: Path, items: Iterable[ParaTranzMapItem]
) -> Snapshot:
    grouped: dict[str, list] = {}
    seen: set[Path] = set()
    counts = Counter()
    for item in items:
        if isinstance(item, JarMapItem):
            continue
        pattern = Path(item.path)
        if pattern.anchor or '..' in pattern.parts:
            raise ValueError(f'非相对映射：{item.path}')
        paths = (
            [p.relative_to(core) for p in sorted(core.glob(item.path))]
            if '*' in item.path or '?' in item.path
            else [pattern]
        )
        if not paths:
            raise ValueError(f'映射没有命中：{item.path}')
        for path in paths:
            if path in seen:
                raise ValueError(f'重复输入：{path}')
            seen.add(path)
            counts[item.type] += 1
            source = _input(core, path)
            target = _input(candidate, path)
            loader = _loader(item, path, source, target)
            if loader.original_path != source or loader.translation_path != target:
                raise ValueError(f'读取路径与指定输入不符：{path}')
            shared = (
                item.combined_output
                if isinstance(item, (TxtMapItem, JsonMapItem))
                else None
            )
            group = Path(shared) if shared else path.with_suffix('.json')
            if group.anchor or '..' in group.parts or group.suffix != '.json':
                raise ValueError(f'快照分组路径异常：{group}')
            for term in loader.get_strings():
                if term.original or loader.export_empty_strings:
                    grouped.setdefault(group.as_posix(), []).append(term.as_dict())
    for file in _files(candidate):
        if file.relative_to(candidate) not in seen:
            raise ValueError(f'候选目录存在映射外文件：{file}')
    if counts != SOURCE_COUNTS:
        raise ValueError(f'RC9 映射范围变化：{dict(counts)}')
    result = {group: _index(rows, group) for group, rows in grouped.items()}
    if len(result) != GROUPS or sum(map(len, result.values())) != TERMS:
        raise ValueError('RC9 导出分组或词条总数变化，请复核版本与映射')
    return result


def audit(core: Path, candidate: Path, snapshot: Path) -> dict:
    for directory in (core, candidate, snapshot):
        if not directory.is_dir() or directory.is_symlink() or directory.is_junction():
            raise ValueError(f'需要非链接目录：{directory}')
    roots = [p.resolve(strict=True) for p in (core, candidate, snapshot)]
    if any(
        a.is_relative_to(b)
        for i, a in enumerate(roots)
        for j, b in enumerate(roots)
        if i != j
    ):
        raise ValueError('三个输入目录必须相互独立')
    expected = extract(roots[0], roots[1], PARA_TRANZ_MAP)
    differences = compare_snapshot(expected, snapshot)
    return {
        'groups': len(expected),
        'terms': sum(map(len, expected.values())),
        'differences': differences,
        'authorizeWrite': False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('core', 'candidate', 'snapshot'):
        parser.add_argument('--' + name, type=Path, required=True)
    try:
        report = audit(**vars(parser.parse_args()))
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(report['differences']))


if __name__ == '__main__':
    sys.exit(main())

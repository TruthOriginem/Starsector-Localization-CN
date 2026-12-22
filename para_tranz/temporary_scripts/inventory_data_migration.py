"""Build a read-only inventory from the RC8 mappings and a clean RC9 input."""

import argparse
import importlib
import json
import logging
import re
import warnings
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from para_tranz.json_loader.json_file import JsonFile
from para_tranz.para_tranz_script import _LOADER_MAP
from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate
from para_tranz.utils.util import DataFile


def read_tables(
    original: Path, localized: Path
) -> tuple[dict[str, DataFile], set[Path]]:
    files: dict[str, DataFile] = {}
    problems: set[Path] = set()
    parse_file = JsonFile._parse_file

    def checked_parse(loader: JsonFile, path: Path):
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter('always')
            value = parse_file(loader, path)
        if path.is_file() and (value is None or notices):
            problems.add(path)
        return value

    with ExitStack() as stack:
        stack.enter_context(patch('para_tranz.utils.util.ORIGINAL_PATH', original))
        stack.enter_context(patch('para_tranz.utils.util.TRANSLATION_PATH', localized))
        stack.enter_context(patch.object(JsonFile, '_parse_file', checked_parse))
        for kind, cls in _LOADER_MAP.items():
            if kind == 'jar':
                continue
            module = importlib.import_module(cls.__module__)
            if hasattr(module, 'ORIGINAL_PATH'):
                stack.enter_context(patch.object(module, 'ORIGINAL_PATH', original))
            for source in cls.load_files_from_config():
                if not source.original_path.is_file():
                    continue
                name = source.path.as_posix()
                if name in files:
                    raise ValueError(f'文件重复映射：{name}')
                files[name] = source
    return files, problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('old', 'translation', 'target', 'output'):
        parser.add_argument(name, type=lambda p: Path(p).resolve())
    args = parser.parse_args()
    if any(
        args.output.is_relative_to(root)
        for root in (args.old, args.translation, args.target)
    ):
        parser.error('输出必须在所有源树之外')
    logging.basicConfig(level=logging.ERROR)
    old, old_warnings = read_tables(args.old, args.translation)
    new, new_warnings = read_tables(args.target, args.target)
    warnings_at = old_warnings | new_warnings
    kinds: dict[type[DataFile], str] = {cls: key for key, cls in _LOADER_MAP.items()}
    by_file = defaultdict(Counter)
    results = []
    differences = []
    for path, source in old.items():
        kind = kinds[type(source)]
        dest = new.get(path)
        target_strings = dest.get_strings() if dest is not None else []
        targets = {string.key: string for string in target_strings}
        if len(targets) != len(target_strings):
            raise ValueError(f'新版字符串键重复：{path}')
        same_file = (
            dest is not None
            and source.original_path.read_bytes() == dest.original_path.read_bytes()
        )
        platform = (
            {row.key: row for row in DataFile.read_json_strings(source.para_tranz_path)}
            if source.para_tranz_path.is_file()
            else {}
        )
        for row in source.get_strings():
            previous = platform.get(row.key)
            if (
                previous
                and previous.stage > 0
                and previous.translation not in ('', previous.original, row.translation)
            ):
                differences.append([path, previous.as_dict(), row.translation])
            if not row.translation or row.translation == row.original:
                continue
            target = targets.get(row.key)
            if (
                source.original_path in warnings_at
                or source.translation_path in warnings_at
                or (dest is not None and dest.original_path in warnings_at)
            ):
                status = 'review_parse_warning'
            elif target is None:
                status = 'missing_key' if dest is not None else 'missing_file'
            elif row.original != target.original:
                status = 'changed_source'
            elif same_file:
                status = 'unchanged_file_candidate'
            elif path == RULES and row.key.endswith(('$options', '$script')):
                status = 'review_rule_action_or_markup'
            elif kind == 'java' or (kind == 'json' and re.search(r'\[\d+\]', row.key)):
                status = 'review_positional_anchor'
            else:
                status = 'same_key_same_source_candidate'
            by_file[path][status] += 1
            results.append(
                Candidate(
                    kind,
                    path,
                    row.key,
                    status,
                    row.original,
                    row.translation,
                    target.original if target else None,
                )
            )
    args.output.mkdir(exist_ok=False)
    for filename, data in (
        (
            'data-audit.json',
            [
                [
                    row.kind,
                    row.path,
                    row.key,
                    row.status,
                    row.source,
                    row.translation,
                    row.target,
                ]
                for row in results
            ],
        ),
        ('data-by-file.json', by_file),
        ('data-platform-differences.json', differences),
    ):
        (args.output / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
    print(
        f'{len(old)} RC8 文件，{len(new)} RC9 文件，{len(results)} 条旧译；'
        f'本地平台快照差异：{len(differences)}'
    )
    print(Counter(row.status for row in results))


if __name__ == '__main__':
    main()

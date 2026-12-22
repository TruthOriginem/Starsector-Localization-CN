"""使用显式原版、快照和输出目录处理非 Jar 词条。"""

import json
from collections import defaultdict
from pathlib import Path, PurePosixPath

from para_tranz.config import text_context
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.java_loader.java_file import JavaSourceFile
from para_tranz.json_loader.json_file import JsonFile, _parse_path_segments
from para_tranz.txt_loader.txt_file import TxtFile
from para_tranz.utils.util import DataFile, String
from ss_tool import intel_tags, settings, unidentified_vessel
from ss_tool.values import has_translation


def _mapping(repo):
    data = json.loads(
        (repo / 'para_tranz/para_tranz_map.json').read_text(encoding='utf-8')
    )
    return [x for x in data if x['type'] in ('csv', 'json', 'java', 'txt')]


def _path(value):
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or any(x in ('..', '.') for x in path.parts)
        or '\\' in value
        or ':' in value
    ):
        raise ValueError(f'非法映射路径：{value}')
    return path


def text_inputs(repo: Path) -> list[str]:
    """返回原版相对路径模式；通配模式须按可信原版清单展开校验。"""
    return sorted(
        {'starsector-core/' + str(_path(x['path'])) for x in _mapping(Path(repo))}
    )


def _files(repo, game, target, *, include_intel_tags=True):
    root = game / 'starsector-core'
    for item in _mapping(repo):
        pattern = str(_path(item['path']))
        if any(c in pattern for c in '*?['):
            paths = sorted(p for p in root.glob(pattern) if p.is_file())
            if not paths:
                raise ValueError(f'原版路径未匹配任何文件：{pattern}')
        else:
            paths = [root / pattern]
        for source in paths:
            if not source.is_file():
                raise FileNotFoundError(f'缺少原版文件：{source}')
            rel = source.relative_to(root)
            if not (target / rel).is_file():
                raise FileNotFoundError(f'缺少译文基底：{target / rel}')
            out = str(
                _path(
                    item.get('combined_output') or rel.with_suffix('.json').as_posix()
                )
            )
            kwargs = dict(path=rel, original_path=source, translation_path=target / rel)
            if item['type'] == 'csv':
                obj = CsvFile(
                    **kwargs,
                    id_column_name=item['id_column_name'],
                    text_column_names=set(item['text_column_names']),
                )
            elif item['type'] == 'json':
                for expression in item['text_paths']:
                    _parse_path_segments(expression)
                loader = (
                    intel_tags.IntelTagFile
                    if include_intel_tags and rel.as_posix() == intel_tags.PATH
                    else JsonFile
                )
                obj = loader(**kwargs, text_paths=item['text_paths'])
                if obj._original_root is None or obj._translation_root is None:
                    raise ValueError(f'无法解析文件：{rel}')
            elif item['type'] == 'java':
                obj = JavaSourceFile(
                    **kwargs, include_strings=item.get('include_strings', [])
                )
                literals = {literal.value for literal in obj.original_literals}
                missing = obj.map_item.get_include_values() - literals
                if missing:
                    raise ValueError(
                        f'Java 映射原文不存在 {rel}：{sorted(missing)[:5]}'
                    )
                if not obj.translation_path.is_file():
                    raise FileNotFoundError(obj.translation_path)
            else:
                obj = TxtFile(**kwargs)
                if obj._original_text is None or obj._translation_text is None:
                    raise ValueError(f'无法读取文件：{rel}')
            yield out, obj


def _group(repo, game, target, *, include_intel_tags=True):
    """仅复核旧的纯原版提取清单时，显式关闭情报标签补项。"""
    grouped = defaultdict(list)
    for output, obj in _files(
        repo, game, target, include_intel_tags=include_intel_tags
    ):
        grouped[output].append(obj)
    return grouped


def _entries(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, list):
        raise ValueError(f'词条文件不是数组：{path}')
    result = {}
    for row in data:
        if (
            not isinstance(row, dict)
            or not all(
                isinstance(row.get(k), str)
                for k in ('key', 'original', 'translation', 'context')
            )
            or type(row.get('stage')) is not int
            or row['stage'] not in (-1, 0, 1, 2, 3, 5, 9)
        ):
            raise ValueError(f'词条字段无效：{path}')
        entry = String(
            **{
                k: row[k]
                for k in ('key', 'original', 'translation', 'stage', 'context')
            }
        )
        if entry.key in result:
            raise ValueError(f'重复词条：{entry.key}')
        result[entry.key] = entry
    return result


def _extracted(files):
    result = {}
    for obj in files:
        if isinstance(obj, JsonFile):
            for json_path, _, _, is_key in obj._iter_strings(obj._original_root):
                obj._generate_key(json_path, is_key)
        for entry in obj.get_strings():
            if not entry.original:
                continue
            if entry.key in result:
                raise ValueError(f'重复映射词条：{entry.key}')
            result[entry.key] = (obj, entry)
    return result


def _vessel_fallback(name: str, entries: dict[str, String]) -> frozenset[str]:
    if Path(name) == unidentified_vessel.SNAPSHOT and (
        unidentified_vessel.predicate(entries) == unidentified_vessel.ENGLISH.lower()
    ):
        return unidentified_vessel.KEYS
    return frozenset()


def render_texts(repo: Path, game: Path, snapshot: Path, dest: Path) -> None:
    repo, game, snapshot, dest = map(Path, (repo, game, snapshot, dest))
    if dest.resolve().is_relative_to(game.resolve()):
        raise ValueError('输出目录不能位于原版游戏目录中')
    # 构造 loader 时始终以原版作为译文基底，避免旧译文残留。
    for name, files in _group(repo, game, game / 'starsector-core').items():
        expected = _extracted(files)
        entries = _entries(snapshot / name)
        if expected.keys() != entries.keys():
            missing = sorted(expected.keys() - entries.keys())[:5]
            extra = sorted(entries.keys() - expected.keys())[:5]
            raise ValueError(f'词条清单不匹配 {name}：缺少 {missing}，多出 {extra}')
        fallback = _vessel_fallback(name, entries)
        by_file = defaultdict(list)
        for key, (obj, current) in expected.items():
            entry = entries[key]
            if entry.original != current.original:
                raise ValueError(f'词条原文不匹配：{key}')
            by_file[obj].append(
                String(
                    key,
                    current.original,
                    entry.translation
                    if key not in fallback
                    and has_translation(entry.translation, entry.stage)
                    else current.original,
                    1,
                    current.context,
                )
            )
        for obj in files:
            if obj.path.as_posix() == settings.PATH:
                stock = obj.original_path.read_bytes().decode('utf-8')
                relevant = {entry.key: entries[entry.key] for entry in by_file[obj]}
                rendered = settings.render(stock, relevant)
                target = dest / obj.path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(rendered, encoding='utf-8', newline='')
                settings.verify(stock, target.read_text(encoding='utf-8'), relevant)
                continue
            if isinstance(obj, CsvFile) and (
                obj.path.name == 'rules.csv'
                or obj.path.as_posix() == 'data/campaign/rules/askoniaCrisis2.csv'
            ):
                for entry in by_file[obj]:
                    if not entry.translation and entry.key.rsplit('$', 1)[-1] in (
                        'options',
                        'script',
                    ):
                        raise ValueError(f'剧情规则控制字段不可为空：{entry.key}')
            obj.update_strings(by_file[obj], allow_empty=True)
            actual = {s.key: s.translation for s in obj.get_strings()}
            for entry in by_file[obj]:
                rendered = (
                    obj._translation_text
                    if isinstance(obj, TxtFile)
                    else actual.get(entry.key)
                )
                if rendered != entry.translation:
                    raise ValueError(f'译文未能写入：{entry.key}')
            obj.translation_path = dest / obj.path
            if isinstance(obj, CsvFile):
                obj.translation_path.parent.mkdir(parents=True, exist_ok=True)
                obj.translation_path.write_bytes(obj._source)
            obj.save_file()
            if obj.path.as_posix() == unidentified_vessel.PATH:
                unidentified_vessel.verify(
                    obj.translation_path, unidentified_vessel.predicate(entries)
                )


def export_texts(repo: Path, game: Path, localization: Path, dest: Path) -> None:
    repo, game, localization, dest = map(Path, (repo, game, localization, dest))
    if dest.resolve().is_relative_to(game.resolve()):
        raise ValueError('输出目录不能位于原版游戏目录中')
    for name, files in _group(repo, game, localization).items():
        extracted = _extracted(files)
        old = _entries(repo / 'para_tranz/output' / name)
        if extracted.keys() != old.keys():
            missing = sorted(extracted.keys() - old.keys())[:5]
            extra = sorted(old.keys() - extracted.keys())[:5]
            raise ValueError(f'词条清单不匹配 {name}：缺少 {missing}，多出 {extra}')
        for obj in files:
            if obj.path.as_posix() == unidentified_vessel.PATH:
                unidentified_vessel.verify(
                    obj.translation_path, unidentified_vessel.predicate(old)
                )
            if obj.path.as_posix() == settings.PATH:
                relevant = {
                    key: old[key]
                    for key, (owner, _) in extracted.items()
                    if owner is obj
                }
                settings.verify(
                    obj.original_path.read_bytes().decode('utf-8'),
                    obj.translation_path.read_bytes().decode('utf-8'),
                    relevant,
                )
        fallback = _vessel_fallback(name, old)
        strings = []
        for key, (obj, entry) in extracted.items():
            previous = old[key]
            if entry.original != previous.original:
                raise ValueError(f'词条原文不匹配：{key}')
            # TxtFile 将原文副本提取为空；其他 loader 返回原文。
            rendered = (
                previous.translation
                if obj.path.as_posix() == settings.PATH
                else entry.translation
            )
            if isinstance(obj, TxtFile):
                rendered = obj._translation_text
            if rendered == entry.original and (
                key in fallback
                or not has_translation(previous.translation, previous.stage)
            ):
                entry.translation = previous.translation
            else:
                entry.translation = rendered
            entry.stage, entry.context = previous.stage, text_context(previous.context)
            strings.append(entry)
        DataFile.write_json_strings(dest / name, strings)

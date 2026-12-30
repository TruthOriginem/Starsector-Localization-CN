"""离线或从 ParaTranz 同步译文快照，并在隔离区校验与生成后原子替换。"""

from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import stat
import tempfile
import uuid
from datetime import date
from pathlib import Path
from typing import Any

from para_tranz.utils.util import String
from para_tranz.values import VALID_STAGES
from para_tranz.version import GAME_VERSION
from ss_tool import packages, quality, review_groups
from ss_tool.exclusions import load_exclusions
from ss_tool.files import (
    collect_files,
    is_reparse_point,
    temporary_root,
    unique_members,
)
from ss_tool.migration import (
    DEFAULT_RETIRED_VERSION,
    HISTORICAL_MARKER,
    HISTORICAL_PREFIX,
    RETIRED_CONTEXT_PREFIX,
    is_retired,
)
from ss_tool.paths import RepoPaths

_VERSION_RE = re.compile(r'^([0-9]+(?:\.[0-9]+)+)([a-z]?)(?:-RC([0-9]+))?$')


def _parse_game_version(text: str) -> tuple[tuple[int, ...], str, int, int] | None:
    match = _VERSION_RE.fullmatch(text.strip())
    if match is None:
        return None
    numbers = tuple(int(part) for part in match.group(1).split('.'))
    letter = match.group(2)
    if match.group(3) is None:
        return (numbers, letter, 1, 0)
    return (numbers, letter, 0, int(match.group(3)))


def _is_older_game_version(candidate: str, current_version: str) -> bool:
    parsed_candidate = _parse_game_version(candidate)
    parsed_current = _parse_game_version(current_version)
    if parsed_candidate is None or parsed_current is None:
        return False
    return parsed_candidate < parsed_current


def _is_retired_old_context(context: str, current_version: str = GAME_VERSION) -> bool:
    """按 migration 规范判断 context 是否标注退役且仅注明旧版游戏版本。"""
    retired_lines = [
        stripped
        for line in context.splitlines()
        if (stripped := line.strip()).startswith(
            (RETIRED_CONTEXT_PREFIX, HISTORICAL_PREFIX)
        )
    ]
    if any(line.startswith(HISTORICAL_PREFIX) for line in retired_lines):
        return retired_lines == [HISTORICAL_MARKER] and _is_older_game_version(
            DEFAULT_RETIRED_VERSION, current_version
        )
    return bool(retired_lines) and all(
        _is_older_game_version(
            stripped.removeprefix(RETIRED_CONTEXT_PREFIX).strip(),
            current_version,
        )
        for stripped in retired_lines
    )


def _read_json_list(path: Path) -> list[dict[str, Any]]:
    try:
        raw = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f'读取词条文件失败 {path}：{exc}') from exc
    try:
        data = json.loads(raw, object_pairs_hook=unique_members)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f'解析词条 JSON 失败 {path}：{exc}') from exc
    if not isinstance(data, list):
        raise ValueError(f'词条文件顶层必须是 JSON 数组：{path}')
    for idx, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f'{path}: 第 {idx} 项必须是 JSON 对象')
    return data


def _load_baseline(baseline_dir: Path) -> dict[str, dict[str, str]]:
    baseline_files = collect_files(baseline_dir, '基准词条目录')
    if not baseline_files:
        raise ValueError(f'基准词条目录为空：{baseline_dir}')
    manifest: dict[str, dict[str, str]] = {}
    for rel, path in sorted(baseline_files.items()):
        if path.suffix != '.json':
            raise ValueError(f'基准词条目录包含非 JSON 文件：{rel}')
        rows = _read_json_list(path)
        originals: dict[str, str] = {}
        for idx, row in enumerate(rows, 1):
            key = row.get('key')
            original = row.get('original')
            if not isinstance(key, str) or not key:
                raise ValueError(f'基准文件 {rel} 第 {idx} 项缺少有效的字符串 key')
            if not isinstance(original, str):
                raise ValueError(f'基准文件 {rel} 词条 {key!r} 缺少字符串 original')
            if key in originals:
                raise ValueError(f'基准文件 {rel} 存在重复 key：{key!r}')
            originals[key] = original
        manifest[rel] = originals
    return manifest


def _validate_row_fields(
    rel: str,
    idx: int,
    row: dict[str, Any],
    seen_keys: set[str],
    seen_ids: set[int | str],
) -> str:
    key = row.get('key')
    original = row.get('original')
    translation = row.get('translation')
    stage = row.get('stage')
    if not isinstance(key, str) or not key:
        raise ValueError(f'{rel}: 第 {idx} 项缺少有效的字符串 key')
    if key in seen_keys:
        raise ValueError(f'{rel}: 存在重复词条 key：{key!r}')
    seen_keys.add(key)

    if not isinstance(original, str):
        raise ValueError(f'{rel}: 词条 {key!r} 的 original 必须是字符串')
    if not isinstance(translation, str):
        raise ValueError(f'{rel}: 词条 {key!r} 的 translation 必须是字符串')
    if type(stage) is not int or stage not in VALID_STAGES:
        raise ValueError(f'{rel}: 词条 {key!r} 的 stage 无效：{stage!r}')
    if 'context' in row and not isinstance(row['context'], str):
        raise ValueError(f'{rel}: 词条 {key!r} 的 context 必须是字符串')
    if 'id' in row and row['id'] is not None:
        row_id = row['id']
        if isinstance(row_id, bool) or not isinstance(row_id, (int, str)):
            raise ValueError(f'{rel}: 词条 {key!r} 的 id 类型非法：{row_id!r}')
        if row_id in seen_ids:
            raise ValueError(f'{rel}: 存在重复词条 id：{row_id!r}')
        seen_ids.add(row_id)
    return key


def _validate_and_filter_file(
    rel: str,
    path: Path,
    expected: dict[str, str] | None,
    current_version: str,
    exclusions: dict[str, frozenset[str]],
    project: int = review_groups.DEFAULT_PROJECT,
) -> list[dict[str, Any]]:
    excluded = exclusions.get(rel, frozenset())
    rows = _read_json_list(path)
    if expected is None and not rows:
        raise ValueError(f'输入包含空的意外词条文件：{rel}')

    seen_keys: set[str] = set()
    seen_ids: set[int | str] = set()
    active_rows: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, 1):
        key = _validate_row_fields(rel, idx, row, seen_keys, seen_ids)
        context = row.get('context', '')
        retired_old = _is_retired_old_context(context, current_version)
        if not retired_old and key in excluded:
            raise ValueError(f'{rel}: 当前版本已排除的词条仍在输入中：{key!r}')
        if any(line.strip() == HISTORICAL_MARKER for line in context.splitlines()):
            jar = key.split('#', 1)[0].split(':', 1)[0]
            if not jar.endswith('.jar') or rel != jar.removesuffix('.jar') + '.json':
                raise ValueError(f'{rel}: 历史退役键与 Jar 不匹配：{key!r}')
        if expected is not None and key in expected:
            if is_retired(row):
                raise ValueError(f'{rel}: 当前有效词条不应标记为退役：{key!r}')
            if row['original'] != expected[key]:
                raise ValueError(f'{rel}: 词条原文与当前清单不匹配：{key!r}')
            active = dict(row)
            if rel.startswith('data/'):
                active['context'] = review_groups.render_text(
                    rel, key, context, project
                )
            else:
                # Jar 词条不经过非 Jar 渲染器，也须在联审回退前检查译文。
                quality.check_entry(
                    String(key, row['original'], row['translation'], row['stage'])
                )
            active_rows.append(active)
        elif not retired_old:
            if expected is None:
                raise ValueError(f'意外文件 {rel} 包含未退役或版本无效的词条：{key!r}')
            raise ValueError(f'{rel}: 包含未在当前清单中的意外词条：{key!r}')

    if expected is not None:
        missing = expected.keys() - seen_keys
        if missing:
            sample = ', '.join(sorted(missing)[:3])
            raise ValueError(
                f'{rel}: 缺少 {len(missing)} 个当前清单词条（例如：{sample}）'
            )
        active_rows.sort(key=lambda item: item['key'])
    return active_rows


def _prepare_snapshot(
    input_dir: Path,
    manifest: dict[str, dict[str, str]],
    dest_snapshot: Path,
    exclusions: dict[str, frozenset[str]],
    project: int = review_groups.DEFAULT_PROJECT,
) -> int:
    input_files = collect_files(input_dir, '输入词条目录')
    missing_files = manifest.keys() - input_files.keys()
    if missing_files:
        sample = ', '.join(sorted(missing_files)[:3])
        raise ValueError(f'输入缺少 {len(missing_files)} 个词条文件（例如：{sample}）')
    extra_files = sorted(input_files.keys() - manifest.keys())
    for rel in extra_files:
        extra_path = input_files[rel]
        if extra_path.suffix != '.json':
            raise ValueError(f'输入包含非 JSON 意外文件：{rel}')
        _validate_and_filter_file(rel, extra_path, None, GAME_VERSION, exclusions)

    dest_snapshot.mkdir(parents=True, exist_ok=True)
    count = 0
    for rel, expected in manifest.items():
        active_rows = _validate_and_filter_file(
            rel,
            input_files[rel],
            expected,
            GAME_VERSION,
            exclusions,
            project,
        )
        count += len(active_rows)
        out_path = dest_snapshot / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(active_rows, ensure_ascii=False, indent=4)
        with out_path.open('w', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
    return count


def _handle_remove_readonly(func: Any, path: str, exc: BaseException) -> None:
    if isinstance(exc, PermissionError):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
            return
        except OSError:
            pass
    raise exc


def _rmtree(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, onexc=_handle_remove_readonly)


def _replace_dir(src: Path, dst: Path) -> None:
    src.replace(dst)


def _assemble_localization(
    repo_localization: Path,
    texts_dest: Path,
    staged_localization: Path,
) -> None:
    collect_files(texts_dest, '渲染输出目录')
    if repo_localization.exists():
        collect_files(repo_localization, '现有汉化目录')
        shutil.copytree(repo_localization, staged_localization, symlinks=False)
        shutil.copytree(
            texts_dest, staged_localization, dirs_exist_ok=True, symlinks=False
        )
    else:
        shutil.copytree(texts_dest, staged_localization, symlinks=False)


def _update_localization_version(
    staged_localization: Path, *, update_version: bool = True
) -> None:
    path = staged_localization / 'localization_version.json'
    try:
        info = json.loads(
            path.read_text(encoding='utf-8'), object_pairs_hook=unique_members
        )
        version, _ = packages.validate_metadata(info, 'master')
    except (OSError, ValueError) as exc:
        raise ValueError(f'无法读取汉化版本信息 {path}：{exc}') from exc

    if not update_version:
        return
    today = date.today().strftime('%Y.%m.%d')
    if version == today:
        return
    info['version'] = today
    path.write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )


def _commit_directories(
    staged_snapshot: Path,
    target_snapshot: Path,
    staged_localization: Path,
    target_localization: Path,
) -> None:
    token = uuid.uuid4().hex[:12]
    next_snapshot = (
        target_snapshot.parent / f'.sync-next-{target_snapshot.name}-{token}'
    )
    next_localization = (
        target_localization.parent / f'.sync-next-{target_localization.name}-{token}'
    )
    snap_backup = target_snapshot.parent / f'.sync-bak-{target_snapshot.name}-{token}'
    loc_backup = (
        target_localization.parent / f'.sync-bak-{target_localization.name}-{token}'
    )

    snap_backed_up = False
    snap_moved_new = False
    loc_backed_up = False
    loc_moved_new = False
    committed = False

    try:
        shutil.copytree(staged_snapshot, next_snapshot, symlinks=False)
        shutil.copytree(staged_localization, next_localization, symlinks=False)

        if target_snapshot.exists():
            _replace_dir(target_snapshot, snap_backup)
            snap_backed_up = True
        _replace_dir(next_snapshot, target_snapshot)
        snap_moved_new = True

        if target_localization.exists():
            _replace_dir(target_localization, loc_backup)
            loc_backed_up = True
        _replace_dir(next_localization, target_localization)
        loc_moved_new = True

        committed = True
    except BaseException:
        if not committed:
            if (
                loc_moved_new
                and target_localization.exists()
                and not next_localization.exists()
            ):
                _replace_dir(target_localization, next_localization)
            if (
                loc_backed_up
                and loc_backup.exists()
                and not target_localization.exists()
            ):
                _replace_dir(loc_backup, target_localization)
            if (
                snap_moved_new
                and target_snapshot.exists()
                and not next_snapshot.exists()
            ):
                _replace_dir(target_snapshot, next_snapshot)
            if snap_backed_up and snap_backup.exists() and not target_snapshot.exists():
                _replace_dir(snap_backup, target_snapshot)
        raise
    finally:
        _rmtree(next_snapshot)
        _rmtree(next_localization)
        if committed:
            _rmtree(snap_backup)
            _rmtree(loc_backup)


def sync(
    repo: Path,
    game: Path,
    source: Path | None = None,
    *,
    project: int | None = None,
    update_version: bool = True,
) -> None:
    """在隔离目录校验与生成全部同步产物，成功后一并替换工作区目录。"""
    repo_root = Path(repo)
    game_root = Path(game)
    if is_reparse_point(repo_root) or not repo_root.is_dir():
        raise ValueError(f'仓库目录不存在或无效：{repo_root}')
    if is_reparse_point(game_root) or not game_root.is_dir():
        raise ValueError(f'原版游戏目录不存在或无效：{game_root}')

    repo_root = repo_root.resolve()
    game_root = game_root.resolve()
    temp = temporary_root(repo_root, game_root)
    paths = RepoPaths(repo_root)
    target_snapshot = paths.snapshot
    target_localization = paths.localization
    exclusions = load_exclusions(paths.exclusions)
    manifest = _load_baseline(target_snapshot)

    source_dir: Path | None = None
    if source is not None:
        raw_source = Path(source)
        if is_reparse_point(raw_source) or not raw_source.is_dir():
            raise ValueError(f'离线词条目录不存在或无效：{raw_source}')
        source_dir = raw_source.resolve()

    with tempfile.TemporaryDirectory(prefix='ss-sync-', dir=temp) as tmp:
        work_root = Path(tmp)
        link_project = review_groups.DEFAULT_PROJECT
        if source_dir is None:
            from para_tranz.utils.paratranz_api import download_paratranz_export
            from ss_tool.download_credentials import load_download_credentials

            configured, api_key = load_download_credentials(paths.env)
            link_project = project or configured or link_project

            input_dir = work_root / 'download'
            input_dir.mkdir()
            if not download_paratranz_export(
                dest=input_dir, configured=configured, api_key=api_key, project=project
            ):
                raise RuntimeError('从 ParaTranz 平台下载词条导出失败')
        else:
            print(
                f'离线同步：{source_dir}，校验通过后将更新本地快照和汉化文本。',
                flush=True,
            )
            input_dir = source_dir

        staged_snapshot = work_root / 'snapshot'
        count = _prepare_snapshot(
            input_dir, manifest, staged_snapshot, exclusions, link_project
        )
        print(
            f'已核对 {len(manifest)} 个有效文件、{count:,} 条词条，'
            '正在校验 Jar 并生成汉化文本…',
            flush=True,
        )

        jars_work = work_root / 'jars_work'
        jars_work.mkdir()
        texts_dest = work_root / 'texts_dest'
        texts_dest.mkdir()

        jars = importlib.import_module('ss_tool.jars')
        texts = importlib.import_module('ss_tool.texts')
        jars.validate_jars(repo_root, staged_snapshot, jars_work)
        jars.refresh_contexts(
            repo_root, staged_snapshot, jars_work, project=link_project
        )
        texts.render_texts(repo_root, game_root, staged_snapshot, texts_dest)

        staged_localization = work_root / 'localization'
        _assemble_localization(target_localization, texts_dest, staged_localization)
        _update_localization_version(staged_localization, update_version=update_version)

        _commit_directories(
            staged_snapshot,
            target_snapshot,
            staged_localization,
            target_localization,
        )

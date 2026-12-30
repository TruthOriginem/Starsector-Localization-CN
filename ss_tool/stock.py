"""外置原版游戏目录解析、清单生成与完整性校验。"""

from __future__ import annotations

import argparse
import hashlib
import json
import ntpath
import os
import re
import stat
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from typing import Any

from para_tranz.version import GAME_VERSION as GAME_VERSION
from ss_tool.paths import PLATFORM, RepoPaths

HASH_ALGORITHM = 'sha256'
MANIFEST_FORMAT = 'starsector-stock-manifest'
SCHEMA_VERSION = 1

TREE_HASH_DOMAIN = b'Starsector original game tree v1\0'
FILE_ATTRIBUTE_REPARSE_POINT = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)
HASH_CHUNK_SIZE = 1024 * 1024
_SHA256_RE = re.compile(r'^[0-9a-f]{64}\Z')
_UNQUOTED_COMMENT_RE = re.compile(r'\s+#.*$')


class StockError(RuntimeError):
    """原版游戏目录解析、清单校验或生成失败。"""


def _is_reparse_point(info: os.stat_result) -> bool:
    return bool(getattr(info, 'st_file_attributes', 0) & FILE_ATTRIBUTE_REPARSE_POINT)


def _check_path(path: Path) -> os.stat_result:
    try:
        info = path.lstat()
    except OSError as exc:
        raise StockError(f'无法读取路径：{path}（{exc}）') from exc
    if stat.S_ISLNK(info.st_mode) or _is_reparse_point(info):
        raise StockError(f'不允许符号链接或重解析点：{path}')
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise StockError(f'不支持的文件类型：{path}')
    return info


def _check_ancestors(path: Path) -> None:
    for part in (path, *path.parents):
        info = _check_path(part)
        if not stat.S_ISDIR(info.st_mode):
            raise StockError(f'原版游戏路径及其父级必须是目录：{part}')


def _parse_env_value(raw: str, *, allow_inline_comment: bool) -> str:
    value = raw.strip()
    if not value:
        return ''
    if value[0] in ('"', "'"):
        quote = value[0]
        end = value.find(quote, 1)
        if end < 0:
            raise StockError('ORIGINAL_GAME_FOLDER 引号未闭合')
        trailing = value[end + 1 :].strip()
        if trailing and (not allow_inline_comment or not trailing.startswith('#')):
            raise StockError('ORIGINAL_GAME_FOLDER 引号后存在无效内容')
        return value[1:end]
    if allow_inline_comment:
        value = _UNQUOTED_COMMENT_RE.sub('', value).strip()
    return value


def _read_dotenv_game_folder(env_file: Path) -> str | None:
    try:
        info = env_file.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise StockError(f'无法读取仓库根 .env 文件（{exc}）') from exc

    if stat.S_ISLNK(info.st_mode) or _is_reparse_point(info):
        raise StockError('不允许仓库根 .env 为符号链接或重解析点')
    if not stat.S_ISREG(info.st_mode):
        raise StockError('仓库根 .env 必须是普通文件')

    try:
        content = env_file.read_text(encoding='utf-8-sig')
    except UnicodeDecodeError as exc:
        raise StockError('仓库根 .env 不是有效的 UTF-8 文本') from exc
    except OSError as exc:
        raise StockError(f'无法读取仓库根 .env 文件（{exc}）') from exc

    found: str | None = None
    for raw_line in content.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith('#') or '=' not in raw_line:
            continue
        key, _, rest = raw_line.partition('=')
        key = key.strip()
        if key.startswith(('export ', 'export\t')):
            key = key[6:].strip()
        if key != 'ORIGINAL_GAME_FOLDER':
            continue
        found = _parse_env_value(rest, allow_inline_comment=True)
        if not found:
            raise StockError('仓库根 .env 中的 ORIGINAL_GAME_FOLDER 不能为空')
    return found


def resolve_game_root(repo: Path) -> Path:
    """解析外部原版游戏根目录（进程环境变量优先，其次仓库根 .env 单项）。"""
    repo_abs = Path(os.path.abspath(Path(repo)))

    raw_env = os.environ.get('ORIGINAL_GAME_FOLDER')
    if raw_env is not None and raw_env.strip():
        configured = _parse_env_value(raw_env, allow_inline_comment=False)
        if not configured:
            raise StockError('环境变量 ORIGINAL_GAME_FOLDER 不能为空')
    else:
        configured = _read_dotenv_game_folder(RepoPaths(repo_abs).env)
        if configured is None:
            raise StockError('未配置 ORIGINAL_GAME_FOLDER（环境变量或仓库根 .env）')

    if '\0' in configured:
        raise StockError('ORIGINAL_GAME_FOLDER 包含非法空字符')

    candidate = Path(configured)
    if candidate.is_absolute():
        return Path(os.path.abspath(candidate))
    if candidate.drive or candidate.root:
        raise StockError(f'ORIGINAL_GAME_FOLDER 不是有效相对或绝对路径：{configured}')
    return Path(os.path.abspath(repo_abs / candidate))


def _validate_rel_path(rel: str, *, label: str = '相对路径') -> list[str]:
    if not isinstance(rel, str) or not rel:
        raise StockError(f'{label}不能为空：{rel!r}')
    if '\0' in rel or '\\' in rel or ':' in rel:
        raise StockError(f'{label}包含非法字符：{rel!r}')
    if rel.startswith('/') or rel.endswith('/'):
        raise StockError(f'{label}不能以斜杠开头或结尾：{rel!r}')
    parts = rel.split('/')
    for part in parts:
        if not part or part in ('.', '..'):
            raise StockError(f'{label}存在空段或路径逃逸：{rel!r}')
        if part.endswith((' ', '.')) or any(ord(ch) < 32 for ch in part):
            raise StockError(f'{label}包含非法末尾空白、句点或控制字符：{rel!r}')
        if ntpath.isreserved(part):
            raise StockError(f'{label}包含 Windows 保留名称：{rel!r}')
    return parts


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise StockError(f'清单 JSON 存在重复键：{key}')
        result[key] = value
    return result


def _is_exact_int(value: Any) -> bool:
    return type(value) is int and value >= 0


def _hash_regular_file(
    path: Path,
    *,
    tree_digest: Any | None = None,
) -> tuple[int, str]:
    try:
        before = path.lstat()
        if stat.S_ISLNK(before.st_mode) or _is_reparse_point(before):
            raise StockError(f'不允许符号链接或重解析点：{path}')
        if not stat.S_ISREG(before.st_mode):
            raise StockError(f'目标不是普通文件：{path}')
        if tree_digest is not None:
            tree_digest.update(before.st_size.to_bytes(8, 'big'))
        file_digest = hashlib.sha256()
        with path.open('rb') as stream:
            while chunk := stream.read(HASH_CHUNK_SIZE):
                file_digest.update(chunk)
                if tree_digest is not None:
                    tree_digest.update(chunk)
        after = path.lstat()
    except StockError:
        raise
    except OSError as exc:
        raise StockError(f'读取原版游戏文件失败：{path}（{exc}）') from exc

    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise StockError(f'校验期间文件发生变化，请关闭游戏及相关程序后重试：{path}')
    return before.st_size, file_digest.hexdigest()


def _load_manifest(
    manifest_path: Path,
) -> tuple[dict[str, Any], set[str], dict[str, tuple[int, str]]]:
    info = _check_path(manifest_path)
    if not stat.S_ISREG(info.st_mode):
        raise StockError(f'清单路径必须是普通文件：{manifest_path}')

    try:
        raw_text = manifest_path.read_text(encoding='utf-8')
        data = json.loads(raw_text, object_pairs_hook=_reject_duplicate_json_keys)
    except StockError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StockError(f'无法解析清单文件 {manifest_path}：{exc}') from exc

    if not isinstance(data, dict):
        raise StockError('清单根节点必须是 JSON 对象')

    if data.get('format') != MANIFEST_FORMAT:
        raise StockError(f'清单格式不匹配：{data.get("format")!r}')
    if (
        type(data.get('schema_version')) is not int
        or data.get('schema_version') != SCHEMA_VERSION
    ):
        raise StockError(f'清单格式版本不支持：{data.get("schema_version")!r}')
    if data.get('game_version') != GAME_VERSION:
        raise StockError(f'清单游戏版本不匹配：{data.get("game_version")!r}')
    if data.get('platform') != PLATFORM:
        raise StockError(f'清单平台不匹配：{data.get("platform")!r}')
    if data.get('hash_algorithm') != HASH_ALGORITHM:
        raise StockError(f'清单哈希算法不支持：{data.get("hash_algorithm")!r}')

    raw_dirs = data.get('directories')
    raw_files = data.get('files')
    if not isinstance(raw_dirs, list) or not all(isinstance(d, str) for d in raw_dirs):
        raise StockError('清单 directories 字段必须是字符串数组')
    if not isinstance(raw_files, dict):
        raise StockError('清单 files 字段必须是对象')

    folded: dict[str, str] = {}
    dir_set: set[str] = set()
    for rel_dir in raw_dirs:
        _validate_rel_path(rel_dir, label='清单目录路径')
        if rel_dir in dir_set:
            raise StockError(f'清单存在重复目录：{rel_dir}')
        key = rel_dir.casefold()
        if key in folded and folded[key] != rel_dir:
            raise StockError(f'清单存在大小写别名碰撞：{folded[key]} 与 {rel_dir}')
        folded[key] = rel_dir
        dir_set.add(rel_dir)

    file_map: dict[str, tuple[int, str]] = {}
    total_bytes = 0
    for rel_file, meta in raw_files.items():
        _validate_rel_path(rel_file, label='清单文件路径')
        if rel_file in dir_set:
            raise StockError(f'清单文件与目录同名冲突：{rel_file}')
        key = rel_file.casefold()
        if key in folded and folded[key] != rel_file:
            raise StockError(f'清单存在大小写别名碰撞：{folded[key]} 与 {rel_file}')
        folded[key] = rel_file

        if not isinstance(meta, dict):
            raise StockError(f'清单文件条目无效：{rel_file}')
        size = meta.get('size')
        sha256 = meta.get('sha256')
        if not _is_exact_int(size):
            raise StockError(f'清单文件大小无效：{rel_file}')
        if not isinstance(sha256, str) or not _SHA256_RE.fullmatch(sha256):
            raise StockError(f'清单文件哈希无效：{rel_file}')
        file_map[rel_file] = (size, sha256)
        total_bytes += size

    for rel in (*dir_set, *file_map):
        parts = rel.split('/')
        for i in range(1, len(parts)):
            parent = '/'.join(parts[:i])
            if parent not in dir_set:
                raise StockError(f'清单缺少父目录条目：{parent}')

    tree_sha256 = data.get('tree_sha256')
    if not isinstance(tree_sha256, str) or not _SHA256_RE.fullmatch(tree_sha256):
        raise StockError('清单 tree_sha256 字段无效')
    if not _is_exact_int(data.get('file_count')) or data['file_count'] != len(file_map):
        raise StockError('清单 file_count 与文件数量不符')
    if not _is_exact_int(data.get('directory_count')) or data['directory_count'] != len(
        dir_set
    ):
        raise StockError('清单 directory_count 与目录数量不符')
    if not _is_exact_int(data.get('total_bytes')) or data['total_bytes'] != total_bytes:
        raise StockError('清单 total_bytes 与文件总字节数不符')

    return data, dir_set, file_map


def _list_dir_case_index(directory: Path) -> dict[str, list[str]]:
    by_case: dict[str, list[str]] = {}
    try:
        with os.scandir(directory) as it:
            for entry in it:
                by_case.setdefault(entry.name.casefold(), []).append(entry.name)
    except OSError as exc:
        raise StockError(f'扫描目录失败：{directory}（{exc}）') from exc
    return by_case


def _verify_required_files(
    root: Path,
    required: Iterable[str],
    manifest_files: dict[str, tuple[int, str]],
) -> None:
    if isinstance(required, (str, bytes, bytearray)):
        raise StockError('required 必须是精确相对路径集合，不能是单个字符串或字节串')

    raw_items = list(required)
    if not raw_items:
        raise StockError('required 不能为空')

    folded_req: dict[str, str] = {}
    targets: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        _validate_rel_path(item, label='required 路径')
        cf = item.casefold()
        if cf in folded_req and folded_req[cf] != item:
            raise StockError(f'required 存在大小写别名冲突：{folded_req[cf]} 与 {item}')
        folded_req[cf] = item
        if item not in seen:
            seen.add(item)
            targets.append(item)

    manifest_folded = {k.casefold(): k for k in manifest_files}
    for rel in targets:
        if rel not in manifest_files:
            alias = manifest_folded.get(rel.casefold())
            if alias is not None:
                raise StockError(f'指定路径大小写与清单不符：{rel}（预期 {alias}）')
            raise StockError(f'清单中不存在指定原版文件：{rel}')

    dir_cache: dict[Path, dict[str, list[str]]] = {}

    for rel in targets:
        parts = rel.split('/')
        current = root
        for idx, segment in enumerate(parts):
            if current not in dir_cache:
                dir_cache[current] = _list_dir_case_index(current)
            matches = dir_cache[current].get(segment.casefold(), [])
            if not matches:
                raise StockError(f'缺少原版文件或目录：{root / rel}')
            if len(matches) > 1:
                raise StockError(
                    f'目录 {current} 存在大小写别名碰撞：{matches[0]} 与 {matches[1]}'
                )
            actual_name = matches[0]
            if actual_name != segment:
                raise StockError(
                    f'原版路径大小写不符：{current / actual_name}（预期 {segment}）'
                )
            child = current / actual_name
            info = _check_path(child)
            is_last = idx == len(parts) - 1
            if is_last:
                if not stat.S_ISREG(info.st_mode):
                    raise StockError(f'目标不是普通文件：{child}')
            elif not stat.S_ISDIR(info.st_mode):
                raise StockError(f'父路径不是目录：{child}')
            current = child

        expected_size, expected_sha256 = manifest_files[rel]
        actual_size, actual_sha256 = _hash_regular_file(current)
        if actual_size != expected_size or actual_sha256 != expected_sha256:
            raise StockError(
                f'原版文件内容不符：{rel}（预期 {expected_sha256} / {expected_size}B，'
                f'实际 {actual_sha256} / {actual_size}B）'
            )


def _walk_checked_tree(root: Path) -> tuple[set[str], dict[str, Path]]:
    dirs: set[str] = set()
    files: dict[str, Path] = {}
    folded_all: dict[str, str] = {}

    def walk(directory: Path, prefix: str) -> None:
        scanned: list[tuple[str, Path, os.stat_result]] = []
        folded_local: dict[str, str] = {}
        try:
            with os.scandir(directory) as it:
                for entry in it:
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError as exc:
                        raise StockError(
                            f'无法读取目录项：{entry.path}（{exc}）'
                        ) from exc
                    if stat.S_ISLNK(info.st_mode) or _is_reparse_point(info):
                        raise StockError(
                            f'原版游戏目录包含符号链接或重解析点：{entry.path}'
                        )
                    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                        raise StockError(f'原版游戏目录包含非普通文件：{entry.path}')
                    cf_name = entry.name.casefold()
                    if cf_name in folded_local:
                        raise StockError(
                            f'目录 {directory} 存在大小写别名碰撞：'
                            f'{folded_local[cf_name]} 与 {entry.name}'
                        )
                    folded_local[cf_name] = entry.name
                    scanned.append((entry.name, Path(entry.path), info))
        except StockError:
            raise
        except OSError as exc:
            raise StockError(f'扫描目录失败：{directory}（{exc}）') from exc

        scanned.sort(key=lambda item: (item[0].casefold(), item[0]))
        for name, path, info in scanned:
            rel = f'{prefix}/{name}' if prefix else name
            _validate_rel_path(rel, label='游戏目录路径')
            cf = rel.casefold()
            if cf in folded_all:
                raise StockError(
                    f'游戏目录存在大小写别名碰撞：{folded_all[cf]} 与 {rel}'
                )
            folded_all[cf] = rel
            if stat.S_ISDIR(info.st_mode):
                dirs.add(rel)
                walk(path, rel)
            else:
                files[rel] = path

    walk(root, '')
    return dirs, files


def _compute_tree_hashes(
    dirs: set[str],
    files: dict[str, Path],
    *,
    expected_files: dict[str, tuple[int, str]] | None = None,
) -> tuple[str, dict[str, dict[str, Any]], int]:
    entries: list[tuple[str, str, Path | None]] = [(d, 'D', None) for d in dirs]
    entries.extend((rel, 'F', path) for rel, path in files.items())
    entries.sort(key=lambda item: (item[0].casefold(), item[0]))

    tree_digest = hashlib.sha256()
    tree_digest.update(TREE_HASH_DOMAIN)
    file_records: dict[str, dict[str, Any]] = {}
    total_bytes = 0

    for rel, kind, path in entries:
        rel_bytes = rel.encode('utf-8')
        tree_digest.update(kind.encode('ascii'))
        tree_digest.update(len(rel_bytes).to_bytes(4, 'big'))
        tree_digest.update(rel_bytes)
        if kind == 'D':
            continue
        assert path is not None
        actual_size, actual_sha256 = _hash_regular_file(path, tree_digest=tree_digest)
        if expected_files is not None:
            expected_size, expected_sha256 = expected_files[rel]
            if actual_size != expected_size or actual_sha256 != expected_sha256:
                raise StockError(
                    f'原版文件内容不符：{rel}'
                    f'（预期 {expected_sha256} / {expected_size}B，'
                    f'实际 {actual_sha256} / {actual_size}B）'
                )
        else:
            file_records[rel] = {
                'size': actual_size,
                'sha256': actual_sha256,
            }
        total_bytes += actual_size

    return tree_digest.hexdigest(), file_records, total_bytes


def _verify_full_tree(
    root: Path,
    manifest_data: dict[str, Any],
    manifest_dirs: set[str],
    manifest_files: dict[str, tuple[int, str]],
) -> None:
    actual_dirs, actual_files = _walk_checked_tree(root)

    missing_dirs = sorted(manifest_dirs - actual_dirs)
    extra_dirs = sorted(actual_dirs - manifest_dirs)
    missing_files = sorted(manifest_files.keys() - actual_files.keys())
    extra_files = sorted(actual_files.keys() - manifest_files.keys())

    if missing_dirs or extra_dirs or missing_files or extra_files:
        problems: list[str] = []
        if missing_files:
            problems.append(
                f'缺失文件 {len(missing_files)} 个（如 {missing_files[:3]}）'
            )
        if extra_files:
            problems.append(f'多余文件 {len(extra_files)} 个（如 {extra_files[:3]}）')
        if missing_dirs:
            problems.append(f'缺失目录 {len(missing_dirs)} 个（如 {missing_dirs[:3]}）')
        if extra_dirs:
            problems.append(f'多余目录 {len(extra_dirs)} 个（如 {extra_dirs[:3]}）')
        raise StockError('原版游戏目录与清单不一致：' + '；'.join(problems))

    actual_tree_sha256, _, _ = _compute_tree_hashes(
        actual_dirs,
        actual_files,
        expected_files=manifest_files,
    )
    if actual_tree_sha256 != manifest_data['tree_sha256']:
        raise StockError(
            f'原版文件树总哈希不符（预期 {manifest_data["tree_sha256"]}，'
            f'实际 {actual_tree_sha256}）'
        )


def verify_inputs(
    root: Path, manifest: Path, required: Iterable[str], patterns: Iterable[str]
) -> None:
    """清单和本地必须展开出同一组文件，再逐项核对内容。"""
    _, _, files = _load_manifest(manifest)
    _check_ancestors(root)
    selected = set(required)
    for pattern in patterns:
        if not any(token in pattern for token in '*?['):
            selected.add(pattern)
            continue
        path = PurePosixPath(pattern)
        if (
            path.is_absolute()
            or '..' in path.parts
            or ':' in pattern
            or '\\' in pattern
        ):
            raise StockError(f'非法原版映射：{pattern}')
        expected = {name for name in files if PurePosixPath(name).full_match(pattern)}
        actual = {
            p.relative_to(root).as_posix() for p in root.glob(pattern) if p.is_file()
        }
        if not expected or expected != actual:
            diff = sorted(actual ^ expected)[:3]
            raise StockError(f'原版文件与清单不符：{pattern} {diff}')
        selected.update(expected)
    _verify_required_files(root, sorted(selected), files)


def manifest_file_hash(manifest: Path, relative: str) -> str:
    """从已校验的目标版本清单读取安装器识别标记。"""
    _, _, files = _load_manifest(manifest)
    if relative not in files:
        raise StockError(f'原版清单缺少安装标记：{relative}')
    return files[relative][1]


def verify_game(
    root: Path,
    manifest: Path,
    *,
    required: Iterable[str] | None = None,
) -> None:
    """按原版清单校验外部游戏目录；required 为 None 时校验全树。"""
    manifest_data, manifest_dirs, manifest_files = _load_manifest(Path(manifest))

    root_path = Path(root)
    _check_ancestors(root_path)

    if required is not None:
        _verify_required_files(root_path, required, manifest_files)
    else:
        _verify_full_tree(root_path, manifest_data, manifest_dirs, manifest_files)


def build_stock_manifest(root: Path, output: Path | None = None) -> dict[str, Any]:
    """人工独立生成 0.98.5a-RC10 Windows 原版游戏清单（只读扫描游戏目录）。"""
    root_path = Path(root)
    _check_ancestors(root_path)

    dirs, files = _walk_checked_tree(root_path)
    sorted_dirs = sorted(dirs, key=lambda d: (d.casefold(), d))
    tree_sha256, file_records, total_bytes = _compute_tree_hashes(dirs, files)

    manifest: dict[str, Any] = {
        'format': MANIFEST_FORMAT,
        'schema_version': SCHEMA_VERSION,
        'game_version': GAME_VERSION,
        'platform': PLATFORM,
        'hash_algorithm': HASH_ALGORITHM,
        'tree_sha256': tree_sha256,
        'file_count': len(file_records),
        'directory_count': len(sorted_dirs),
        'total_bytes': total_bytes,
        'directories': sorted_dirs,
        'files': file_records,
    }

    if output is not None:
        out_path = Path(output)
        if out_path.exists():
            info = out_path.lstat()
            if stat.S_ISLNK(info.st_mode) or _is_reparse_point(info):
                raise StockError(f'不允许写入符号链接或重解析点：{out_path}')
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
        fd, tmp_name = tempfile.mkstemp(
            dir=out_path.parent,
            prefix=f'.{out_path.name}.',
            suffix='.tmp',
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
                stream.write(payload)
            os.replace(tmp_path, out_path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise

    return manifest


def main(argv: list[str] | None = None) -> int:
    """独立人工生成候选原版清单的命令行入口（不从日常命令调用）。"""
    parser = argparse.ArgumentParser(
        prog='python -m ss_tool.stock',
        description='独立人工生成 0.98.5a-RC10 Windows 原版文件清单。',
    )
    parser.add_argument('root', type=Path, help='只读原版游戏根目录')
    parser.add_argument('output', type=Path, help='输出清单 JSON 路径')
    parser.add_argument(
        '--overwrite',
        action='store_true',
        help='允许覆盖已存在的输出文件',
    )
    args = parser.parse_args(argv)
    if args.output.exists() and not args.overwrite:
        raise StockError(
            f'输出文件已存在，若需覆盖请显式传入 --overwrite：{args.output}'
        )
    manifest = build_stock_manifest(args.root, args.output)
    print(
        f'已生成 {manifest["game_version"]} ({manifest["platform"]}) 清单：'
        f'{manifest["file_count"]} 个文件，{manifest["directory_count"]} 个目录，'
        f'{manifest["total_bytes"]} 字节，tree_sha256={manifest["tree_sha256"]}'
    )
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except StockError as exc:
        print(f'错误：{exc}', file=sys.stderr)
        raise SystemExit(1) from exc

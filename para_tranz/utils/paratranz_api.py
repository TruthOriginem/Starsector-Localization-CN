import io
import json
import re
import stat
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from para_tranz import config as _config
from para_tranz.utils.util import make_logger

logger = make_logger('ParaTranzAPI')

_BASE_URL = 'https://paratranz.cn/api'
_POLL_INTERVAL = 10  # 轮询间隔（秒）
_POLL_TIMEOUT = 300  # 最长等待时间（秒）
_REPARSE_FLAG = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)


def _project_id() -> int:
    if 'PARATRANZ_PROJECT_ID' in globals():
        return int(globals()['PARATRANZ_PROJECT_ID'])
    return int(_config.PARATRANZ_PROJECT_ID)


def _api_key() -> str:
    if 'PARATRANZ_API_KEY' in globals():
        return str(globals()['PARATRANZ_API_KEY'])
    return str(_config.PARATRANZ_API_KEY)


def _is_reparse_point(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) & _REPARSE_FLAG
    )


def _request(path: str, method: str = 'GET') -> dict:
    req = Request(f'{_BASE_URL}{path}', method=method)
    req.add_header('Authorization', f'Bearer {_api_key()}')
    with urlopen(req) as resp:
        data = resp.read()
        return json.loads(data) if data else {}


def _get_artifact() -> dict:
    response = _request(f'/projects/{_project_id()}/artifacts')
    # ParaTranz 旧版接口直接返回最新 artifact；新版返回按时间倒序的分页列表。
    # 在这里统一成单个 artifact，避免轮询一直读不到顶层 createdAt 而等待到超时。
    results = response.get('results')
    if isinstance(results, list):
        return results[0] if results else {}
    return response


def _trigger_export() -> bool:
    """触发平台导出。返回 True 表示触发成功，False 表示权限不足。"""
    try:
        _request(f'/projects/{_project_id()}/artifacts', method='POST')
        logger.info('已触发平台导出')
        return True
    except HTTPError as e:
        if e.code in (401, 403):
            logger.info('当前用户无管理员权限，跳过触发导出，将直接下载最新导出文件')
            return False
        raise


def _poll_until_new_artifact(trigger_time: datetime) -> bool:
    """轮询直到出现比 trigger_time 更新的 artifact。超时返回 False。"""
    logger.info(f'等待平台导出完成（最多 {_POLL_TIMEOUT} 秒）...')
    deadline = time.monotonic() + _POLL_TIMEOUT
    while time.monotonic() < deadline:
        artifact = _get_artifact()
        created_at_str = artifact.get('createdAt', '')
        if created_at_str:
            created_at = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
            if created_at > trigger_time:
                logger.info('导出已完成')
                return True
        time.sleep(_POLL_INTERVAL)
    logger.error(f'等待导出超时（{_POLL_TIMEOUT} 秒）')
    return False


def _parse_member_parts(member: zipfile.ZipInfo) -> tuple[bool, list[str]]:
    raw = member.filename
    mode = member.external_attr >> 16
    if stat.S_ISLNK(mode):
        raise ValueError(f'导出压缩包包含非法符号链接：{raw}')
    if '\x00' in raw or ':' in raw or raw.startswith(('/', '\\')):
        raise ValueError(f'导出压缩包包含非法路径：{raw}')
    is_dir = member.is_dir()
    if not is_dir and raw.endswith(('/', '\\')):
        raise ValueError(f'导出压缩包文件路径格式非法：{raw}')
    trimmed = raw.rstrip('/\\') if is_dir else raw
    if not trimmed:
        raise ValueError(f'导出压缩包包含空路径条目：{raw!r}')
    parts = re.split(r'[\\/]', trimmed)
    if any(part in ('', '.', '..') for part in parts):
        raise ValueError(f'导出压缩包包含越界或非法路径段：{raw}')
    return is_dir, parts


def _strip_single_top_dir(
    entries: list[tuple[zipfile.ZipInfo, bool, list[str]]],
) -> bool:
    if not entries:
        return False
    top = entries[0][2][0]
    return all(
        parts[0] == top and ((is_dir and len(parts) == 1) or len(parts) >= 2)
        for _, is_dir, parts in entries
    )


def _extract_zip(zip_bytes: bytes, dest: Path) -> None:
    """校验导出 zip（防目录穿越、符号链接和重复路径）后解压到 dest。"""
    if dest.exists() and (_is_reparse_point(dest) or not dest.is_dir()):
        raise ValueError(f'解压目标不是真实目录：{dest}')
    target_root = dest.resolve()

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        raw_seen: set[str] = set()
        parsed: list[tuple[zipfile.ZipInfo, bool, list[str]]] = []
        for member in zf.infolist():
            if member.filename in raw_seen:
                raise ValueError(f'导出压缩包存在重复条目：{member.filename}')
            raw_seen.add(member.filename)
            is_dir, parts = _parse_member_parts(member)
            parsed.append((member, is_dir, parts))

        strip_top = _strip_single_top_dir(parsed)
        seen_files: set[str] = set()
        seen_dirs: set[str] = set()
        parent_dirs: set[str] = set()
        plan: list[tuple[zipfile.ZipInfo | None, bool, Path]] = []

        for member, is_dir, parts in parsed:
            rel_parts = parts[1:] if strip_top else parts
            if not rel_parts:
                continue
            rel_posix = '/'.join(rel_parts)
            rel_folded = rel_posix.casefold()
            target = (target_root / Path(*rel_parts)).resolve()
            if not target.is_relative_to(target_root):
                raise ValueError(f'导出压缩包路径越界：{member.filename}')

            for idx in range(1, len(rel_parts)):
                ancestor = '/'.join(rel_parts[:idx]).casefold()
                if ancestor in seen_files:
                    raise ValueError(f'导出压缩包路径冲突：{rel_posix}')
                parent_dirs.add(ancestor)

            if is_dir:
                if rel_folded in seen_dirs or rel_folded in seen_files:
                    raise ValueError(f'导出压缩包存在重复或冲突目录：{rel_posix}')
                seen_dirs.add(rel_folded)
                plan.append((None, True, target))
            else:
                if rel_folded in seen_files:
                    raise ValueError(f'导出压缩包存在重复文件：{rel_posix}')
                if rel_folded in seen_dirs or rel_folded in parent_dirs:
                    raise ValueError(f'导出压缩包路径冲突：{rel_posix}')
                seen_files.add(rel_folded)
                plan.append((member, False, target))

        target_root.mkdir(parents=True, exist_ok=True)
        for member, is_dir, target in plan:
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
            elif member is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                data = zf.read(member.filename)
                with target.open('wb') as stream:
                    stream.write(data)


def _download_and_extract(dest: Path | None = None) -> None:
    """下载导出 zip 并安全解压到目标目录（默认 PARA_TRANZ_PATH）。"""
    target_dir = _config.PARA_TRANZ_PATH if dest is None else Path(dest)
    logger.info('正在下载导出文件...')
    req = Request(f'{_BASE_URL}/projects/{_project_id()}/artifacts/download')
    req.add_header('Authorization', f'Bearer {_api_key()}')
    with urlopen(req) as resp:
        zip_bytes = resp.read()
    logger.info(f'下载完成（{len(zip_bytes) / 1024:.1f} KB），正在解压...')
    _extract_zip(zip_bytes, target_dir)
    logger.info(f'已解压到 {target_dir}')


def download_paratranz_export(dest: Path | None = None) -> bool:
    """
    从 ParaTranz 平台下载项目导出文件并解压到目标目录（默认 output 目录）。

    流程：
    1. 尝试触发导出（需要管理员权限）
    2. 若触发成功，轮询等待新导出完成后下载
    3. 若权限不足，直接下载最新已有导出
    4. 安全校验并解压到目标目录

    返回是否成功。
    """
    if not _project_id() or not _api_key():
        logger.error(
            '未配置 PARATRANZ_PROJECT_ID 或 PARATRANZ_API_KEY，请检查 .env 文件'
        )
        return False

    trigger_time = datetime.now(timezone.utc)
    triggered = _trigger_export()
    if triggered and not _poll_until_new_artifact(trigger_time):
        return False

    _download_and_extract(dest=dest)
    return True

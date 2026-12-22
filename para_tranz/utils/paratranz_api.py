import io
import json
import re
import stat
import time
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from para_tranz import config as _config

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
    req.add_unredirected_header('Authorization', f'Bearer {_api_key()}')
    with urlopen(req, timeout=120) as resp:
        data = resp.read()
        return json.loads(data) if data else {}


def _new_artifact(project: int, *, required: bool) -> int | None:
    """以平台任务时间判断新鲜度，不依赖本机时钟；锁定通过核对的导出 ID。"""
    base = f'/projects/{project}/artifacts'
    try:
        job = _request(base, method='POST')
    except HTTPError as exc:
        if exc.code != 403:
            raise
        if required:
            raise ValueError(
                f'无权触发项目 {project} 的新导出，已停止，未使用旧包'
            ) from None
        print('没有导出权限，将下载已有导出，可能不包含最近修改。', flush=True)
        return None
    if job.get('project') != project or not job.get('createdAt'):
        raise ValueError('平台导出任务缺少时间或项目不符，已停止同步')
    start = datetime.fromisoformat(job['createdAt'])
    print(f'等待平台导出（最多 {_POLL_TIMEOUT} 秒）…', flush=True)
    deadline = time.monotonic() + _POLL_TIMEOUT
    while time.monotonic() < deadline:
        response = _request(base)
        results = response.get('results')
        artifact = (
            (results[0] if results else {}) if isinstance(results, list) else response
        )
        if (
            artifact.get('createdAt')
            and datetime.fromisoformat(artifact['createdAt']) >= start
        ):
            number = artifact.get('id')
            if (
                artifact.get('project') != project
                or type(number) is not int
                or number <= 0
            ):
                raise ValueError('平台导出项目或编号不符，已停止同步')
            print(f'已生成导出 #{number}，正在下载…', flush=True)
            return number
        time.sleep(_POLL_INTERVAL)
    raise RuntimeError('等待平台新导出超时，未使用旧包，请检查平台导出任务')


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


def download_paratranz_export(dest: Path, *, project: int | None = None) -> bool:
    """指定项目时要求配置匹配且导出成功；未指定时允许只读用户获取已有导出。"""
    configured = _project_id()
    if configured <= 0 or not _api_key():
        raise ValueError('请配置 PARATRANZ_PROJECT_ID 和 PARATRANZ_API_KEY')
    if project is not None and project != configured:
        raise ValueError(f'指定项目 {project} 与配置的 {configured} 不一致，未访问平台')
    print(
        f'在线同步：ParaTranz 项目 {configured}，校验通过后将更新本地快照和汉化文本。',
        flush=True,
    )
    number = _new_artifact(configured, required=project is not None)
    suffix = '' if number is None else f'?id={number}'
    req = Request(f'{_BASE_URL}/projects/{configured}/artifacts/download{suffix}')
    # 平台可能重定向到签名下载地址，不向对象存储转发凭据。
    req.add_unredirected_header('Authorization', f'Bearer {_api_key()}')
    with urlopen(req, timeout=120) as resp:
        data = resp.read()
    _extract_zip(data, Path(dest))
    return True

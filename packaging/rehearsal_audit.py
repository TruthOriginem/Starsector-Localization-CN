"""只读记录游戏全树，并独立计算 RC8 安装后的预期文件树。"""

import hashlib
import ntpath
import re
import stat
from pathlib import Path

from preview_zip import _check_ancestors, _check_path
from rc8_baseline import JARS, STATIC

_DATA_SUFFIXES = {
    '.csv',
    '.faction',
    '.java',
    '.jpg',
    '.json',
    '.skill',
    '.skin',
    '.txt',
    '.variant',
}
_PROTECTED = {'mods', 'mod', 'saves', 'save', 'native', 'natives', 'jre', 'runtime'}
_HASH = re.compile(r'[0-9a-f]{64}\Z')


def _parts(name: str) -> list[str]:
    if not isinstance(name, str) or not name or '\\' in name:
        raise ValueError(f'不安全的路径：{name!r}')
    parts = name.split('/')
    if any(
        not part or part in ('.', '..') or ntpath.isreserved(part) for part in parts
    ):
        raise ValueError(f'不安全的路径：{name!r}')
    return parts


def _index(entries: dict[str, str]) -> dict[str, str]:
    folded = {}
    for name, value in entries.items():
        _parts(name)
        if value != 'dir' and (
            not isinstance(value, str) or not _HASH.fullmatch(value)
        ):
            raise ValueError(f'无效的树条目：{name}')
        key = name.casefold()
        if key in folded and folded[key] != name:
            raise ValueError(f'路径大小写冲突：{folded[key]} / {name}')
        folded[key] = name
    for name in entries:
        parts = name.split('/')
        for i in range(1, len(parts)):
            parent = '/'.join(parts[:i])
            if entries.get(parent) != 'dir':
                raise ValueError(f'缺少目录或类型冲突：{parent}')
    return folded


def tree(root: Path) -> dict[str, str]:
    """记录所有普通文件和目录；拒绝链接、重解析点及 Windows 路径冲突。"""
    _check_ancestors(root)
    if not root.is_dir():
        raise ValueError(f'输入不是目录：{root}')
    result = {}

    def walk(folder: Path) -> None:
        for path in sorted(folder.iterdir()):
            info = _check_path(path)
            name = path.relative_to(root).as_posix()
            _parts(name)
            if stat.S_ISDIR(info.st_mode):
                result[name] = 'dir'
                walk(path)
            else:
                with path.open('rb') as stream:
                    result[name] = hashlib.file_digest(stream, 'sha256').hexdigest()

    walk(root)
    _index(result)
    return result


def managed_parts(name: str) -> list[str]:
    parts = _parts(name)
    allowed_data = (
        len(parts) >= 2
        and parts[0] == 'data'
        and not any(part.casefold() in _PROTECTED for part in parts[1:])
        and Path(parts[-1]).suffix in _DATA_SUFFIXES
    )
    if name not in STATIC and name not in JARS and not allowed_data:
        raise ValueError(f'不在 RC8 受管范围：{name}')
    return parts


def expected_tree(
    initial: dict[str, str], profile: dict[str, dict], settings: bytes
) -> dict[str, str]:
    """将经限定的清单文件叠入初始游戏树，设置文件使用实际局部补丁。"""
    result = initial.copy()
    folded = _index(result)
    if not isinstance(settings, bytes):
        raise ValueError('settings 必须是 bytes')
    for name, item in profile.items():
        parts = managed_parts(name)
        digest = item.get('sha256') if isinstance(item, dict) else None
        if not isinstance(digest, str) or not _HASH.fullmatch(digest):
            raise ValueError(f'无效的清单摘要：{name}')
        if name == 'data/config/settings.json':
            digest = hashlib.sha256(settings).hexdigest()
        target = ['starsector-core', *parts]
        for i in range(1, len(target) + 1):
            current = '/'.join(target[:i])
            previous = folded.get(current.casefold())
            if previous is not None and previous != current:
                raise ValueError(f'路径大小写冲突：{previous} / {current}')
            value = digest if i == len(target) else 'dir'
            old = result.get(current)
            if old is not None and ((old == 'dir') != (value == 'dir')):
                raise ValueError(f'文件与目录冲突：{current}')
            result[current] = value
            folded[current.casefold()] = current
    return result


def assert_tree(expected: dict[str, str], actual: dict[str, str]) -> None:
    """精确比较路径、类型和内容，限制错误报告的长度。"""
    differences = sorted(
        name
        for name in expected.keys() | actual.keys()
        if expected.get(name) != actual.get(name)
    )
    if differences:
        details = [
            f'{name}: {expected.get(name, "<缺失>")} != {actual.get(name, "<缺失>")}'
            for name in differences[:10]
        ]
        raise AssertionError(
            f'文件树不一致（共 {len(differences)} 项）：' + '; '.join(details)
        )

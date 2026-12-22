"""在隔离工作区内生成并验证 Windows 安装 ZIP。"""

from __future__ import annotations

import os
import stat
import zipfile
from pathlib import Path


def _check_path(path: Path) -> os.stat_result:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, 'st_file_attributes', 0)
        & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)
    ):
        raise ValueError(f'不允许链接或重解析点：{path}')
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise ValueError(f'不支持的文件类型：{path}')
    return info


def _check_ancestors(path: Path) -> None:
    for part in (path, *path.parents):
        _check_path(part)


def _collect(root: Path, prefix: str, *, localization: bool) -> list[tuple[str, Path]]:
    _check_ancestors(root)
    if not root.is_dir():
        raise ValueError(f'输入不是目录：{root}')
    result: list[tuple[str, Path]] = []

    def walk(directory: Path) -> None:
        for path in sorted(directory.iterdir()):
            info = _check_path(path)
            relative = path.relative_to(root)
            if localization and 'rules分段' in relative.parts:
                continue
            name = '/'.join(filter(None, (prefix, relative.as_posix())))
            result.append((name, path))
            if stat.S_ISDIR(info.st_mode):
                walk(path)

    walk(root)
    return result


def _entries(work: Path, game: Path | None) -> dict[str, Path]:
    entries: dict[str, Path] = {}
    folded: dict[str, str] = {}

    def add(name: str, path: Path, *, overlay: bool) -> None:
        parts = name.split('/')
        for index in range(1, len(parts) + 1):
            current = '/'.join(parts[:index])
            previous = folded.get(current.casefold())
            if previous is not None and previous != current:
                raise ValueError(f'路径大小写冲突：{previous} / {current}')
            folded[current.casefold()] = current
            if index < len(parts) and current in entries:
                if not entries[current].is_dir():
                    raise ValueError(f'文件与目录冲突：{current}')
        if name in entries:
            old_directory = entries[name].is_dir()
            new_directory = path.is_dir()
            if old_directory != new_directory or (not overlay and not old_directory):
                raise ValueError(f'文件与目录冲突：{name}')
        entries[name] = path

    if game is not None:
        for name, path in _collect(game, '', localization=False):
            add(name, path, overlay=False)
    for name, path in _collect(
        work / 'localization',
        'starsector-core' if game is not None else 'localization',
        localization=True,
    ):
        add(name, path, overlay=True)
    return entries


def _verify(output: Path, entries: dict[str, Path]) -> None:
    expected = {
        name + ('/' if path.is_dir() else ''): path for name, path in entries.items()
    }
    with zipfile.ZipFile(output, 'r') as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError('ZIP 条目重复、缺失或多出')
        for info in infos:
            source = expected[info.filename]
            source_info = _check_path(source)
            if info.is_dir() != stat.S_ISDIR(source_info.st_mode):
                raise ValueError(f'ZIP 条目类型不符：{info.filename}')
            with archive.open(info) as packed:
                if info.is_dir():
                    if packed.read(1):
                        raise ValueError(f'ZIP 目录含数据：{info.filename}')
                else:
                    with source.open('rb') as original:
                        while True:
                            chunk = original.read(1024 * 1024)
                            if packed.read(len(chunk) or 1) != chunk:
                                raise ValueError(f'ZIP 内容不符：{info.filename}')
                            if not chunk:
                                break


def build_zip(
    work: Path, output: Path, *, game: Path | None = None, readme: str | None = None
) -> None:
    """以独占输入构建汉化包，逐条校验成功后保留输出。"""
    if not output.is_absolute() or output.suffix.lower() != '.zip':
        raise ValueError('输出必须是绝对 .zip 路径')
    _check_ancestors(output.parent)
    entries = _entries(work, game)
    if readme is not None and game is None:
        path = work / '安装说明.txt'
        with path.open('x', encoding='utf-8', newline='') as stream:
            stream.write(readme)
        entries['安装说明.txt'] = path
    created = False
    try:
        with output.open('xb') as stream:
            created = True
            with zipfile.ZipFile(
                stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=6
            ) as z:
                for name, path in sorted(entries.items()):
                    _check_path(path)
                    z.write(path, name)
        _verify(output, entries)
    except BaseException:
        if created:
            output.unlink(missing_ok=True)
        raise

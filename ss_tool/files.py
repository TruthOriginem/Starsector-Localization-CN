"""同步和组装使用的文件清单。"""

import os
import stat
import tempfile
from pathlib import Path
from typing import Any

UI_IMAGES = (
    'launcher_bg.jpg',
    'loading_widget_glow.png',
    'play_button0.png',
    'play_button1.png',
    'starsector_title_alpha.png',
)
NAME_TABLE = 'data/campaign/procgen/name_gen_data.csv'
STATIC_FILES = {
    'localization_version.json',
    'localization_license.txt',
    NAME_TABLE,
    *(f'graphics/ui/{name}' for name in UI_IMAGES),
}

_REPARSE_FLAG = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)


def temporary_root(*protected: Path) -> Path:
    """先只读解析临时目录，避免 gettempdir() 在受保护路径试写探测文件。"""
    choices = [os.getenv(name) for name in ('TMPDIR', 'TEMP', 'TMP')]
    if tempfile.tempdir is not None:
        choices.insert(0, os.fsdecode(tempfile.tempdir))
    if os.name != 'nt':
        choices.append('/tmp')
    roots = [p.resolve() for p in protected]
    selected = None
    for raw in choices:
        if not raw:
            continue
        folder = Path(raw).resolve()
        # 子进程对三个环境变量的优先级可能不同，均不得指向原版或仓库。
        if any(folder.is_relative_to(p) for p in roots):
            raise ValueError('临时目录不能位于仓库或游戏目录中')
        if selected is None and folder.is_dir():
            selected = folder
    if selected is None:
        raise ValueError('请将 TEMP 指向已有的外部临时目录')
    return selected


def unique_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'JSON 对象存在重复字段：{key!r}')
        result[key] = value
    return result


def is_reparse_point(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) & _REPARSE_FLAG
    )


def collect_files(root: Path, label: str) -> dict[str, Path]:
    if is_reparse_point(root) or not root.is_dir():
        raise ValueError(f'{label}不是真实目录：{root}')
    files: dict[str, Path] = {}
    folded: dict[str, str] = {}

    def failed(exc: OSError) -> None:
        raise ValueError(f'无法遍历{label}：{exc}') from exc

    for dirpath, dirnames, filenames in os.walk(root, onerror=failed):
        current = Path(dirpath)
        for name in dirnames:
            subdir = current / name
            if is_reparse_point(subdir):
                raise ValueError(f'{label}包含符号链接或联接点：{subdir}')
        for name in filenames:
            path = current / name
            try:
                info = path.lstat()
            except OSError as exc:
                raise ValueError(f'无法读取{label}文件 {path}：{exc}') from exc
            if stat.S_ISLNK(info.st_mode) or (
                getattr(info, 'st_file_attributes', 0) & _REPARSE_FLAG
            ):
                raise ValueError(f'{label}包含符号链接或联接点：{path}')
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f'{label}包含非普通文件：{path}')
            rel = path.relative_to(root).as_posix()
            key = rel.casefold()
            if key in folded:
                raise ValueError(f'{label}存在大小写冲突路径：{folded[key]} 与 {rel}')
            folded[key] = rel
            files[rel] = path
    return files

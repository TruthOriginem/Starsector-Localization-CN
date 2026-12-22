"""将已校验的字体构建结果打成 Windows 安装包。"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

# 旧打包工具以脚本目录为模块根目录；显式指定，避免依赖调用时的工作目录。
_PACKAGING = Path(__file__).resolve().parent.parent / 'packaging'
if str(_PACKAGING) not in sys.path:
    sys.path.insert(0, str(_PACKAGING))
import make_exe  # noqa: E402
import preview_inno  # noqa: E402
import preview_zip  # noqa: E402

from ss_tool.stock import GAME_VERSION  # noqa: E402

_BRANCHES = {'lantinghei': 'master', 'simsong': 'font-simsong', 'zongyi': 'font-zongyi'}
_README = (
    '独立汉化 ZIP 安装说明\r\n'
    '请确认游戏版本与文件名一致，先备份 starsector-core/data/config/settings.json。\r\n'
    '将 localization 文件夹内的内容覆盖到游戏的 starsector-core 文件夹。\r\n'
    '此操作会覆盖 settings.json；推荐普通玩家使用 EXE 安装包。\r\n'
)


def validate_metadata(info: object, branch: str) -> tuple[str, str]:
    """校验源文件或指定字体构建的版本信息，返回汉化和游戏版本。"""
    if not isinstance(info, dict):
        raise ValueError('版本信息必须是对象')
    version = info.get('version')
    if not isinstance(version, str) or not re.fullmatch(
        r'[0-9]{4}\.[0-9]{2}\.[0-9]{2}', version
    ):
        raise ValueError('汉化版本必须是 YYYY.MM.DD 日期')
    try:
        date(*map(int, version.split('.')))
    except ValueError as exc:
        raise ValueError('汉化版本日期无效') from exc
    if info.get('game_version') != GAME_VERSION:
        raise ValueError(f'游戏版本应为 {GAME_VERSION}')
    if info.get('branch') != branch:
        raise ValueError(f'字体标识不符，应为 {branch}')
    if info.get('version_file_url') != (
        'https://raw.githubusercontent.com/TruthOriginem/'
        'Starsector-Localization-CN/master/localization/localization_version.json'
    ):
        raise ValueError('版本文件地址不符')
    if info.get('release_url') != 'https://www.fossic.org/':
        raise ValueError('发布地址不符')
    return version, GAME_VERSION


def _metadata(build: Path, font: str) -> tuple[str, str]:
    path = build / 'localization_version.json'
    try:
        info = json.loads(path.read_text(encoding='utf-8'))
        return validate_metadata(info, _BRANCHES[font])
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f'无法读取构建版本信息 {path}：{exc}') from exc


def _zip(work: Path, output: Path, game: Path | None) -> None:
    entries = preview_zip._entries(work, game)
    if game is None:
        readme = work / '安装说明.txt'
        readme.write_text(_README, encoding='utf-8', newline='')
        entries['安装说明.txt'] = readme
    with output.open('xb') as stream:
        with zipfile.ZipFile(
            stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=6
        ) as archive:
            for name, path in sorted(entries.items()):
                archive.write(path, name)
    preview_zip._verify(output, entries)


def package(
    repo: Path,
    game: Path,
    builds: dict[str, Path],
    dest: Path,
    *,
    full: bool = False,
    format: str = 'all',
) -> list[Path]:
    """消费上层已校验的原版和构建；dest 必须是独占的空临时目录。"""
    repo, game, dest = Path(repo).resolve(), Path(game).resolve(), Path(dest).resolve()
    if format not in ('all', 'zip', 'exe'):
        raise ValueError(f'未知打包格式：{format}')
    if not dest.is_dir() or any(dest.iterdir()):
        raise ValueError('打包目标必须是空目录')
    if not builds or any(font not in _BRANCHES for font in builds):
        raise ValueError('字体构建列表无效')
    if full and not game.is_dir():
        raise ValueError('原版游戏目录不存在')
    for input_dir in [
        *(Path(build).resolve() for build in builds.values()),
        *([game] if full else []),
    ]:
        if dest.is_relative_to(input_dir) or input_dir.is_relative_to(dest):
            raise ValueError('打包目标与输入目录必须相互独立')
    source = repo / 'packaging'
    metadata = {font: _metadata(Path(build), font) for font, build in builds.items()}
    if len(set(metadata.values())) != 1:
        raise ValueError('各字体构建的版本不一致')
    iscc = make_exe.find_iscc().resolve() if format in ('all', 'exe') else None
    outputs: list[Path] = []
    try:
        with tempfile.TemporaryDirectory(prefix='.package-', dir=dest) as temporary:
            root = Path(temporary).resolve()
            for font, input_dir in builds.items():
                build = Path(input_dir).resolve()
                preview_zip._collect(build, '', localization=True)
                work = root / font
                work.mkdir()
                shutil.copytree(build, work / 'localization')
                version, game_version = metadata[font]
                label = '中文汉化版' if full else '独立汉化包'
                name = (
                    f'Starsector(远行星号) {game_version} {label}'
                    f'{preview_inno.VARIANTS[font]} v{version} [远星汉化组]'
                )
                if format in ('all', 'zip'):
                    target = dest / f'{name}.zip'
                    outputs.append(target)
                    _zip(work, target, game if full else None)
                if iscc is not None:
                    target = dest / f'{name}.exe'
                    outputs.append(target)
                    preview_inno.build_exe(
                        work,
                        target,
                        version=version,
                        game_version=game_version,
                        font=font,
                        iscc=iscc,
                        source=source,
                        game=game if full else None,
                        release=True,
                    )
    except BaseException:
        for output in outputs:
            output.unlink(missing_ok=True)
        raise
    return outputs

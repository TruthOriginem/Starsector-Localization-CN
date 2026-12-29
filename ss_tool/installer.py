"""从隔离的构建工作区编译 Inno 安装器。"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from ss_tool import stock
from ss_tool.installer_settings import design_type_lines

VARIANTS = {
    'lantinghei': '(黑体版)',
    'simsong': '(宋体版)',
    'zongyi': '(综艺体版)',
}
COMMON_RESOURCES = ('ChineseSimplified.isl',)
TRANSLATION_RESOURCES = (
    'ss_translation_pack_installer.iss',
    'translation_pack.ico',
    'Wizard_Image_Pack.bmp',
    'Wizard_SmallImage/55x58.bmp',
    'PACK_LICENSE.txt',
)
FULL_RESOURCES = (
    'ss_translation_pack_with_game_installer.iss',
    'translation_pack_with_game.ico',
    'Wizard_Image_Whole.bmp',
    'Wizard_SmallImage/55x58_with_game.bmp',
    'GAME_LICENSE.txt',
)

FRAGMENT_MARKER = '# CN-DESIGN-TYPE-COLORS'
FRAGMENT_END_MARKER = '# CN-DESIGN-TYPE-COLORS-END'

ISCC_SEARCH_PATHS = [
    r'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
    r'C:\Program Files\Inno Setup 6\ISCC.exe',
]


def find_iscc() -> Path:
    iscc_path = os.environ.get('ISCC_PATH', '')
    if iscc_path:
        p = Path(iscc_path)
        if p.exists():
            return p
        raise RuntimeError(f'ISCC_PATH 指向的路径不存在：{iscc_path}')

    for candidate in ISCC_SEARCH_PATHS:
        p = Path(candidate)
        if p.exists():
            return p

    raise RuntimeError(
        '未找到 Inno Setup 编译器（ISCC.exe）。\n'
        '请安装 Inno Setup 6，或设置环境变量 ISCC_PATH=<路径>。'
    )


def generate_design_type_fragment(settings: Path, fragment: Path) -> None:
    """从本次渲染的设置中提取非 ASCII 设计色别名，供安装时局部更新玩家配置。"""
    if not settings.is_file():
        raise RuntimeError(f'未找到 {settings}')
    try:
        cn_lines = design_type_lines(settings.read_bytes())
    except ValueError as exc:
        raise RuntimeError(f'settings.json 颜色片段校验失败：{exc}') from exc
    if not cn_lines:
        raise RuntimeError('settings.json 的 designTypeColors 中未找到中文条目')

    # 标记和说明留在生成文件中，不写入玩家配置。
    header = [
        '',
        f'\t\t{FRAGMENT_MARKER}  以下为汉化包安装时插入，请勿手动编辑此段',
        '\t\t# ',
        '\t\t# 本段由 ss package 从 localization/data/config/settings.json',
        '\t\t# 的 designTypeColors 中自动提取非 ASCII 键的颜色条目，每次打包',
        '\t\t# 重新生成。译文源自 ParaTranz，改动请在平台上进行，勿改此处或片段文件',
        '\t\t# packaging/settings_patch/designTypeColors_zh.txt —— 两者都会被覆盖。',
        '\t\t# ',
        '\t\t# 安装器不整体覆盖 settings.json（会丢玩家自定义设置），只就地补三处：',
        '\t\t# cjkMode、showCNTranslationCredits，以及这段中文设计类型颜色映射。',
        '\t\t# 独立包重装或升级时只增补缺失的颜色，已有颜色保持不变。',
        '',
    ]
    footer = ['', f'\t\t{FRAGMENT_END_MARKER}', '\t\t']
    # 行尾统一 CRLF，与 settings.json 保持一致
    text = '\n'.join(header + cn_lines + footer)
    text = text.replace('\r\n', '\n').replace('\n', '\r\n')

    fragment.parent.mkdir(parents=True, exist_ok=True)
    with fragment.open('xb') as stream:
        stream.write(text.encode('utf-8'))


def installer_api_hash(source: Path, game_version: str) -> str:
    if game_version != stock.GAME_VERSION:
        raise RuntimeError(f'未登记安装目标版本：{game_version}')
    manifest = source / 'stock' / f'{game_version}.{stock.PLATFORM}.json'
    return stock.manifest_file_hash(manifest, 'starsector-core/starfarer.api.zip')


def build_exe(
    work: Path,
    output: Path,
    *,
    version: str,
    game_version: str,
    font: str,
    iscc: Path,
    source: Path,
    game: Path | None = None,
) -> None:
    """只消费调用方已验证的隔离输入。"""
    if game_version != stock.GAME_VERSION:
        raise RuntimeError(f'未登记安装目标版本：{game_version}')
    if font not in VARIANTS:
        raise ValueError(f'未知字体：{font}')
    for value in (version, game_version):
        if not value or any(ord(ch) < 32 or ch in '"' for ch in value):
            raise ValueError('版本号不能为空或包含引号及控制字符')
    if not work.is_absolute() or not (work / 'localization').is_dir():
        raise ValueError('工作区必须是绝对路径并包含 localization 目录')
    if not output.is_absolute() or output.suffix.lower() != '.exe':
        raise ValueError('输出必须是以 .exe 结尾的绝对路径')
    if output.exists() or not output.parent.is_dir():
        raise ValueError('输出文件必须不存在，且父目录必须存在')
    if output.resolve().is_relative_to(work.resolve()):
        raise ValueError('输出必须位于工作区之外')
    if not iscc.is_absolute() or iscc.name.lower() != 'iscc.exe' or not iscc.is_file():
        raise ValueError(f'无效的 ISCC 路径：{iscc}')
    if game is not None and (not game.is_absolute() or not game.is_dir()):
        raise ValueError('原版游戏目录必须是存在的绝对路径')
    if game is not None and (
        work.resolve().is_relative_to(game.resolve())
        or game.resolve().is_relative_to(work.resolve())
    ):
        raise ValueError('原版游戏目录与工作区必须相互独立')
    if game is not None and output.resolve().is_relative_to(game.resolve()):
        raise ValueError('输出必须位于原版游戏目录之外')

    staging = work / 'packaging'
    # 不覆盖调用方已有内容，也不将其当作可信的编译资源。
    staging.mkdir()
    temp = staging / 'temp'
    temp.mkdir()
    env = os.environ.copy()
    env.update(TEMP=str(temp), TMP=str(temp))
    try:
        resources = FULL_RESOURCES if game is not None else TRANSLATION_RESOURCES
        for relative in (*COMMON_RESOURCES, *resources):
            dest = staging / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / relative, dest)

        if game is None:
            generate_design_type_fragment(
                work / 'localization/data/config/settings.json',
                staging / 'settings_patch/designTypeColors_zh.txt',
            )

        compiler_output = staging / 'compiler-output'
        compiler_output.mkdir()
        defines = {
            'MyAppVersion': version,
            'GameVersion': game_version,
            'TranslationPackVarient': VARIANTS[font],
            'OutputSuffix': '',
        }
        if game is not None:
            defines['OriginalGameFolder'] = str(game)
        else:
            defines['ApiSha256'] = installer_api_hash(source, game_version)
        script = staging / resources[0]
        cmd = [
            str(iscc),
            f'/O{compiler_output}',
            '/Finstaller',
            *(f'/D{k}={v}' for k, v in defines.items()),
            str(script),
        ]
        subprocess.run(cmd, cwd=staging, env=env, check=True, stdout=subprocess.PIPE)
        compiled = compiler_output / 'installer.exe'
        if not compiled.is_file() or compiled.stat().st_size == 0:
            raise RuntimeError('ISCC 未生成非空安装器')
        # 独占创建，避免意外替换调用方已有文件；复制失败时删除不完整结果。
        destination = output.open('xb')
        try:
            with destination:
                with compiled.open('rb') as stream:
                    shutil.copyfileobj(stream, destination)
        except BaseException:
            output.unlink(missing_ok=True)
            raise
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout.decode('utf-8', errors='replace'), file=sys.stderr)
        raise RuntimeError(f'安装器生成失败，返回码 {exc.returncode}') from exc
    finally:
        shutil.rmtree(staging)

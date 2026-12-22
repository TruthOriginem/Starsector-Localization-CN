"""从隔离的预览工作区编译 Inno 安装器。"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from game_integrity import installer_api_hash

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

# -I 忽略环境和当前目录中的 Python 模块；只把固定提交的脚本目录加入搜索路径。
_FRAGMENT_SCRIPT = """\
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import make_exe
work = Path(sys.argv[2])
make_exe.REPO_ROOT = work
make_exe.SETTINGS_JSON = work / 'localization' / 'data' / 'config' / 'settings.json'
make_exe.DESIGN_TYPE_FRAGMENT = (
    work / 'packaging' / 'settings_patch' / 'designTypeColors_zh.txt'
)
make_exe.generate_design_type_fragment()
"""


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
    audit_translation: Callable[[bytes, bytes], None] | None = None,
    release: bool = False,
) -> None:
    """消费调用方已验证的独占输入，生成带预览标记的安装器。"""
    if audit_translation is not None and game is not None:
        raise ValueError('独立包编译核查不能用于含游戏完整包')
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
            subprocess.run(
                [
                    sys.executable,
                    '-I',
                    '-B',
                    '-X',
                    'utf8',
                    '-c',
                    _FRAGMENT_SCRIPT,
                    str(source),
                    str(work),
                ],
                cwd=source,
                env=env,
                check=True,
                stdout=subprocess.PIPE if release else None,
            )

        compiler_output = staging / 'compiler-output'
        compiler_output.mkdir()
        defines = {
            'MyAppVersion': version,
            'GameVersion': game_version,
            'TranslationPackVarient': VARIANTS[font] + ('' if release else '（预览版）'),
            'OutputSuffix': '' if release else ' [预览版]',
        }
        if game is not None:
            defines['OriginalGameFolder'] = str(game)
        else:
            defines['ApiSha256'] = installer_api_hash(game_version)
        script = staging / resources[0]
        cmd = [
            str(iscc),
            f'/O{compiler_output}',
            '/Fpreview',
            *(f'/D{k}={v}' for k, v in defines.items()),
            str(script),
        ]
        if audit_translation is None:
            subprocess.run(cmd, cwd=staging, env=env, check=True,
                           stdout=subprocess.PIPE if release else None)
        else:
            fragment = staging / 'settings_patch/designTypeColors_zh.txt'
            before = fragment.read_bytes()
            result = subprocess.run(
                cmd, cwd=staging, env=env, check=True, stdout=subprocess.PIPE
            )
            print(result.stdout.decode('utf-8', errors='replace'), flush=True)
            if fragment.read_bytes() != before:
                raise ValueError('编译期间配色片段发生变化')
            audit_translation(result.stdout, before)
        compiled = compiler_output / 'preview.exe'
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
        raise RuntimeError(f'预览安装器生成失败，返回码 {exc.returncode}') from exc
    finally:
        shutil.rmtree(staging)

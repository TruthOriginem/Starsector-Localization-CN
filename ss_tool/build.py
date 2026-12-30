"""离线校验并组装各字体的汉化文件。"""

import json
import shutil
import subprocess
from pathlib import Path

from ss_tool import jars, texts
from ss_tool.files import STATIC_FILES, collect_files, is_reparse_point
from ss_tool.packages import _BRANCHES, validate_metadata
from ss_tool.paths import RepoPaths


def ensure_clean(repo: Path) -> str:
    repo = Path(repo).resolve()

    def git(*args: str) -> str:
        result = subprocess.run(
            ['git', '-C', str(repo), *args],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
        )
        if result.returncode:
            raise ValueError(f'无法检查 Git 仓库：{result.stderr.strip()}')
        return result.stdout.strip()

    if Path(git('rev-parse', '--show-toplevel')).resolve() != repo:
        raise ValueError('必须指定 Git 仓库根目录')
    head = git('rev-parse', '--verify', 'HEAD^{commit}')
    if git(
        'status', '--porcelain=v1', '--untracked-files=all', '--ignore-submodules=none'
    ):
        raise ValueError('Git 工作区存在未提交或未跟踪的文件')
    paths = RepoPaths(repo)
    inputs = (
        paths.localization,
        paths.fonts,
        paths.snapshot,
        paths.java_project / 'src',
    )
    if git(
        'ls-files',
        '--others',
        '--ignored',
        '--exclude-standard',
        '--',
        *(path.relative_to(repo).as_posix() for path in inputs),
    ):
        raise ValueError('构建输入包含 Git 忽略的文件')
    if git('rev-parse', '--verify', 'HEAD^{commit}') != head:
        raise ValueError('检查期间 Git HEAD 已改变')
    return head


_COMMON_FONTS = (
    'orbitron12condensed',
    'orbitron20aa',
    'orbitron20aabold',
    'orbitron24aa',
    'orbitron24aabold',
    'victor10',
    'victor14',
    'victor16',
)
_VARIANT_FONTS = ('insignia15LTaa', 'insignia21LTaa', 'insignia25LTaa')


def _check_paths(label: str, actual: set[str], expected: set[str]) -> None:
    if actual != expected:
        missing = sorted(expected - actual)[:5]
        extra = sorted(actual - expected)[:5]
        raise ValueError(f'{label}清单不一致：缺少 {missing}，多出 {extra}')


def _font_layer(root: Path, name: str) -> dict[str, Path]:
    label = f'字体层 {name}'
    layer = collect_files(root / name, label)
    fonts = _COMMON_FONTS if name == 'common' else _VARIANT_FONTS
    expected = {
        f'graphics/fonts/{font}{suffix}'
        for font in fonts
        for suffix in ('.fnt', '_cn.png' if font == 'victor10' else '_0.png')
    }
    _check_paths(label, set(layer), expected)
    return layer


def assemble(repo: Path, game: Path, work: Path, font: str) -> dict[str, Path]:
    repo, game, work = (Path(p).resolve() for p in (repo, game, work))
    if font != 'all' and font not in _BRANCHES:
        raise ValueError(f'未知字体：{font}')
    if (
        work.is_relative_to(repo)
        or repo.is_relative_to(work)
        or work.is_relative_to(game)
        or game.is_relative_to(work)
    ):
        raise ValueError('工作目录必须独立于仓库和游戏目录')
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise ValueError('组装工作目录必须为空')
    paths = RepoPaths(repo)
    loc = paths.localization
    local = collect_files(loc, '汉化目录')
    if (
        any(path.suffix.lower() == '.jar' for path in local.values())
        or (loc / 'graphics/fonts').exists()
    ):
        raise ValueError('localization 包含旧 Jar 或旧字体')
    info = json.loads((loc / 'localization_version.json').read_text(encoding='utf-8'))
    validate_metadata(info, 'master')
    fonts = paths.fonts
    if is_reparse_point(fonts):
        raise ValueError('字体根目录不能是链接或联接点')
    common = _font_layer(fonts, 'common')
    names = _BRANCHES if font == 'all' else (font,)
    variants = {name: _font_layer(fonts, name) for name in names}
    rendered = work / 'texts'
    rendered.mkdir()
    texts.render_texts(repo, game, paths.snapshot, rendered)
    generated = collect_files(rendered, '渲染输出目录')
    if generated.keys() & STATIC_FILES:
        raise ValueError('渲染文本不能覆盖静态文件')
    _check_paths('汉化目录', set(local), generated.keys() | STATIC_FILES)
    for rel, path in generated.items():
        if path.read_bytes() != local[rel].read_bytes():
            raise ValueError(f'快照与汉化文本不一致：{rel}')
    built = jars.build_jars(repo, game, paths.snapshot, work / 'jars')
    result = {}
    for name, variant in variants.items():
        dest = work / 'output' / name
        for rel, source in (local | common | variant).items():
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        for jar in jars.BUILD_INPUTS:
            shutil.copy2(built / jar, dest / jar)
        version = dest / 'localization_version.json'
        info['branch'] = _BRANCHES[name]
        version.write_text(
            json.dumps(info, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
        result[name] = dest
    return result

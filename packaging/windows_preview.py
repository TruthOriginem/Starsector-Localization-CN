"""Windows RC8 旧基准隔离预览；不会部署、发布或同步平台。"""

import argparse
import hashlib
import shutil
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

import rc8_baseline as baseline
from game_integrity import validate_original_game_folder
from preview_inno import (
    COMMON_RESOURCES,
    FULL_RESOURCES,
    TRANSLATION_RESOURCES,
    build_exe,
)
from preview_manifest import (
    COMMITS,
    GAME,
    TARGET,
    VERSION,
    encode,
    inventory,
    isolated,
    manifest,
    verify,
)
from preview_snapshot import verify_snapshot
from preview_zip import _check_ancestors, _check_path, _entries, build_zip
from rc8_baseline import require


@contextmanager
def staging(output: Path):
    # 先清理大型工作副本，再原子交付；Windows rename 不替换并发创建的目标。
    with tempfile.TemporaryDirectory(prefix='m1-', dir=output.parent) as area:
        ready = Path(area) / 'ready'
        ready.mkdir()
        with tempfile.TemporaryDirectory(dir=area) as temp:
            yield Path(temp), ready
        ready.rename(output)


def copy_inputs(source: Path, destination: Path) -> None:
    def check(directory, names):
        _check_path(Path(directory))
        for name in names:
            _check_path(Path(directory) / name)
        return set()

    shutil.copytree(source, destination, ignore=check, symlinks=True)


def build(output: Path, target: str) -> str:
    require(target == TARGET, '仅支持 RC8 Windows x86_64')
    output = isolated(output, new=True)
    with staging(output) as (temp, ready):
        audit = baseline.replay(COMMITS.copy(), temp)
        audit['review_required'] = baseline.review_findings(audit)
        scratch = temp / 'roundtrip'
        scratch.mkdir()
        snapshot = verify_snapshot(temp / 'work', scratch)
        default = ready / 'lantinghei'
        (temp / 'work/localization').rename(default)
        for font in ('simsong', 'zongyi'):
            shutil.copytree(default, ready / font)
            shutil.copytree(
                temp / font / 'localization', ready / font, dirs_exist_ok=True
            )
        raw = encode(manifest(ready, audit, snapshot))
        digest = hashlib.sha256(raw).hexdigest()
        (ready / 'manifest.json').write_bytes(raw)
        verify(ready, digest, target, 'lantinghei')
    return digest


def package(
    root: Path,
    digest: str,
    target: str,
    font: str,
    output: Path,
    *,
    kind: str,
    game: Path | None = None,
    iscc: Path | None = None,
) -> dict:
    require(
        kind in ('zip', 'exe') and (kind == 'exe') == (iscc is not None),
        '仅 EXE 需要显式指定 ISCC',
    )
    root = isolated(root, new=False)
    output = isolated(output, new=True)
    require(not output.is_relative_to(root), '输出不能位于预览目录内')
    data = verify(root, digest, target, font)
    if game is not None:
        require(game.is_absolute(), '请提供绝对游戏路径')
        _check_ancestors(game)
        game = game.resolve(strict=True)
        require(
            not output.is_relative_to(game)
            and not root.is_relative_to(game)
            and not game.is_relative_to(root),
            '游戏目录必须与预览和输出隔离',
        )
        validate_original_game_folder(game, GAME)
    with staging(output) as (temp, ready):
        work = temp / 'work'
        localized = work / 'localization'
        copy_inputs(root / font, localized)
        require(
            inventory(localized, data['audit']) == data['profiles'][font],
            '待打包副本与清单不符',
        )
        original = None
        integrity = None
        if game is not None:
            original = temp / 'game'
            copy_inputs(game, original)
            integrity = asdict(validate_original_game_folder(original, GAME))
        flavor = 'full' if original else 'translation'
        artifact = (
            ready / f'{GAME}-windows-x86_64-{font}-{VERSION}-{flavor}-preview.{kind}'
        )
        if iscc is None:
            build_zip(work, artifact, game=original)
        else:
            # 与 ZIP 共用跨树冲突检测；只从本轮固定提交取安装器和配置片段生成器。
            _entries(work, original)
            resources = FULL_RESOURCES if original else TRANSLATION_RESOURCES
            inputs = (
                *COMMON_RESOURCES,
                *resources,
                'make_exe.py',
                'game_integrity.py',
                'package_utils.py',
            )
            baseline.extract(
                COMMITS['lantinghei'],
                temp / 'tools',
                *(f'packaging/{name}' for name in inputs),
            )
            build_exe(
                work,
                artifact,
                game=original,
                version=VERSION,
                game_version=GAME,
                font=font,
                iscc=iscc,
                source=temp / 'tools/packaging',
            )
        with artifact.open('rb') as stream:
            receipt = {
                'manifest_sha256': digest,
                'target': target,
                'font': font,
                'file': artifact.name,
                'sha256': hashlib.file_digest(stream, 'sha256').hexdigest(),
                'original_game': integrity,
                'installer_commit': COMMITS['lantinghei'] if iscc else None,
                'release_ready': False,
            }
        (ready / 'receipt.json').write_bytes(encode(receipt))
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('build', 'verify', 'package'):
        cmd = commands.add_parser(action)
        cmd.add_argument('--target', required=True, choices=[TARGET])
        if action != 'verify':
            cmd.add_argument('--output', type=Path, required=True)
        if action != 'build':
            cmd.add_argument('--root', type=Path, required=True)
            cmd.add_argument('--digest', required=True, help='构建时另存的清单 SHA-256')
            cmd.add_argument('--font', required=True, choices=list(COMMITS))
        if action == 'package':
            cmd.add_argument('--kind', required=True, choices=['zip', 'exe'])
            cmd.add_argument(
                '--game', type=Path, help='提供经校验的原版游戏根目录时生成完整包'
            )
            cmd.add_argument('--iscc', type=Path)
    args = parser.parse_args()
    require(
        sys.platform == 'win32' and sys.version_info[:2] == (3, 14),
        '需要 Windows 和 Python 3.14',
    )
    if args.action == 'build':
        print(build(args.output, args.target))
    elif args.action == 'verify':
        verify(args.root, args.digest, args.target, args.font)
        print('预览清单核验通过，仍需复核，不可发布。')
    else:
        result = package(
            args.root,
            args.digest,
            args.target,
            args.font,
            args.output,
            kind=args.kind,
            game=args.game,
            iscc=args.iscc,
        )
        print(result['file'], result['sha256'])


if __name__ == '__main__':
    main()

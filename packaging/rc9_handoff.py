"""只读核对从构建机交接的整套 Windows RC9 预览文件，不解压或运行产物。"""

import argparse
import hashlib
import re
import stat
from pathlib import Path

from preview_inno import VARIANTS
from preview_manifest import encode, isolated
from preview_zip import _check_path
from rc8_baseline import require

TARGET = '0.98.5a-RC9/windows/x86_64'
KINDS = ('zip', 'zip-exe', 'extended-zip', 'extended-zip-exe')


def file_digest(path: Path) -> str:
    info = _check_path(path)
    require(
        stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
        f'交付文件类型或链接异常：{path}',
    )
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _names(kind: str) -> set[str]:
    require(kind in KINDS, '交付包型不符')
    names = {'report.json'} | {f'{font}.zip' for font in VARIANTS}
    if kind.endswith('-exe'):
        names.update(f'{font}-preview.exe' for font in VARIANTS)
    return names


def _digest(kind: str, files: dict[str, str]) -> str:
    require(files.keys() == _names(kind), '交付清单不完整或有额外文件')
    receipt = {'target': TARGET, 'kind': kind, 'files': files}
    return hashlib.sha256(encode(receipt)).hexdigest()


def verify(root: Path, target: str, kind: str, digest: str) -> None:
    """摘要须从构建端独立取得。只读取固定名称，不信任任何随包路径。"""
    require(target == TARGET, '交付目标不符')
    require(re.fullmatch('[0-9a-f]{64}', digest) is not None, '交接摘要格式错误')
    root = isolated(root, new=False)
    names = _names(kind)
    require({p.name for p in root.iterdir()} == names, '交付目录缺件或有额外文件')
    actual = {name: file_digest(root / name) for name in sorted(names)}
    require(_digest(kind, actual) == digest, '交付文件与构建时的摘要不符')


def check_staged(root: Path, kind: str, expected: dict[str, str]) -> str:
    """在交付前对照各自产生时记录的摘要，拒绝暂存期间的漂移。"""
    digest = _digest(kind, expected)
    verify(root, TARGET, kind, digest)
    return digest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--target', choices=[TARGET], required=True)
    parser.add_argument('--kind', choices=KINDS, required=True)
    parser.add_argument('--digest', required=True, help='构建时另存的整组交接摘要')
    verify(**vars(parser.parse_args()))
    print('三字体预览文件与构建时一致。未验收安装或运行，不可据此发布。')


if __name__ == '__main__':
    main()

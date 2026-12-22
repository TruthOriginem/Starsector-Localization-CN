"""仅供 RC9 隔离预览的四张界面图、汉化包许可和无更新地址的版本文件。"""

import hashlib
import subprocess
from pathlib import Path

from preview_manifest import encode
from preview_zip import _check_ancestors
from rc8_baseline import ROOT, require
from rc8_fonts import _metadata
from rehearsal_audit import assert_tree, tree

ART = {
    'graphics/ui/launcher_bg.jpg',
    'graphics/ui/loading_widget_glow.png',
    'graphics/ui/play_button0.png',
    'graphics/ui/play_button1.png',
}
LICENSE = 'localization_license.txt'
VERSION = 'localization_version.json'
IDENTITY = {'name': '远行星号中文汉化包', 'author': '远星汉化组', 'language': 'zh-Hans'}
BRANCHES = {'lantinghei': 'master', 'simsong': 'font-simsong', 'zongyi': 'font-zongyi'}
GAME = '0.98.5a-RC9'
PREVIEW = '0.0.0-preview'
# 同尺寸按钮互换仍可通过透明度检查。分别锁定本批 RC8 供体和 RC9 对照图的路径与内容。
DONOR_SHA256 = 'de46a479033c077f3fa5a734523ace181423af713a456c8157ebe67b4c7ffc57'
STOCK_SHA256 = 'de1420fe2c58b8e0634e183eba52545a0a008514477d52106a23aca4b726abd5'


def metadata(profile: str) -> dict[str, str]:
    require(profile in BRANCHES, f'未知字体：{profile}')
    return IDENTITY | {
        'version': PREVIEW,
        'branch': BRANCHES[profile],
        'game_version': GAME,
    }


def _donors(root: Path) -> dict[str, bytes]:
    for name in ART | {VERSION, LICENSE}:
        _check_ancestors(root / name)
    old = _metadata(root, 'master')
    require(
        all(old.get(k) == v for k, v in IDENTITY.items()), 'RC8 汉化包署名或语言不符'
    )
    files = {name: (root / name).read_bytes() for name in ART | {LICENSE}}
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    # Git 检出可用 LF 或 CRLF；许可仅在对照 Git 原件时统一行尾，交付保留原字节。
    hashes[LICENSE] = hashlib.sha256(files[LICENSE].replace(b'\r\n', b'\n')).hexdigest()
    require(
        hashlib.sha256(encode(hashes)).hexdigest() == DONOR_SHA256,
        'RC8 界面图或许可不符',
    )
    return files


def _migrate(temp: Path, donor: Path, core: Path) -> Path:
    source = ROOT / 'para_tranz/temporary_scripts/MigrateUiArtworkRc9.java'
    _check_ancestors(source)
    classes = temp / 'art-classes'
    classes.mkdir()
    output = temp / 'artwork'
    subprocess.run(
        ['javac', '-encoding', 'UTF-8', '--release', '17', '-d', classes, source],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-Djava.awt.headless=true',
            f'-Djava.io.tmpdir={temp}',
            '-cp',
            classes,
            'MigrateUiArtworkRc9',
            donor,
            core,
            output,
        ],
        cwd=ROOT,
        check=True,
    )
    return output / 'overlay'


def prepare(temp: Path, core: Path, stock: dict[str, str]) -> dict[str, bytes]:
    require(VERSION not in stock and LICENSE not in stock, '原版已有汉化包元数据')
    images = {k: stock[k] for k in ART if k in stock}
    require(
        hashlib.sha256(encode(images)).hexdigest() == STOCK_SHA256, 'RC9 对照图不符'
    )
    donor = ROOT / 'localization'
    files = _donors(donor)
    overlay = _migrate(temp, donor, core)
    expected = {k: hashlib.sha256(files[k]).hexdigest() for k in ART}
    assert_tree(expected | {'graphics': 'dir', 'graphics/ui': 'dir'}, tree(overlay))
    return files

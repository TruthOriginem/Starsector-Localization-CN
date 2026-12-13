"""固定 RC8 预览输入及清单。只从磁盘枚举文件，不把清单中的路径用于读写。"""

import hashlib
import json
import ntpath
import os
import tempfile
from pathlib import Path

import rc8_baseline as baseline
from preview_zip import _check_ancestors, _check_path
from rc8_baseline import JARS, OVERLAY, STATIC, require
from rc8_fonts import compare_fonts

COMMITS = {
    'lantinghei': 'ed502bf9e2adea4f530bf9cb8efb5c18157fe174',
    'simsong': 'f388fc6992df92f24de3e9f2f750ae4e267f6ddf',
    'zongyi': '023e8222bed8c11a4a89c087cdf23a42bbeaacfc',
}
ALEXSON = '5e68dcab9450dd71edcd8711574dbbbb9878e58d'
GAME = '0.98a-RC8'
TARGET = f'{GAME}/windows/x86_64'
VERSION = '2026.12.07'
FILE_COUNT = 779
COVER = {name.removeprefix('localization/') for name in OVERLAY}
SNAPSHOT = {
    'ok': True,
    'snapshot_files': 103,
    'snapshot_entries': 37373,
    'differences': [],
    'untouched_files': ['data/campaign/reports.json'],
}


def isolated(path: Path, *, new: bool) -> Path:
    require(
        path.is_absolute() and '..' not in path.parts, '请使用绝对路径且不要包含 ..'
    )
    _check_ancestors(path.parent if new else path)
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    root = baseline.ROOT.resolve(strict=True)
    resolved = (
        path.parent.resolve(strict=True) / path.name
        if new
        else path.resolve(strict=True)
    )
    require(
        resolved != temp
        and resolved.is_relative_to(temp)
        and not resolved.is_relative_to(root)
        and not root.is_relative_to(resolved)
        and not ntpath.isreserved(resolved.name),
        '仅允许仓库外 TEMP 下的独立路径',
    )
    if new:
        require(not os.path.lexists(resolved), '输出已存在')
        for parent in resolved.parents:
            require(
                not any(
                    os.path.lexists(parent / marker)
                    for marker in ('manifest.json', 'receipt.json', '.git')
                ),
                '输出不能嵌入已有产物或工作区',
            )
    else:
        require(resolved.is_dir(), '预览输入必须是目录')
    return resolved


def check_audit(audit: dict, snapshot: dict) -> None:
    require(snapshot == SNAPSHOT, '快照往返与固定基准不符')
    require(
        audit['mode'] == 'offline-baseline-only'
        and audit['release_ready'] is False
        and audit['game_version'] == GAME
        and audit['platform'] == 'windows'
        and audit['commits'] == COMMITS
        and audit['alexson'] == ALEXSON,
        '基准输入不符',
    )
    require(
        audit['clean_import']['counts']
        == {'identical': 50, 'line_endings': 661, 'different': 64}
        and audit['incremental_import']['counts']
        == {'identical': 51, 'line_endings': 724}
        and audit['inputs']['unmapped_snapshots'] == snapshot['untouched_files']
        and audit['inputs']['snapshot_entries']['data/campaign/reports.json'] == 99
        and audit['inputs']['mappings'] == 102,
        '旧模板或快照范围发生变化',
    )
    warnings = audit['clean_warnings']
    require(
        warnings == audit['incremental_warnings']
        and len(warnings) == 3
        and all(
            key in line and detail in line
            for (key, detail), line in zip(
                (
                    ('ise_offerBribeSelNotEnough$', 'ESCAPE'),
                    ('PLLeaveThreatsC2$', '再也不能加入联盟'),
                    ('spacers_manual_campaign.txt', '未写入译文'),
                ),
                warnings,
                strict=True,
            )
        ),
        '导入告警发生变化',
    )
    for stage in (
        'original_jar_comparison',
        'localized_jar_comparison',
        'incremental_jar_comparison',
    ):
        require(
            set(audit[stage]) == set(JARS)
            and all(item['byte_identical'] is True for item in audit[stage].values()),
            'Jar 与固定基准不符',
        )
    require(audit['review_required'] == baseline.review_findings(audit), '复核项不完整')


def inventory(folder: Path, audit: dict) -> dict:
    """拒绝空目录、重解析点或同名覆盖；来源分类与 M0 实际参与映射的文件一致。"""
    files = audit['incremental_import']['files']
    expected = set(files) | set(JARS)
    require(len(expected) == FILE_COUNT and STATIC <= expected, '预览文件基准不完整')
    result = {}

    def walk(parent: Path) -> None:
        names = set()
        for child in sorted(parent.iterdir()):
            _check_path(child)
            key = child.name.casefold()
            require(
                key not in names and not ntpath.isreserved(child.name),
                f'路径冲突：{child}',
            )
            names.add(key)
            if child.is_dir():
                walk(child)
                continue
            name = child.relative_to(folder).as_posix()
            require(name in expected, f'额外文件：{name}')
            if name in COVER:
                owner = 'font-profile'
            elif name in JARS:
                owner = 'rebuilt-jar'
            else:
                owner = files[name]['source']
            with child.open('rb') as stream:
                result[name] = {
                    'owner': owner,
                    'sha256': hashlib.file_digest(stream, 'sha256').hexdigest(),
                }
        require(bool(names), f'空目录：{parent}')

    _check_ancestors(folder)
    walk(folder)
    require(set(result) == expected, '预览文件缺失')
    return result


def manifest(root: Path, audit: dict, snapshot: dict) -> dict:
    check_audit(audit, snapshot)
    profiles = {}
    default = root / 'lantinghei'
    for font in COMMITS:
        folder = root / font
        items = inventory(folder, audit)
        meta = json.loads((folder / 'localization_version.json').read_bytes())
        require(meta['version'] == VERSION, '汉化版本不符')
        if font != 'lantinghei':
            require(
                compare_fonts(default, folder, font) == audit['font_profiles'][font],
                '字体检查不一致',
            )
        for other, previous in profiles.items():
            diff = {name for name in items if items[name] != previous[name]}
            require(diff == COVER, f'{other}/{font} 覆盖范围不符')
        profiles[font] = items
    return {
        'schema': 1,
        'target': TARGET,
        'version': VERSION,
        'mode': 'baseline-preview-only',
        'complete': True,
        'release_ready': False,
        'audit': audit,
        'snapshot': snapshot,
        'profiles': profiles,
    }


def encode(data: dict) -> bytes:
    return (
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + '\n'
    ).encode('utf-8')


def verify(root: Path, digest: str, target: str, font: str) -> dict:
    root = isolated(root, new=False)
    require(target == TARGET and font in COMMITS, '预览目标不符')
    require(
        {p.name for p in root.iterdir()} == set(COMMITS) | {'manifest.json'},
        '预览目录不完整或有额外文件',
    )
    path = root / 'manifest.json'
    _check_path(path)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, '清单摘要不符')
    data = json.loads(raw)
    # 按规范格式重建并逐字节比较，也会拒绝重复 JSON 键或布尔值被数字替换。
    require(
        encode(manifest(root, data['audit'], data['snapshot'])) == raw,
        '清单或预览文件已变化',
    )
    return data

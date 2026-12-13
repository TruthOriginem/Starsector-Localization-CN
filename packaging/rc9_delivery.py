"""Windows RC9 离线三字体 ZIP 与可逆安装演练，不调用安装器或启动游戏。"""

import argparse
import base64
import itertools
import json
import os
import shutil
import stat
import zipfile
from pathlib import Path

from preview_manifest import encode, isolated
from preview_zip import _check_ancestors, build_zip
from rc8_archives import compare_jar
from rc8_baseline import JARS, require
from rc8_fonts import FONT_NAMES, _font, _png
from rehearsal_audit import _index, assert_tree, managed_parts, tree
from rehearsal_settings import patch_settings
from rehearsal_transaction import SETTINGS
from windows_preview import copy_inputs, staging
from windows_rehearsal import _exercise

FACES = {'lantinghei': '方正兰亭中粗黑', 'simsong': '宋体', 'zongyi': '方正综艺'}
STEMS = (
    *FONT_NAMES,
    'orbitron12condensed',
    'orbitron20aa',
    'orbitron20aabold',
    'orbitron24aa',
    'orbitron24aabold',
    'victor14',
    'victor16',
)
FONTS = {f'graphics/fonts/{stem}{ext}' for stem in STEMS for ext in ('.fnt', '_0.png')}
DIFFERENCES = {name for name in FONTS if name.startswith('graphics/fonts/insignia')}
ADDED = {'graphics/fonts/orbitron12condensed_0.png'}
PLANETS = 'data/config/planets.json'
RECEIPTS = {'ordinary-site-delta.tsv', 'ordinary-writes.tsv', 'structure-patches.tsv'}


def _files(entries):
    return {k for k, v in entries.items() if v != 'dir'}


def check_layers(layers: dict) -> None:
    require(layers.keys() == FACES.keys(), '三种字体不完整')
    for name, layer in layers.items():
        require(
            _files(layer) == FONTS
            and layer.keys() == FONTS | {'graphics', 'graphics/fonts'},
            f'字体层文件不符：{name}',
        )
    for a, b in itertools.combinations(layers, 2):
        diff = {k for k in FONTS if layers[a][k] != layers[b][k]}
        require(diff == DIFFERENCES, f'字体差异不符：{a} / {b}')


def _check_fonts(root: Path, profile: str) -> None:
    for stem in STEMS:
        descriptor = root / 'graphics/fonts' / (stem + '.fnt')
        atlas = descriptor.with_name(stem + '_0.png')
        raw = descriptor.read_bytes()
        if stem in FONT_NAMES:
            require(
                FACES[profile].encode() in raw.splitlines()[0],
                f'字体身份不符：{descriptor}',
            )
        _font(raw, descriptor, _png(atlas.read_bytes(), atlas), atlas.name)


def unpack(package: Path, destination: Path, expected: dict[str, str]) -> None:
    """只用本次构建的本地清单确定目标，不解压不受信任的外部 ZIP。"""
    _index(expected)
    _check_ancestors(destination.parent)
    require(not os.path.lexists(destination), '解包目标已存在')
    names = {
        'localization/' + k + ('/' if v == 'dir' else ''): k
        for k, v in expected.items()
    }
    with zipfile.ZipFile(package) as archive:
        infos = archive.infolist()
        require(
            len(infos) == len(names)
            and {i.orig_filename for i in infos} == names.keys(),
            'ZIP 成员清单不符',
        )
        for info in infos:
            kind = stat.S_IFMT(info.external_attr >> 16)
            require(
                info.filename == info.orig_filename
                and not info.external_attr & 0x400
                and kind in (0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG)
                and (not info.is_dir() or info.file_size == 0),
                'ZIP 成员类型异常',
            )
        destination.mkdir()
        for member, relative in sorted(names.items()):
            path = destination / relative
            if member.endswith('/'):
                path.mkdir()
            else:
                with archive.open(member) as src, path.open('xb') as dst:
                    shutil.copyfileobj(src, dst)
    require(tree(destination) == expected, 'ZIP 内容不符')


def _check_data(baseline, common):
    require(
        baseline.keys() == common.keys()
        and {k for k in baseline if baseline[k] != common[k]} == {SETTINGS, PLANETS},
        '非 Jar 数据与原始对账结果不符',
    )


def _check_writes(root, jar, counts, holds):
    rows = json.loads((root / 'snapshots' / (jar + '.json')).read_bytes())
    index = {r['key']: r for r in rows}
    require(
        len(index) == len(rows) == counts + holds['candidate_holds']
        and all(k.startswith(jar + '#') for k in index),
        '快照缺项、重复或跨包',
    )
    previous = holds['previous_stages']
    require(
        holds['candidate_writes'] == counts
        and len(previous)
        == holds['original_writes'] - counts
        == holds['candidate_holds'] - holds['previous_holds']
        and all(index[k]['stage'] == 0 and v in (1, 3) for k, v in previous.items()),
        '隔离状态不符',
    )
    seen, sites = set(), set()
    for line in (
        (root / 'writes' / (jar + '.writes.tsv'))
        .read_text(encoding='utf-8')
        .splitlines()
    ):
        key, owner, method, desc, pos, source, target = line.split('\t')
        row = index[key]
        site = (owner, method, desc, int(pos))
        require(
            key not in seen
            and site not in sites
            and row['stage'] in (1, 3)
            and base64.b64decode(source, validate=True) == row['original'].encode()
            and base64.b64decode(target, validate=True) == row['translation'].encode(),
            f'写入点重复或与快照不符：{key}',
        )
        seen.add(key)
        sites.add(site)
    require(len(seen) == counts, '写入数不符')


def _verify_candidates(candidate: Path, reference: Path, common: dict) -> dict:
    for root in (candidate, reference):
        require(
            tree(root / 'reviewed').keys() == set(JARS) | RECEIPTS, '四包或回执不完整'
        )
        require(
            tree(root / 'overlay').get(PLANETS) == common[PLANETS],
            '星体配置与隔离结果不同',
        )
        counts = (
            (root / 'reviewed/ordinary-writes.tsv')
            .read_text(encoding='utf-8')
            .splitlines()
        )
        require(
            counts
            == ['jar\twrites', 'starfarer.api.jar\t6620', 'starfarer_obf.jar\t4350'],
            '普通写入回执不符',
        )
    for sub in ('snapshots', 'writes'):
        a, b = tree(candidate / sub), tree(reference / sub)
        suffix = '.json' if sub == 'snapshots' else '.writes.tsv'
        require(set(a) == {jar + suffix for jar in JARS[:2]}, f'缺少对应输入：{sub}')
        assert_tree(a, b)
    for name in ['quarantine.json', *('reviewed/' + n for n in RECEIPTS)]:
        for root in (candidate, reference):
            _check_ancestors(root / name)
        require(
            (candidate / name).read_bytes() == (reference / name).read_bytes(),
            f'候选回执漂移：{name}',
        )
    quarantine = json.loads((candidate / 'quarantine.json').read_bytes())
    require(set(quarantine) == set(JARS[:2]), '隔离清单跨包')
    for jar, count, withdrawn in zip(JARS[:2], (6620, 4350), (27, 30), strict=True):
        require(len(quarantine[jar]['previous_stages']) == withdrawn, '撤回数不符')
        _check_writes(candidate, jar, count, quarantine[jar])
    results = {}
    for jar in JARS:
        a, b = (root / 'reviewed' / jar for root in (candidate, reference))
        require(not a.samefile(b), '两轮重建必须提供独立文件')
        results[jar] = compare_jar(a, b)
    require(sum(r['entries'] for r in results.values()) == 6795, '重建包规模不符')
    return results


def _sources(core, data, baseline_data, fonts, candidate, reference, output):
    output = isolated(output, new=True)
    inputs = [core, data, baseline_data, fonts, candidate, reference]
    for path in inputs:
        require(
            path.is_absolute() and '..' not in path.parts and path.is_dir(),
            '输入必须是绝对目录',
        )
        _check_ancestors(path)
    for a, b in itertools.combinations(
        [*(p.resolve(strict=True) for p in inputs), output], 2
    ):
        require(not a.is_relative_to(b) and not b.is_relative_to(a), '输入输出路径重叠')
    return output


def build(
    core: Path,
    data: Path,
    baseline_data: Path,
    fonts: Path,
    candidate: Path,
    reference: Path,
    output: Path,
) -> dict:
    output = _sources(core, data, baseline_data, fonts, candidate, reference, output)
    stock, common = tree(core), tree(data)
    require(
        len(_files(stock)) == 5599 and len(_files(common)) == 678,
        'RC9 核心或数据规模异常',
    )
    _check_data(tree(baseline_data), common)
    for name in _files(common):
        require(
            managed_parts(name)[0] == 'data' and name in stock and stock[name] != 'dir',
            f'非原版数据：{name}',
        )
    require(
        {SETTINGS, PLANETS, 'data/campaign/rules.csv'} <= _files(common), '缺少合包配置'
    )
    translated = (data / SETTINGS).read_bytes()
    require(
        patch_settings((core / SETTINGS).read_bytes(), translated) == translated,
        '开关、配色或无关设置漂移',
    )
    comparisons = _verify_candidates(candidate, reference, common)
    jars = candidate / 'reviewed'
    shared = common | {k: v for k, v in tree(jars).items() if k in JARS}
    locations = {
        n: fonts / ('lanting' if n == 'lantinghei' else n) / 'overlay' for n in FACES
    }
    layers = {n: tree(folder) for n, folder in locations.items()}
    check_layers(layers)
    require((_files(shared) | FONTS) - _files(stock) == ADDED, '非预期新增文件')
    for name in (
        'victor10.fnt',
        'victor10_0.png',
        'victor10-1.fnt',
        'orbitron12.fnt',
        'orbitron12_0.png',
    ):
        require(f'graphics/fonts/{name}' in _files(stock), '缺少原版共享字体')
    with staging(output) as (temp, ready):
        profiles = {}
        for name, folder in locations.items():
            _check_fonts(folder, name)
            expected = shared | layers[name]
            work = temp / 'pack' / name
            overlay = work / 'localization'
            copy_inputs(data, overlay)
            copy_inputs(folder / 'graphics', overlay / 'graphics')
            for jar in JARS:
                shutil.copyfile(jars / jar, overlay / jar)
            assert_tree(expected, tree(overlay))
            package = ready / (name + '.zip')
            build_zip(work, package)
            unpack(package, temp / name, expected)
            profiles[name] = {
                k: {'sha256': v} for k, v in expected.items() if v != 'dir'
            }
        copy_inputs(core, temp / 'game/starsector-core')
        assert_tree(stock, tree(temp / 'game/starsector-core'))
        results = _exercise(
            temp, temp, profiles, expected_added=ADDED, cover=DIFFERENCES
        )
        assert_tree(stock, tree(core))
        report = dict(
            mode='isolated-files-only',
            target='0.98.5a-RC9/windows/x86_64',
            release_ready=False,
            installer_run=False,
            game_run=False,
            payload_files=len(profiles['lantinghei']),
            jar_comparison=comparisons,
            profiles=profiles,
            **results,
        )
        (ready / 'report.json').write_bytes(encode(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        'core',
        'data',
        'baseline-data',
        'fonts',
        'candidate',
        'reference',
        'output',
    ):
        parser.add_argument('--' + name, required=True, type=Path)
    result = build(**vars(parser.parse_args()))
    print(
        result['target'],
        result['payload_files'],
        len(result['switches']),
        result['initial_tree_restored'],
    )


if __name__ == '__main__':
    main()

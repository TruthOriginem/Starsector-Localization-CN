"""Windows RC9 离线三字体 ZIP、可选独立包编译与文件演练，不执行安装器或游戏。"""

import argparse
import hashlib
import itertools
import json
import os
import shutil
import stat
import sys
import tempfile
import zipfile
from pathlib import Path

import rc9_extras
import rc9_handoff
from game_integrity import installer_api_hash
from preview_inno import build_exe
from preview_manifest import encode, isolated
from preview_zip import _check_ancestors, build_zip
from rc8_archives import compare_jar
from rc8_baseline import JARS, ROOT, require
from rc8_fonts import FONT_NAMES, _png, glyph_sizes
from rehearsal_audit import _index, assert_tree, managed_parts, tree
from rehearsal_settings import design_type_lines, patch_settings
from rehearsal_transaction import SETTINGS
from windows_preview import copy_inputs, staging
from windows_rehearsal import _exercise

# 复用同一检出的离线校验器；独立启动打包脚本时不依赖已安装的项目包。
sys.path.insert(0, str(ROOT))
try:
    from para_tranz.jar_loader import v3_catalog
    # 只重放历史隔离预览，不能将旧的状态筛选用于正式构建。
    from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
    from para_tranz.json_loader.alexson import AlexsonParser, Object, String
    from para_tranz.json_loader.json_file import _make_field_path
    from para_tranz.temporary_scripts import (
        verify_jar_v3_obf_player_xp_bonus_max_mult as builder,
    )
    from para_tranz.temporary_scripts.design_type_aliases import add_design_type_aliases
    from para_tranz.temporary_scripts.migrate_rc9_localization_switches import (
        materialize,
    )
finally:
    sys.path.pop(0)

V3 = ROOT / 'para_tranz/jar_v3'
# 固定本批预览不得写入的控制键。只作独立验收断言，不参与生成映射或授权。
WITHDRAWN = {
    JARS[0]: (575, 625, 626, 627, *range(1018, 1024), 1853, 1854, *range(5855, 5870)),
    JARS[1]: (1951, *range(2045, 2054), *range(2066, 2082), *range(2169, 2173)),
}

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
EXPECTED_JAR_ENTRIES = 6795
# 由封存层重放 rc9_anh_amounts 后独立取得。只锁定本批预览，不是译审许可。
COMMON_DATA_SHA256 = '524b6e8d7a8fe1107da2339d0ad7397b60c22ef4529464c8694269b8cc511f32'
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


def _read_glyphs(root: Path, stem: str, face: str | None = None) -> dict:
    descriptor = root / 'graphics/fonts' / (stem + '.fnt')
    atlas = descriptor.with_name(stem + '_0.png')
    raw = descriptor.read_bytes()
    if face is not None:
        require(
            face.encode() in raw.splitlines()[0],
            f'字体身份不符：{descriptor}',
        )
    return glyph_sizes(raw, descriptor, _png(atlas.read_bytes(), atlas), atlas.name)


def _font_review(fonts: dict, victor10: dict, translations: dict[str, str]) -> dict:
    """只列静态复核线索。字形存在不证明可读，字体并集也不是运行时回退链。"""

    def missing(available, texts):
        result = {}
        for key, text in texts.items():
            absent = {c for c in text if not c.isspace() and ord(c) not in available}
            if absent:
                result[key] = ''.join(sorted(absent))
        return result

    # RC9 WeaponGroupDialog 两行提示指定原版 victor10，不使用字体层默认字体。
    hints = {f'{JARS[1]}#{i:06d}' for i in (3331, 3332)}
    checked = {k: translations[k] for k in sorted(hints & translations.keys())}
    available = set().union(*fonts.values())
    small = {}
    for stem, sizes in fonts.items():
        # 本批宋体大字号有 2×4 汉字及 1×3 全角标点。勿将空格、花括号列为缺字。
        chars = sorted(
            chr(code)
            for code, (width, height) in sizes.items()
            if (0x4E00 <= code <= 0x9FFF or 0xFF01 <= code <= 0xFF60)
            and width * height <= 9
        )
        if chars:
            small[stem] = ''.join(chars)
    return {
        'active_jar_translations': len(translations),
        'missing_from_layer_union': missing(available, translations),
        'victor10_checked_keys': list(checked),
        'missing_from_victor10': missing(victor10, checked),
        'small_cjk_rectangles': small,
    }


def _check_fonts(root: Path, profile: str) -> dict:
    return {
        stem: _read_glyphs(root, stem, FACES[profile] if stem in FONT_NAMES else None)
        for stem in STEMS
    }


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


def _common_data_digest(entries: dict[str, str]) -> str:
    # 保留目录和路径；这两个配置的前后版本另由 _check_configs 重放。
    shared = {k: v for k, v in entries.items() if k not in (SETTINGS, PLANETS)}
    return hashlib.sha256(encode(shared)).hexdigest()


def _check_data(baseline, common):
    require(
        baseline.keys() == common.keys()
        and {k for k in baseline if baseline[k] != common[k]} == {SETTINGS, PLANETS},
        '非 Jar 数据与原始对账结果不符',
    )
    require(
        _common_data_digest(baseline) == COMMON_DATA_SHA256,
        '非 Jar 共同文件与本批独立重放结果不符',
    )


def _checked_text(path: Path) -> str:
    _check_ancestors(path)
    return path.read_bytes().decode('utf-8')


def _planet_layers(stock: str, original: str, localized: str) -> tuple[str, str]:
    """从原版逐 ID 重放本批 45 个 name；11 个分类输入必须保留英文。"""
    newline = '\r\n' if '\r\n' in stock else '\n'
    text = stock.replace('\r\n', '\n')
    require(text == original.replace('\r\n', '\n'), '两版星体原文或规格不同')
    root = AlexsonParser(text).parse()
    source = root.get_primary_obj()
    donor = AlexsonParser(localized.replace('\r\n', '\n')).parse().get_primary_obj()
    require(
        str(root).replace('\n', newline) == stock
        and isinstance(source, Object)
        and isinstance(donor, Object)
        and len(source.dict) == 45
        and source.dict.keys() == donor.dict.keys(),
        '星体结构、ID 或换行不符',
    )
    restore = {}
    for key in source.dict:
        item, old = source[key], donor[key]
        require(
            isinstance(item, Object)
            and isinstance(old, Object)
            and 'name' in item.dict
            and 'name' in old.dict
            and isinstance(item['name'], String)
            and isinstance(old['name'], String)
            and old['name'].value.strip()
            and old['name'].value != item['name'].value,
            f'星体名称不符：{key}',
        )
        if key.startswith('star_'):
            restore[key] = item['name']
        item['name'] = old['name']
    require(len(restore) == 11, '星体分类输入数量不符')
    baseline = str(root).replace('\n', newline)
    for key, name in restore.items():
        source[key]['name'] = name
    return baseline, str(root).replace('\n', newline)


def _settings_layers(
    stock: str, original: str, localized: str, snapshot: str
) -> tuple[str, str]:
    # 只用旧快照核对颜色键的对应关系，不采纳 stage，也不从待验文件取 RGBA。
    rows = json.loads(snapshot, object_pairs_hook=v3_snapshot._unique_members)
    require(isinstance(rows, list) and len(rows) == 24, '设计色映射数量不符')
    aliases = {}
    for row in rows:
        require(isinstance(row, dict), '无效设计色映射')
        name, alias = row.get('original'), row.get('translation')
        require(
            isinstance(name, str)
            and isinstance(alias, str)
            and name not in aliases
            and row.get('key')
            == _make_field_path(SETTINGS + '$.designTypeColors', name) + '#key',
            f'设计色名称重复或位置错误：{name}',
        )
        aliases[name] = alias
    baseline = add_design_type_aliases(original, localized, stock, aliases)
    expected, changed = materialize(original, localized, stock, baseline)
    require(
        changed == 2
        and patch_settings(stock.encode('utf-8'), baseline.encode('utf-8'))
        == expected.encode('utf-8'),
        '两个开关或安装设置重放不符',
    )
    return baseline, expected


def _check_configs(core: Path, baseline: Path, data: Path) -> None:
    for name in (PLANETS, SETTINGS):
        inputs = [
            _checked_text(folder / name)
            for folder in (core, ROOT / 'original', ROOT / 'localization')
        ]
        if name == PLANETS:
            before, after = _planet_layers(*inputs)
        else:
            before, after = _settings_layers(
                *inputs, _checked_text(ROOT / 'para_tranz/output' / name)
            )
        require(
            _checked_text(baseline / name) == before, f'非 Jar 基线重放不符：{name}'
        )
        require(_checked_text(data / name) == after, f'非 Jar 交付配置重放不符：{name}')


def _check_writes(
    root: Path, jar: str, counts: int, holds: dict, preview: Path
) -> tuple[dict[str, str], bytes]:
    """从隔离前预览和当前版本绑定重放，不让两份相同的候选清单互证。"""
    for module, folder in ((v3_catalog, 'jar_loader'), (v3_snapshot, 'temporary_scripts')):
        require(
            Path(module.__file__).resolve().parent == ROOT / 'para_tranz' / folder,
            'v3 校验器来自不同检出',
        )
    bindings = V3 / 'bindings/0.98.5a-RC9/windows/post-display'
    name = jar + '.tsv'
    withdrawn = {f'{jar}#{number:06d}' for number in WITHDRAWN[jar]}
    with tempfile.TemporaryDirectory(prefix='rc9-writes-') as folder:
        manifest = Path(folder) / name
        groups = V3 / 'review_groups' / name
        percent = bindings / (jar + '.literal-percent.tsv') if jar == JARS[0] else None
        stable = V3 / 'stable' / name
        for path in (stable, bindings / name, groups, percent):
            if path is not None:
                _check_ancestors(path)
        v3_catalog.merge_manifest(stable, bindings / name, manifest)
        sites = v3_snapshot._read_manifest(manifest)

        def replay(
            source: Path, filename: str, expected_count: int
        ) -> tuple[list[dict], bytes]:
            snapshot = source / filename
            writes = source / 'writes' / (jar + '.writes.tsv')
            _check_ancestors(snapshot)
            _check_ancestors(writes)
            raw = snapshot.read_bytes()
            staged = Path(folder) / snapshot.name
            staged.write_bytes(raw)
            emitted = staged.with_suffix('.writes.tsv')
            actual = v3_snapshot.import_snapshot(
                manifest,
                staged,
                emitted,
                review_groups=groups,
                literal_percent_sites=percent,
            )
            plan = emitted.read_bytes()
            require(
                actual == expected_count and plan == writes.read_bytes(),
                f'写入清单与版本绑定、快照不符：{snapshot}',
            )
            return json.loads(raw, object_pairs_hook=v3_snapshot._unique_members), plan

        before, _ = replay(
            preview, jar + '.guard-pass-preview.json', counts + len(withdrawn)
        )
        # 交给 Java 的是本次重放结果，不再从外部候选目录读取清单。
        rows, writes = replay(root, 'snapshots/' + jar + '.json', counts)

    # 上游预览的原文、草稿、上下文和行序不变；只允许指定控制键从 3 撤回到 0。
    stages = {}
    for old, row in zip(before, rows, strict=True):
        key = row['key']
        require(
            key.startswith(jar + '#') and row['translation'] == sites[key].draft,
            f'跨包或隔离草稿漂移：{key}',
        )
        require(row['stage'] in (0, 1, 3), f'隔离快照状态异常：{key}')
        restored = row | {'stage': 3} if key in withdrawn else row
        require(restored == old, f'隔离前后快照不符：{key}')
        stages[key] = row['stage']
    require(
        sum(stage != 0 for stage in stages.values()) == counts, '写入状态与回执不符'
    )
    expected = {
        'original_writes': counts + len(withdrawn),
        'candidate_writes': counts,
        'previous_holds': len(sites) - counts - len(withdrawn),
        'candidate_holds': len(sites) - counts,
    }
    require(
        isinstance(holds, dict)
        and holds.keys() == expected.keys() | {'previous_stages'}
        and all(type(holds[k]) is int and holds[k] == v for k, v in expected.items()),
        f'隔离计数不符：{jar}',
    )
    previous = holds['previous_stages']
    require(
        isinstance(previous, dict)
        and previous.keys() == withdrawn
        and all(
            type(value) is int and value == 3 and stages.get(key) == 0
            for key, value in previous.items()
        ),
        f'撤回键或状态不符：{jar}',
    )
    return {r['key']: r['translation'] for r in rows if r['stage']}, writes


def _verify_rebuild(core: Path, reviewed: Path, plans: dict[str, bytes]) -> dict:
    """两轮可能同时拿错包。用本次检出的源码、映射和重放清单做第三次对照。"""
    require(builder.ROOT == ROOT, 'Jar 构建器来自不同检出')
    require(set(plans) == set(JARS[:2]), '重建清单跨包或缺失')
    maps = ROOT / 'jar_pre_processing/mappings/0.98.5a-RC9'
    tiny = [maps / 'windows/display' / (jar + '.tiny') for jar in JARS[:2]]
    for path in [maps / 'structure', *tiny]:
        _check_ancestors(path)
    with tempfile.TemporaryDirectory(prefix='rc9-rebuild-') as folder:
        work = Path(folder)
        writes = work / 'writes'
        writes.mkdir()
        for jar, plan in plans.items():
            (writes / (jar + '.writes.tsv')).write_bytes(plan)
        cp = builder.compile_builder(work)
        rebuilt = work / 'rebuilt'
        log = work / 'build.log'
        try:
            builder.run_rc9_build(cp, core, *tiny, writes, rebuilt, log)
        except RuntimeError as exc:
            detail = (
                log.read_text(encoding='utf-8')[-2000:] if log.is_file() else str(exc)
            )
            raise RuntimeError(f'RC9 源码重建失败：{detail}') from exc
        require(tree(rebuilt).keys() == set(JARS) | RECEIPTS, '源码重建产物不完整')
        for name in sorted(RECEIPTS):
            require(
                (rebuilt / name).read_bytes() == (reviewed / name).read_bytes(),
                f'源码重建回执不同：{name}',
            )
        entries = {
            jar: compare_jar(rebuilt / jar, reviewed / jar)['entries'] for jar in JARS
        }
        return {'entries': entries, 'receipts': sorted(RECEIPTS)}


def _verify_candidates(
    candidate: Path, reference: Path, common: dict, preview: Path, core: Path
) -> tuple[dict, dict[str, str], dict]:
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
    quarantine = json.loads(
        (candidate / 'quarantine.json').read_bytes(),
        object_pairs_hook=v3_snapshot._unique_members,
    )
    require(
        isinstance(quarantine, dict) and set(quarantine) == set(JARS[:2]),
        '隔离清单跨包',
    )
    translations = {}
    plans = {}
    for jar, count in zip(JARS[:2], (6620, 4350), strict=True):
        texts, plans[jar] = _check_writes(
            candidate, jar, count, quarantine[jar], preview
        )
        translations.update(texts)
    results = {}
    for jar in JARS:
        a, b = (root / 'reviewed' / jar for root in (candidate, reference))
        require(not a.samefile(b), '两轮重建必须提供独立文件')
        results[jar] = compare_jar(a, b)
    require(
        sum(r['entries'] for r in results.values()) == EXPECTED_JAR_ENTRIES,
        '重建包规模不符',
    )
    return results, translations, _verify_rebuild(core, candidate / 'reviewed', plans)


def _sources(
    core, data, baseline_data, fonts, candidate, reference, preview, output, iscc=None
):
    output = isolated(output, new=True)
    inputs = [core, data, baseline_data, fonts, candidate, reference, preview]
    for path in inputs:
        require(
            path.is_absolute() and '..' not in path.parts and path.is_dir(),
            '输入必须是绝对目录',
        )
        _check_ancestors(path)
    paths = [*(p.resolve(strict=True) for p in inputs), output]
    if iscc is not None:
        require(
            iscc.is_absolute()
            and '..' not in iscc.parts
            and iscc.name.lower() == 'iscc.exe'
            and iscc.is_file(),
            '请显式提供可信 Inno Setup 6 编译器 ISCC.exe 的绝对路径',
        )
        _check_ancestors(iscc)
        paths.append(iscc.resolve(strict=True))
    for a, b in itertools.combinations(paths, 2):
        require(not a.is_relative_to(b) and not b.is_relative_to(a), '输入输出路径重叠')
    return output


def _check_compilation(
    work: Path, files: set[str], log: bytes, fragment: bytes
) -> None:
    """核对 ISCC 的编译输入，不推断 EXE 解包内容或安装行为。"""
    loc = work / 'localization'
    lines = design_type_lines((loc / SETTINGS).read_bytes())
    colors = [
        line
        for line in fragment.decode('utf-8').splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]
    require(len(lines) == 24 and colors == lines, '安装器配色片段与本体设置不符')
    expected = {str(loc / name) for name in files - {SETTINGS}}
    expected.add(str(work / 'packaging/settings_patch/designTypeColors_zh.txt'))
    packed = [
        os.path.normpath(line.strip().removeprefix('Compressing: '))
        for line in log.decode('utf-8').splitlines()
        if line.lstrip().startswith('Compressing: ')
    ]
    require(
        b'Successful compile' in log
        and len(packed) == len(expected)
        and set(packed) == expected,
        'ISCC 编译清单不符，须排除整份设置且仅加入一份配色片段',
    )


def _compile_installers(temp: Path, ready: Path, iscc: Path, shared, layers) -> dict:
    fragments = {}
    installers = {}
    for name in FACES:
        work = temp / 'pack' / name
        expected = shared | layers[name]
        files = _files(expected)
        exe = ready / f'{name}-preview.exe'

        def audit(log, fragment, work=work, files=files, name=name):
            _check_compilation(work, files, log, fragment)
            fragments[name] = fragment

        assert_tree(expected, tree(work / 'localization'))
        build_exe(
            work,
            exe,
            version=rc9_extras.PREVIEW,
            game_version=rc9_extras.GAME,
            font=name,
            iscc=iscc,
            source=ROOT / 'packaging',
            audit_translation=audit,
        )
        assert_tree(expected, tree(work / 'localization'))
        with exe.open('rb') as stream:
            require(stream.read(2) == b'MZ', '安装器文件头异常')
            stream.seek(0)
            installers[name] = dict(
                file=exe.name,
                sha256=hashlib.file_digest(stream, 'sha256').hexdigest(),
                localization_files=len(files) - 1,
            )
    require(
        fragments.keys() == FACES.keys() and len(set(fragments.values())) == 1,
        '三体安装器配色片段缺失或不一致',
    )
    return dict(
        version=rc9_extras.PREVIEW,
        profiles=installers,
        palette_entries=24,
        palette_sha256=hashlib.sha256(fragments['lantinghei']).hexdigest(),
    )


def build(
    core: Path,
    data: Path,
    baseline_data: Path,
    fonts: Path,
    candidate: Path,
    reference: Path,
    preview: Path,
    output: Path,
    *,
    iscc: Path | None = None,
    extended_preview: bool = False,
) -> dict:
    output = _sources(
        core, data, baseline_data, fonts, candidate, reference, preview, output, iscc
    )
    stock, common = tree(core), tree(data)
    require(
        len(_files(stock)) == 5599 and len(_files(common)) == 678,
        'RC9 核心或数据规模异常',
    )
    require(
        stock.get('starfarer.api.zip') == installer_api_hash(rc9_extras.GAME),
        '游戏版本不符',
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
    _check_configs(core, baseline_data, data)
    jars = candidate / 'reviewed'
    reviewed = tree(jars)
    comparisons, translations, rebuild = _verify_candidates(
        candidate, reference, common, preview, core
    )
    assert_tree(reviewed, tree(jars))
    shared = common | {k: reviewed[k] for k in JARS}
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
        added = ADDED
        extras = {}
        metadata = {}
        cover = DIFFERENCES
        if extended_preview:
            extras = rc9_extras.prepare(temp, core, stock)
            require(
                extras.keys() == rc9_extras.ART | {rc9_extras.LICENSE},
                '扩展预览文件范围不符',
            )
            shared['graphics/ui'] = 'dir'
            shared.update({k: hashlib.sha256(v).hexdigest() for k, v in extras.items()})
            added = ADDED | {rc9_extras.LICENSE, rc9_extras.VERSION}
            cover = DIFFERENCES | {rc9_extras.VERSION}
            metadata = {name: rc9_extras.metadata(name) for name in FACES}
            for name, info in metadata.items():
                layers[name][rc9_extras.VERSION] = hashlib.sha256(
                    encode(info)
                ).hexdigest()
        victor10 = _read_glyphs(core, 'victor10')
        profiles = {}
        font_review = {}
        artifacts = {}
        for name, folder in locations.items():
            fonts_for_profile = _check_fonts(folder, name)
            font_review[name] = _font_review(fonts_for_profile, victor10, translations)
            expected = shared | layers[name]
            work = temp / 'pack' / name
            overlay = work / 'localization'
            copy_inputs(data, overlay)
            copy_inputs(folder / 'graphics', overlay / 'graphics')
            if extended_preview:
                (overlay / 'graphics/ui').mkdir()
                files = extras | {rc9_extras.VERSION: encode(metadata[name])}
                for path, content in files.items():
                    with (overlay / path).open('xb') as stream:
                        stream.write(content)
            for jar in JARS:
                shutil.copyfile(jars / jar, overlay / jar)
            assert_tree(expected, tree(overlay))
            package = ready / (name + '.zip')
            build_zip(work, package)
            artifacts[package.name] = rc9_handoff.file_digest(package)
            unpack(package, temp / name, expected)
            profiles[name] = {
                k: {'sha256': v} for k, v in expected.items() if v != 'dir'
            }
        copy_inputs(core, temp / 'game/starsector-core')
        assert_tree(stock, tree(temp / 'game/starsector-core'))
        results = _exercise(temp, temp, profiles, expected_added=added, cover=cover)
        report = dict(
            mode='isolated-files-only',
            target=rc9_handoff.TARGET,
            release_ready=False,
            installer_run=False,
            game_run=False,
            payload_files=len(profiles['lantinghei']),
            jar_comparison=comparisons,
            source_rebuild=rebuild,
            font_review=font_review,
            profiles=profiles,
            **results,
        )
        if extended_preview:
            report['mode'] = 'extended-offline-preview'
            report['metadata'] = metadata
        if iscc is not None:
            report['installer_compile'] = _compile_installers(
                temp, ready, iscc, shared, layers
            )
            for item in report['installer_compile']['profiles'].values():
                artifacts[item['file']] = item['sha256']
        assert_tree(stock, tree(core))
        raw = encode(report)
        artifacts['report.json'] = hashlib.sha256(raw).hexdigest()
        (ready / 'report.json').write_bytes(raw)
        kind = 'zip-exe' if iscc is not None else 'zip'
        if extended_preview:
            kind = 'extended-' + kind
        digest = rc9_handoff.check_staged(ready, kind, artifacts)
    # 只有整个暂存目录成功交付后才输出，摘要须在交付目录外独立保存。
    print('handoff-sha256', report['target'], kind, digest)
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
        'preview',
        'output',
    ):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument(
        '--iscc', type=Path, help='可选：用指定的 ISCC.exe 编译独立预览包'
    )
    parser.add_argument(
        '--extended-preview',
        action='store_true',
        help='另含四张界面图、许可和无更新地址的预览版本文件',
    )
    result = build(**vars(parser.parse_args()))
    print(
        result['target'],
        result['payload_files'],
        len(result['switches']),
        result['initial_tree_restored'],
    )


if __name__ == '__main__':
    main()

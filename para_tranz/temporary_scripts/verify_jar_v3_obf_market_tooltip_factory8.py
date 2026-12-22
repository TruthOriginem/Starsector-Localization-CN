"""Offline 4-Jar rebuild, bytecode verify, and Pbuffer replay for Mtf8."""

from __future__ import annotations

import argparse
import base64
import collections
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from para_tranz.jar_loader.v3_catalog import merge_manifest  # noqa: E402
from para_tranz.temporary_scripts.legacy_v3_snapshot import (  # noqa: E402
    _display_percents,
    _read_manifest,
    _validate_write,
    export_snapshot,
    import_snapshot,
)

STOCK_CORE = Path(r'F:\Game\Starsector\0985-RC9\starsector-core')
STOCK_JAVA = Path(r'F:\Game\Starsector\0985-RC9\jre\bin\java.exe')
JARS = (
    'starfarer.api.jar',
    'starfarer_obf.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)

TARGETS = {
    'starfarer_obf.jar#000579': (53, 'in the ', ' '),
    'starfarer_obf.jar#000580': (67, 'in hyperspace', ' 超空间内'),
    'starfarer_obf.jar#000581': (
        79,
        ' is a size %s %s colony located ',
        '是一个规模为 %s 的 %s 殖民地，位于',
    ),
    'starfarer_obf.jar#000582': (
        83,
        '. Its current stability is %s.',
        '。其目前的稳定性为 %s 。',
    ),
    'starfarer_obf.jar#000585': (312, 'Available: %s', '库存量： %s'),
    'starfarer_obf.jar#000587': (533, 'Maximum demand: %s', '最大需求量： %s'),
    'starfarer_obf.jar#000588': (
        659,
        'Excess stockpiles: %s units.',
        '库存过剩： %s 单位。',
    ),
    'starfarer_obf.jar#000589': (
        677,
        'Local deficit: %s units.',
        '库存缺口： %s 单位。',
    ),
    'starfarer_obf.jar#000590': (
        692,
        'Can be bought for %s and sold for %s per unit, '
        'assuming a batch of %s units traded.',
        '能以 %s 的价格买进，或以 %s 的价格卖出，按每批交易 %s 单位计算。',
    ),
    'starfarer_obf.jar#000592': (741, 'Accessibility: %s', '流通性： %s'),
    'starfarer_obf.jar#000593': (
        793,
        'Same-faction imports and exports limited to %s units',
        '势力内部的进出口量被限制为 %s 单位',
    ),
    'starfarer_obf.jar#000594': (
        817,
        'Other imports and exports limited to %s units',
        '其他方向的进出口量被限制为 %s 单位',
    ),
    'starfarer_obf.jar#000595': (
        850,
        'Market share of exports multiplied by %s',
        '出口市场份额乘以 %s',
    ),
}

HEADER_GROUP = 'colony-header-location'
HEADER_KEYS = (
    'starfarer_obf.jar#000579',
    'starfarer_obf.jar#000580',
    'starfarer_obf.jar#000581',
    'starfarer_obf.jar#000582',
)
PRESERVED_NEIGHBORS = {
    'starfarer_obf.jar#000583',
    'starfarer_obf.jar#000584',
    'starfarer_obf.jar#000586',
    'starfarer_obf.jar#000591',
    'starfarer_obf.jar#000596',
}
PRESERVED_MTF7 = {
    'starfarer_obf.jar#000575',
    'starfarer_obf.jar#000576',
    'starfarer_obf.jar#000577',
    'starfarer_obf.jar#000578',
}
PRESERVED_SCORE_HOLDS = {
    'starfarer_obf.jar#002579',
    'starfarer_obf.jar#002604',
    'starfarer_obf.jar#004010',
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest().lower()


def resolve_anchors(
    baseline_formal: Path | None = None,
) -> tuple[dict[str, Path], str]:
    temp_root = Path(os.environ['TEMP']).resolve(strict=True)
    use_dir = Path(
        (temp_root / 'starsector-rc9-current-use-audit.txt')
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    current_formal = Path(
        (use_dir / 'latest-formal-v3-replay.txt')
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    data_dir = Path(
        (
            temp_root
            / 'starsector-rc9-remaining-data-f531f795/checked-data-layer-pointer.txt'
        )
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    audit_dir = Path(
        (
            temp_root
            / 'starsector-rc9-remaining-data-f531f795/checked-data-audit-pointer.txt'
        )
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    for name, p in (
        ('USE', use_dir),
        ('CURRENT_FORMAL', current_formal),
        ('DATA', data_dir),
        ('AUDIT', audit_dir),
        ('STOCK_CORE', STOCK_CORE),
        ('STOCK_JAVA', STOCK_JAVA),
    ):
        assert p.exists(), f'Missing {name}: {p}'

    cur_obf_mf = (
        (current_formal / 'starfarer_obf.jar.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    )
    cur_obf_keys = {line.split('\t', 1)[0] for line in cur_obf_mf}
    if baseline_formal is not None:
        base_formal = baseline_formal.resolve(strict=True)
        mode = 'post_promotion' if set(TARGETS) <= cur_obf_keys else 'pre_promotion'
    elif len(cur_obf_mf) == 4505 and cur_obf_keys.isdisjoint(TARGETS):
        base_formal = current_formal
        mode = 'pre_promotion'
    elif len(cur_obf_mf) == 4518 and set(TARGETS) <= cur_obf_keys:
        seal_path = current_formal.parent / 'sealed.json'
        assert seal_path.exists(), (
            f'CURRENT_FORMAL already contains Mtf8 targets, pass --baseline-formal '
            f'(missing {seal_path})'
        )
        seal_obj = json.loads(seal_path.read_text(encoding='utf-8'))
        base_formal = Path(seal_obj['anchors']['prev_formal_dir']).resolve(strict=True)
        mode = 'post_promotion'
    else:
        raise AssertionError(
            f'Unexpected CURRENT_FORMAL state: {current_formal} (obf={len(cur_obf_mf)})'
        )

    base_obf_mf = (
        (base_formal / 'starfarer_obf.jar.tsv').read_text(encoding='utf-8').splitlines()
    )
    base_obf_keys = {line.split('\t', 1)[0] for line in base_obf_mf}
    assert len(base_obf_mf) == 4505 and base_obf_keys.isdisjoint(TARGETS), (
        f'BASELINE_FORMAL must be pre-Mtf8 4505 formal, got {base_formal} '
        f'({len(base_obf_mf)})'
    )

    return (
        {
            'USE': use_dir,
            'CURRENT_FORMAL': current_formal,
            'BASELINE_FORMAL': base_formal,
            'DATA': data_dir,
            'AUDIT': audit_dir,
        },
        mode,
    )


def compile_builder(bundle: Path) -> str:
    m2 = Path.home() / '.m2/repository'
    asm = [
        str(m2 / f'org/ow2/asm/{n}/9.7.1/{n}-9.7.1.jar')
        for n in ('asm', 'asm-analysis', 'asm-tree', 'asm-commons')
    ]
    maps = str(m2 / 'net/fabricmc/mapping-io/0.6.1/mapping-io-0.6.1.jar')
    deps = ';'.join([*asm, maps])
    bcls = bundle / 'classes'
    bcls.mkdir(parents=True, exist_ok=True)
    srcs = [
        str(p).replace('\\', '/')
        for p in (ROOT / 'jar_pre_processing/src/main/java').rglob('*.java')
    ]
    args_file = bundle / 'javac-builder.args'
    args_file.write_text('\n'.join(f'"{s}"' for s in srcs), encoding='utf-8')
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '-g',
            '--release',
            '17',
            '-cp',
            deps,
            '-d',
            str(bcls),
            f'@{args_file}',
        ],
        check=True,
    )
    return f'{bcls};{deps}'


def run_rc9_build(
    builder_cp: str,
    api_tiny: Path,
    obf_tiny: Path,
    writes_dir: Path,
    out_dir: Path,
    log_path: Path,
) -> None:
    assert not out_dir.exists(), out_dir
    cmd = [
        'java',
        '-Dfile.encoding=UTF-8',
        '-cp',
        builder_cp,
        'org.fossic.starsector.preprocessing.v3.Rc9BuildMain',
        str(STOCK_CORE),
        str(ROOT / 'jar_pre_processing/mappings/0.98.5a-RC9/structure'),
        str(api_tiny),
        str(obf_tiny),
        str(writes_dir),
        str(out_dir),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(res.stdout + '\n' + res.stderr, encoding='utf-8')
    if res.returncode != 0:
        raise RuntimeError(f'Rc9BuildMain failed ({out_dir.name}); see {log_path}')


def expect_rc9_build_reject(
    builder_cp: str,
    api_tiny: Path,
    obf_tiny: Path,
    writes_dir: Path,
    out_dir: Path,
    expected_substr: str,
) -> str:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    cmd = [
        'java',
        '-Dfile.encoding=UTF-8',
        '-cp',
        builder_cp,
        'org.fossic.starsector.preprocessing.v3.Rc9BuildMain',
        str(STOCK_CORE),
        str(ROOT / 'jar_pre_processing/mappings/0.98.5a-RC9/structure'),
        str(api_tiny),
        str(obf_tiny),
        str(writes_dir),
        str(out_dir),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    combined = res.stdout + '\n' + res.stderr
    assert res.returncode != 0, f'Expected Rc9BuildMain failure for {expected_substr}'
    assert expected_substr in combined, f'{expected_substr!r} missing in: {combined}'
    assert not out_dir.exists(), f'Rejected build must not create {out_dir}'
    return combined.strip().splitlines()[-1] if combined.strip() else ''


def ensure_scene(use_dir: Path, bundle: Path) -> Path:
    scene = bundle / 'scene'
    scene.mkdir(exist_ok=True)
    sm_core = use_dir / 'smoke-windows-lantinghei/starsector-core'
    for sub in ('data', 'graphics', 'native', 'sounds'):
        dst = scene / sub
        if not dst.exists():
            subprocess.run(
                ['cmd', '/c', 'mklink', '/J', str(dst), str(sm_core / sub)],
                check=True,
                stdout=subprocess.DEVNULL,
            )
    (bundle / 'no-mods').mkdir(exist_ok=True)
    return scene


def parse_probe_cases(log_path: Path) -> dict[str, list[dict[str, str]]]:
    cases: dict[str, list[dict[str, str]]] = {}
    cur: str | None = None
    for line in log_path.read_text(encoding='utf-8').splitlines():
        if line.startswith('CASE|'):
            parts = line.split('|')
            cur = parts[2]
            cases[cur] = []
        elif line.startswith('  L') and cur is not None:
            fields: dict[str, str] = {}
            for seg in line.strip().split('|'):
                if '=' in seg:
                    k, v = seg.split('=', 1)
                    fields[k] = v
                else:
                    fields['label_idx'] = seg
            cases[cur].append(fields)
    return cases


def verify_probe_outputs(
    stock_log: Path,
    base_log: Path,
    cand_log: Path,
    neg_hl_log: Path,
) -> dict[str, object]:
    for p in (stock_log, base_log, cand_log, neg_hl_log):
        txt = p.read_text(encoding='utf-8')
        assert (
            'REAL_INIT_OK defaultFont=graphics/fonts/insignia15LTaa.fnt cjkMode=true'
            in txt
        )

    stock_cases = parse_probe_cases(stock_log)
    base_cases = parse_probe_cases(base_log)
    cand_cases = parse_probe_cases(cand_log)
    neg_cases = parse_probe_cases(neg_hl_log)

    expected_cases = [
        'POS_STAR_SYSTEM_EXCESS',
        'POS_NEBULA_DEFICIT',
        'POS_HYPERSPACE_NO_DEMAND',
        'NEG_META_NEG_ACCESS',
        'BOUNDARY_NAME_DIGIT_COLLISION',
        'BOUNDARY_ZH_NAME_DIGIT_OK',
        'MULTI_DIGIT_SAME_VALUE',
    ]
    for m in (stock_cases, base_cases, cand_cases, neg_cases):
        assert list(m.keys()) == expected_cases, list(m.keys())

    # Candidate labels must stay within box width without {} braces
    overflow_count = 0
    for cname, labels in cand_cases.items():
        for lbl in labels:
            assert lbl['overflow'] == 'false', (cname, lbl)
            assert '{' not in lbl['raw'] and '}' not in lbl['raw'], (cname, lbl)
            overflow_count += 1

    # Verify BASE still keeps English for the 13 keys and Chinese for the 5 neighbors
    base_excess = base_cases['POS_STAR_SYSTEM_EXCESS']
    assert 'is a size 6 霸主 colony located in the Corvus' in base_excess[1]['raw']
    assert base_excess[2]['raw'] == '"收益补正："'
    assert base_excess[5]['raw'] == '"食物 的生产 & 流通性"'
    assert base_excess[6]['raw'] == '"Available: 7"'

    # 1. POS_STAR_SYSTEM_EXCESS (single space, 3 header highlights, excess, multi-slot)
    c_excess = cand_cases['POS_STAR_SYSTEM_EXCESS']
    assert (
        c_excess[1]['raw'] == '"Jangala是一个规模为 6 的 霸主 殖民地，位于 Corvus\\n'
        '星系。其目前的稳定性为 8 。"'
    )
    assert '[14:15=6@HL][18:20=霸主@#ff8c28][47:48=8@HL]' in c_excess[1]['hl']
    assert c_excess[6]['raw'] == '"库存量： 7"' and '[5:6=7@HL]' in c_excess[6]['hl']
    assert (
        c_excess[7]['raw'] == '"最大需求量： 5"' and '[7:8=5@HL]' in c_excess[7]['hl']
    )
    assert c_excess[8]['raw'] == '"库存过剩： 1,200 单位。"'
    assert c_excess[8]['base'] == 'POS' and '[6:11=1,200@HL]' in c_excess[8]['hl']
    assert (
        c_excess[9]['raw']
        == '"能以 18¢ 的价格买进，或以 24¢\\n的价格卖出，按每批交易 10 单位计算。"'
    )
    assert '[3:6=18¢@HL][16:19=24¢@HL][32:34=10@HL]' in c_excess[9]['hl']
    assert c_excess[10]['raw'] == '"殖民地的流通性"'
    assert (
        c_excess[11]['raw'] == '"流通性： 85%"' and '[5:8=85%@HL]' in c_excess[11]['hl']
    )
    assert (
        c_excess[14]['raw'] == '"   - 势力内部的进出口量被限制为 13 单位"'
        and '[19:21=13@HL]' in c_excess[14]['hl']
    )
    assert (
        c_excess[15]['raw'] == '"   - 其他方向的进出口量被限制为 8 单位"'
        and '[19:20=8@HL]' in c_excess[15]['hl']
    )
    assert (
        c_excess[16]['raw'] == '"   - 出口市场份额乘以 ×0.85"'
        and '[14:19=×0.85@HL]' in c_excess[16]['hl']
    )
    assert c_excess[17]['raw'] == '"势力内部贸易不会提高市场份额或出口收益。"'

    # 2. POS_NEBULA_DEFICIT (deficit NEG base + HL highlight, equal 100¢/100¢/100)
    c_def = cand_cases['POS_NEBULA_DEFICIT']
    assert (
        c_def[1]['raw'] == '"Sindria是一个规模为 7 的 辛达强权 殖民地，位于\\n'
        'Askonia 星云。其目前的稳定性为 9 。"'
    )
    assert '[14:15=7@HL][18:22=辛达强权@#ff8c28][50:51=9@HL]' in c_def[1]['hl']
    assert '[7:8=6@NEG]' in c_def[7]['hl']
    assert c_def[8]['raw'] == '"库存缺口： 450 单位。"'
    assert c_def[8]['base'] == 'NEG' and '[6:9=450@HL]' in c_def[8]['hl']
    assert '[3:7=100¢@HL][17:21=100¢@HL][34:37=100@HL]' in c_def[9]['hl']

    # 3. POS_HYPERSPACE_NO_DEMAND (#000580 + #000586 neighbor)
    c_hyp = cand_cases['POS_HYPERSPACE_NO_DEMAND']
    assert (
        c_hyp[1]['raw'] == '"Deep Outpost是一个规模为 4 的 某个小势力的\\n'
        '殖民地，位于 超空间内。其目前的稳定性为 5 。"'
    )
    assert '[19:20=4@HL][23:29=某个小势力的@#ff8c28][51:52=5@HL]' in c_hyp[1]['hl']
    assert c_hyp[7]['raw'] == '"无本地需求。"'

    # 4. NEG_META_NEG_ACCESS (meta skipped, acc=-10% NEG + clamped ×0)
    c_meta = cand_cases['NEG_META_NEG_ACCESS']
    assert len(c_meta) == 16
    assert c_meta[9]['raw'] == '"流通性： -10%"' and '[5:9=-10%@NEG]' in c_meta[9]['hl']
    assert c_meta[11]['base'] == 'NEG' and c_meta[11]['raw'] == '"-10%"'
    assert (
        c_meta[14]['raw'] == '"   - 出口市场份额乘以 ×0"'
        and '[14:16=×0@HL]' in c_meta[14]['hl']
    )

    # 5. BOUNDARY_NAME_DIGIT_COLLISION ("Station 6", size=6): both match name digit!
    s_col = stock_cases['BOUNDARY_NAME_DIGIT_COLLISION']
    c_col = cand_cases['BOUNDARY_NAME_DIGIT_COLLISION']
    assert '[8:9=6@HL]' in s_col[1]['hl']
    assert '[16:17=6@HL]' in c_col[1]['hl']

    # 6. BOUNDARY_ZH_NAME_DIGIT_OK ("6号站"): non-ASCII neighbor prevents collision
    c_zh = cand_cases['BOUNDARY_ZH_NAME_DIGIT_OK']
    assert '[10:11=6@HL][14:16=海盗@#ff8c28][43:44=6@HL]' in c_zh[1]['hl']

    # 7. MULTI_DIGIT_SAME_VALUE (all 8s)
    c_mul = cand_cases['MULTI_DIGIT_SAME_VALUE']
    assert '[10:11=8@HL][14:16=霸主@#ff8c28][43:44=8@HL]' in c_mul[1]['hl']
    assert '[3:6=88¢@HL][16:19=88¢@HL][32:33=8@HL]' in c_mul[9]['hl']

    # 8. Negative control: stripping spaces loses highlights & causes double space!
    n_excess = neg_cases['POS_STAR_SYSTEM_EXCESS']
    assert '位于  Corvus\\n星系' in n_excess[1]['raw']
    assert '8@HL' not in n_excess[1]['hl']  # 3rd slot stability highlight LOST!
    assert n_excess[6]['hl'] == '<NONE>'  # 库存量：%s highlight LOST!
    assert n_excess[7]['hl'] == '<NONE>'  # 最大需求量：%s highlight LOST!
    assert n_excess[8]['hl'] == '<NONE>'  # 库存过剩：%s 单位。 highlight LOST!
    assert n_excess[11]['hl'] == '<NONE>'  # 流通性：%s highlight LOST!
    n_def = neg_cases['POS_NEBULA_DEFICIT']
    assert n_def[8]['hl'] == '<NONE>'  # 库存缺口：%s 单位。 highlight LOST!

    return {
        'overflow_checks': overflow_count,
        'cases_verified': len(expected_cases),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--out-dir', type=Path)
    parser.add_argument('--baseline-formal', type=Path)
    args = parser.parse_args()

    anchors, replay_mode = resolve_anchors(args.baseline_formal)
    formal_dir = anchors['BASELINE_FORMAL']
    current_formal = anchors['CURRENT_FORMAL']
    use_dir = anchors['USE']

    if args.out_dir is not None:
        bundle = args.out_dir.resolve()
        assert not bundle.exists(), f'Output dir must not exist: {bundle}'
        bundle.mkdir(parents=True)
    else:
        bundle = Path(tempfile.mkdtemp(prefix='rc9-mtf8-candidate-'))

    print('REPLAY MODE:', replay_mode)
    print('ANCHOR USE:', use_dir)
    print('ANCHOR CURRENT_FORMAL:', current_formal)
    print('ANCHOR BASELINE_FORMAL (pre-Mtf8):', formal_dir)
    print('ANCHOR DATA:', anchors['DATA'])
    print('ANCHOR AUDIT:', anchors['AUDIT'])
    print('NEW TEMP BUNDLE:', bundle)

    cand_meta = bundle / 'candidate-meta'
    cand_writes = bundle / 'candidate-writes'
    neg_dir = bundle / 'negative-checks'
    logs_dir = bundle / 'logs'
    for d in (cand_meta, cand_writes, neg_dir, logs_dir):
        d.mkdir(parents=True, exist_ok=True)

    v3_root = ROOT / 'para_tranz/jar_v3'
    binds = v3_root / 'bindings/0.98.5a-RC9/windows/post-display'
    tiny_root = ROOT / 'jar_pre_processing/mappings/0.98.5a-RC9/windows/display'
    percent_sites = binds / 'starfarer.api.jar.literal-percent.tsv'
    approved_percent = {
        row[0]
        for row in list(
            csv.reader(percent_sites.open(encoding='utf-8'), delimiter='\t')
        )[1:]
    }

    # 1. Confirm baseline parity with FORMAL (tiny, API, OBF existing entries)
    for jar in ('starfarer.api.jar', 'starfarer_obf.jar'):
        assert (tiny_root / f'{jar}.tiny').read_bytes().replace(b'\r\n', b'\n') == (
            formal_dir / f'{jar}.tiny'
        ).read_bytes().replace(b'\r\n', b'\n'), f'{jar}.tiny drifted from FORMAL'

    assert (v3_root / 'review_groups/starfarer.api.jar.tsv').read_bytes().replace(
        b'\r\n', b'\n'
    ) == (formal_dir / 'starfarer.api.jar.groups.tsv').read_bytes().replace(
        b'\r\n', b'\n'
    )

    obf_rg_lines = (
        (v3_root / 'review_groups/starfarer_obf.jar.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    )
    prev_obf_rg_lines = (
        (formal_dir / 'starfarer_obf.jar.groups.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    )
    assert [row for row in obf_rg_lines if row not in prev_obf_rg_lines] == [
        f'{HEADER_GROUP}\t{k}' for k in HEADER_KEYS
    ]
    assert [row for row in prev_obf_rg_lines if row not in obf_rg_lines] == []

    # 2. Merge manifests, export stage=0 drafts, import writes + held.tsv
    manifests_by_key: dict[str, list[str]] = {}
    write_counts: dict[str, int] = {}
    held_counts: dict[str, int] = {}
    manifest_counts: dict[str, int] = {}

    for jar in ('starfarer.api.jar', 'starfarer_obf.jar'):
        stable = v3_root / 'stable' / f'{jar}.tsv'
        bind = binds / f'{jar}.tsv'
        manifest = cand_meta / f'{jar}.tsv'
        draft = cand_meta / f'{jar}.draft.json'
        preview = cand_meta / f'{jar}.guard-pass-preview.json'
        writes = cand_writes / f'{jar}.writes.tsv'
        rg_path = v3_root / 'review_groups' / f'{jar}.tsv'
        lp = percent_sites if jar == 'starfarer.api.jar' else None

        count = merge_manifest(stable, bind, manifest)
        manifest_counts[jar] = count
        for line in manifest.read_text(encoding='utf-8').splitlines():
            cols = line.split('\t')
            manifests_by_key[cols[0]] = cols[1:]

        assert (
            export_snapshot(
                manifest, draft, reference_version='0.98.5a-RC9', include_drafts=True
            )
            == count
        )
        assert (
            import_snapshot(
                manifest,
                draft,
                neg_dir / f'{jar}.stage0.writes.tsv',
                literal_percent_sites=lp,
                review_groups=rg_path,
            )
            == 0
        )

        fresh_rows = json.loads(draft.read_text(encoding='utf-8-sig'))
        fresh_by_key = {r['key']: r for r in fresh_rows}
        prev_preview_rows = json.loads(
            (formal_dir / f'{jar}.guard-pass-preview.json')
            .read_bytes()
            .decode('utf-8-sig')
        )

        if jar == 'starfarer.api.jar':
            assert manifest.read_bytes() == (formal_dir / f'{jar}.tsv').read_bytes()
            assert draft.read_bytes() == (formal_dir / f'{jar}.draft.json').read_bytes()
            preview.write_text(
                json.dumps(prev_preview_rows, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
            )
        else:
            prev_mf_lines = (
                (formal_dir / f'{jar}.tsv').read_text(encoding='utf-8').splitlines()
            )
            new_mf_lines = manifest.read_text(encoding='utf-8').splitlines()
            assert count == 4518 and len(prev_mf_lines) == 4505
            assert [
                row for row in new_mf_lines if row.split('\t', 1)[0] not in TARGETS
            ] == prev_mf_lines
            assert {r['key'] for r in prev_preview_rows}.isdisjoint(TARGETS)
            order = {r['key']: idx for idx, r in enumerate(fresh_rows)}
            cand_rows = [dict(r) for r in prev_preview_rows]
            for k in sorted(TARGETS):
                upd = dict(fresh_by_key[k])
                upd['stage'] = 3
                cand_rows.append(upd)
            cand_rows.sort(key=lambda r: order[r['key']])
            preview.write_text(
                json.dumps(cand_rows, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
            )

        # Held check must be byte-identical to FORMAL (449 API / 142 OBF)
        sites = _read_manifest(manifest)
        held_rows: list[tuple[str, str]] = []
        for row in fresh_rows:
            site = sites[row['key']]
            try:
                if site.key in approved_percent:
                    if _display_percents(
                        site.key, site.original, 'original'
                    ) != _display_percents(
                        site.key, site.draft, 'translation'
                    ) or site.original.count('*') != site.draft.count('*'):
                        raise ValueError('display percent / footnote drift')
                else:
                    _validate_write(site.key, site.original, site.draft)
            except ValueError as exc:
                held_rows.append((site.key, str(exc)))
        held_path = cand_meta / f'{jar}.held.tsv'
        with held_path.open('w', encoding='utf-8', newline='') as fh:
            csv.writer(fh, delimiter='\t', lineterminator='\n').writerows(held_rows)
        assert held_path.read_bytes() == (formal_dir / f'{jar}.held.tsv').read_bytes()
        held_counts[jar] = len(held_rows)
        held_key_set = {k for k, _ in held_rows}
        if jar == 'starfarer_obf.jar':
            assert PRESERVED_SCORE_HOLDS <= held_key_set

        written = import_snapshot(
            manifest,
            preview,
            writes,
            literal_percent_sites=lp,
            review_groups=rg_path,
        )
        write_counts[jar] = written
        prev_writes_lines = (
            (formal_dir / 'writes' / f'{jar}.writes.tsv')
            .read_text(encoding='utf-8')
            .splitlines()
        )
        new_writes_lines = writes.read_text(encoding='utf-8').splitlines()
        if jar == 'starfarer.api.jar':
            assert (
                writes.read_bytes()
                == (formal_dir / 'writes' / f'{jar}.writes.tsv').read_bytes()
            )
        else:
            assert written == 4376 and len(prev_writes_lines) == 4363
            old_map = {line.split('\t', 1)[0]: line for line in prev_writes_lines}
            new_map = {line.split('\t', 1)[0]: line for line in new_writes_lines}
            assert not (old_map.keys() - new_map.keys())
            assert new_map.keys() - old_map.keys() == set(TARGETS)
            for k, v in old_map.items():
                assert new_map[k] == v, f'Existing OBF write drifted: {k}'
            for k in PRESERVED_NEIGHBORS | PRESERVED_MTF7:
                assert k in new_map
            for k, (ordinal, orig, cand) in TARGETS.items():
                cols = new_map[k].split('\t')
                assert int(cols[4]) == ordinal
                assert base64.b64decode(cols[5]).decode('utf-8') == orig
                assert base64.b64decode(cols[6]).decode('utf-8') == cand

    # 3. Old 12,518 ledger delta check (offline candidate ledger in TEMP)
    with (formal_dir / 'jar-all-dispositions.tsv').open(
        encoding='utf-8-sig', newline=''
    ) as fh:
        disp_reader = csv.DictReader(fh, delimiter='\t')
        disp_fields = list(disp_reader.fieldnames or [])
        old_disp_rows = list(disp_reader)
    assert len(old_disp_rows) == 12518
    new_disp_rows = []
    changed_disp = set()
    commodity_edited = {
        'starfarer.api.jar#002265',
        'starfarer.api.jar#002267',
        'starfarer.api.jar#002269',
        'starfarer.api.jar#002271',
    }
    for row in old_disp_rows:
        upd = dict(row)
        k = row['old_key']
        if k in TARGETS:
            assert row['disposition'] == 'pending_locations'
            upd['disposition'] = 'ordinary'
            upd['row_details_json'] = json.dumps(
                manifests_by_key[k], ensure_ascii=False
            )
            changed_disp.add(k)
        elif row['disposition'] == 'ordinary':
            if k in commodity_edited:
                assert (
                    json.loads(row['row_details_json'])[:5] == manifests_by_key[k][:5]
                ), k
            else:
                assert json.loads(row['row_details_json']) == manifests_by_key[k], k
        new_disp_rows.append(upd)
    assert changed_disp == set(TARGETS)
    with (cand_meta / 'jar-all-dispositions.candidate.tsv').open(
        'w', encoding='utf-8', newline=''
    ) as fh:
        w = csv.DictWriter(
            fh, fieldnames=disp_fields, delimiter='\t', lineterminator='\n'
        )
        w.writeheader()
        w.writerows(new_disp_rows)
    disp_counts = collections.Counter(r['disposition'] for r in new_disp_rows)
    assert disp_counts['ordinary'] == 11605 and disp_counts['pending_locations'] == 666
    obf_pending = sum(
        1
        for r in new_disp_rows
        if r['disposition'] == 'pending_locations'
        and r['old_key'].startswith('starfarer_obf.jar#')
    )
    api_pending = sum(
        1
        for r in new_disp_rows
        if r['disposition'] == 'pending_locations'
        and r['old_key'].startswith('starfarer.api.jar#')
    )
    assert api_pending == 325 and obf_pending == 341

    # 4. Full 4-Jar rebuild via Rc9BuildMain from STOCK_CORE: base and candidate
    builder_cp = compile_builder(bundle)
    base_build = bundle / 'base'
    cand_build = bundle / 'candidate'
    run_rc9_build(
        builder_cp,
        formal_dir / 'starfarer.api.jar.tiny',
        formal_dir / 'starfarer_obf.jar.tiny',
        formal_dir / 'writes',
        base_build,
        logs_dir / 'build-base.log',
    )
    run_rc9_build(
        builder_cp,
        tiny_root / 'starfarer.api.jar.tiny',
        tiny_root / 'starfarer_obf.jar.tiny',
        cand_writes,
        cand_build,
        logs_dir / 'build-candidate.log',
    )

    for j in JARS:
        assert sha256_file(base_build / j) == sha256_file(
            formal_dir / 'reviewed' / j
        ), f'base {j} != FORMAL/reviewed/{j}'

    # Build negative-control Jar stripping {} without ASCII spaces
    neg_stage = bundle / 'neg-hl-stage'
    neg_build = bundle / 'neg-lost-highlight'
    neg_stage.mkdir(parents=True, exist_ok=True)
    neg_build.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-cp',
            builder_cp,
            'org.fossic.starsector.preprocessing.v3.Rc9StructureMain',
            str(STOCK_CORE),
            str(ROOT / 'jar_pre_processing/mappings/0.98.5a-RC9/structure'),
            str(neg_stage / 'structured'),
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding='utf-8',
    )
    subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-cp',
            builder_cp,
            'org.fossic.starsector.preprocessing.v3.DisplayShadowMain',
            str(STOCK_CORE),
            str(neg_stage / 'structured'),
            str(tiny_root / 'starfarer.api.jar.tiny'),
            str(tiny_root / 'starfarer_obf.jar.tiny'),
            str(neg_stage / 'patched'),
            '--before-ordinary',
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding='utf-8',
    )
    neg_hl_overrides = {
        'starfarer_obf.jar#000579': ' ',
        'starfarer_obf.jar#000580': '超空间内',
        'starfarer_obf.jar#000581': '是一个规模为 %s 的 %s 殖民地，位于 ',
        'starfarer_obf.jar#000582': '。其目前的稳定性为 %s。',
        'starfarer_obf.jar#000585': '库存量：%s',
        'starfarer_obf.jar#000587': '最大需求量：%s',
        'starfarer_obf.jar#000588': '库存过剩：%s 单位。',
        'starfarer_obf.jar#000589': '库存缺口：%s 单位。',
        'starfarer_obf.jar#000592': '流通性：%s',
    }
    neg_obf_lines = []
    for line in (
        (cand_writes / 'starfarer_obf.jar.writes.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    ):
        cols = line.split('\t')
        if cols[0] in neg_hl_overrides:
            cols[6] = base64.b64encode(
                neg_hl_overrides[cols[0]].encode('utf-8')
            ).decode('ascii')
        neg_obf_lines.append('\t'.join(cols))
    neg_obf_writes = neg_stage / 'neg_hl_obf.writes.tsv'
    neg_obf_writes.write_bytes(('\n'.join(neg_obf_lines) + '\n').encode('utf-8'))
    neg_driver = neg_stage / 'NegDriver.java'
    neg_driver.write_text(
        '\n'.join(
            [
                'package org.fossic.starsector.preprocessing.v3;',
                'import java.nio.file.Path;',
                'public class NegDriver {',
                '    public static void main(String[] args) throws Exception {',
                '        var plan = OrdinaryShadowMain.readManifest(',
                '            Path.of(args[1]), Path.of(args[2]), "starfarer_obf.jar"',
                '        );',
                '        OrdinaryShadowMain.apply(',
                '            Path.of(args[0]), plan, Path.of(args[3])',
                '        );',
                '    }',
                '}',
            ]
        )
        + '\n',
        encoding='utf-8',
    )
    neg_drv_cls = neg_stage / 'driver-classes'
    neg_drv_cls.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            builder_cp,
            '-d',
            str(neg_drv_cls),
            str(neg_driver),
        ],
        check=True,
    )
    subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-cp',
            f'{neg_drv_cls};{builder_cp}',
            'org.fossic.starsector.preprocessing.v3.NegDriver',
            str(neg_stage / 'patched/starfarer_obf.jar'),
            str(tiny_root / 'starfarer_obf.jar.tiny'),
            str(neg_obf_writes),
            str(neg_build / 'starfarer_obf.jar'),
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding='utf-8',
    )
    for j in ('starfarer.api.jar', 'fs.common_obf.jar', 'fs.sound_obf.jar'):
        shutil.copy2(cand_build / j, neg_build / j)

    # 5. Negative controls on v3_snapshot & Rc9BuildMain
    cand_preview_rows = json.loads(
        (cand_meta / 'starfarer_obf.jar.guard-pass-preview.json').read_text(
            encoding='utf-8-sig'
        )
    )
    neg_controls: list[dict[str, str]] = []
    for missing_key in HEADER_KEYS:
        partial_rows = [
            dict(r, stage=0) if r['key'] == missing_key else dict(r)
            for r in cand_preview_rows
        ]
        pjson = neg_dir / f'partial-{missing_key[-6:]}.json'
        pjson.write_bytes(json.dumps(partial_rows, ensure_ascii=False).encode('utf-8'))
        try:
            import_snapshot(
                cand_meta / 'starfarer_obf.jar.tsv',
                pjson,
                neg_dir / f'partial-{missing_key[-6:]}.writes.tsv',
                review_groups=v3_root / 'review_groups/starfarer_obf.jar.tsv',
            )
            raise AssertionError(f'v3_snapshot should reject missing {missing_key}')
        except ValueError as exc:
            assert HEADER_GROUP in str(exc) and missing_key in str(exc)

        wdir = neg_dir / f'rc9-missing-{missing_key[-6:]}'
        wdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(
            cand_writes / 'starfarer.api.jar.writes.tsv',
            wdir / 'starfarer.api.jar.writes.tsv',
        )
        kept = [
            row
            for row in (cand_writes / 'starfarer_obf.jar.writes.tsv')
            .read_text(encoding='utf-8')
            .splitlines()
            if not row.startswith(missing_key + '\t')
        ]
        (wdir / 'starfarer_obf.jar.writes.tsv').write_bytes(
            ('\n'.join(kept) + '\n').encode('utf-8')
        )
        msg = expect_rc9_build_reject(
            builder_cp,
            tiny_root / 'starfarer.api.jar.tiny',
            tiny_root / 'starfarer_obf.jar.tiny',
            wdir,
            neg_dir / f'out-missing-{missing_key[-6:]}',
            missing_key,
        )
        neg_controls.append(
            {'name': f'missing:{missing_key}', 'result': 'REJECTED', 'detail': msg}
        )

    for tag, key, bad_tr, err_sub in (
        ('000579-empty', 'starfarer_obf.jar#000579', '', 'colony-header-location'),
        ('000579-nbsp', 'starfarer_obf.jar#000579', '\u00a0', 'colony-header-location'),
        (
            '000582-nospace',
            'starfarer_obf.jar#000582',
            '。其目前的稳定性为 %s。',
            'colony-header-location',
        ),
        (
            '000585-nospace',
            'starfarer_obf.jar#000585',
            '库存量：%s',
            'market-tooltip-8',
        ),
        (
            '000588-nospace',
            'starfarer_obf.jar#000588',
            '库存过剩：%s 单位。',
            'market-tooltip-8',
        ),
    ):
        wdir = neg_dir / f'rc9-{tag}'
        wdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(
            cand_writes / 'starfarer.api.jar.writes.tsv',
            wdir / 'starfarer.api.jar.writes.tsv',
        )
        b64 = base64.b64encode(bad_tr.encode('utf-8')).decode('ascii')
        mod_lines = []
        for line in (
            (cand_writes / 'starfarer_obf.jar.writes.tsv')
            .read_text(encoding='utf-8')
            .splitlines()
        ):
            parts = line.split('\t')
            if parts[0] == key:
                parts[6] = b64
            mod_lines.append('\t'.join(parts))
        (wdir / 'starfarer_obf.jar.writes.tsv').write_bytes(
            ('\n'.join(mod_lines) + '\n').encode('utf-8')
        )
        msg = expect_rc9_build_reject(
            builder_cp,
            tiny_root / 'starfarer.api.jar.tiny',
            tiny_root / 'starfarer_obf.jar.tiny',
            wdir,
            neg_dir / f'out-{tag}',
            err_sub,
        )
        neg_controls.append({'name': tag, 'result': 'REJECTED', 'detail': msg})

    # 6. VerifyMarketTooltipFactory8 (BytecodeVerifier + canonical reverse + LDCs)
    vcls = bundle / 'verify-classes'
    vcls.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            builder_cp,
            '-d',
            str(vcls),
            str(
                ROOT / 'jar_pre_processing/src/test/resources/v3/'
                'VerifyMarketTooltipFactory8.java'
            ),
        ],
        check=True,
    )
    vres = subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-cp',
            f'{vcls};{builder_cp}',
            'VerifyMarketTooltipFactory8',
            str(base_build),
            str(cand_build),
            str(bundle / 'verify-ldc.tsv'),
        ],
        capture_output=True,
        text=True,
        encoding='utf-8',
        check=True,
    )
    verify_line = vres.stdout.strip()
    assert 'VERIFY_MTF8_OK' in verify_line
    print(verify_line)

    # 7. Real Pbuffer offscreen replay across stock, base, cand, neg & uninit
    scene = ensure_scene(use_dir, bundle)
    pcls = bundle / 'probe-classes'
    pcls.mkdir(parents=True, exist_ok=True)
    other_libs = [str(p) for p in STOCK_CORE.glob('*.jar') if p.name not in JARS]
    cand_core_cp = [str(cand_build / j) for j in JARS]
    compile_cp = ';'.join([*cand_core_cp, *other_libs])
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            compile_cp,
            '-d',
            str(pcls),
            str(
                ROOT / 'jar_pre_processing/src/test/resources/v3/'
                'MarketTooltipFactory8ReplayProbe.java'
            ),
        ],
        check=True,
    )

    neg_cp = ';'.join([str(pcls), *cand_core_cp, *other_libs])
    neg_run = subprocess.run(
        [
            str(STOCK_JAVA),
            '--add-opens',
            'java.base/java.nio=ALL-UNNAMED',
            '-Xverify:none',
            '-Dfile.encoding=UTF-8',
            f'-Dcom.fs.starfarer.settings.paths.logs={logs_dir}',
            f'-Dcom.fs.starfarer.settings.paths.mods={bundle / "no-mods"}',
            f'-Djava.library.path={scene}/native/windows',
            '-Dorg.lwjgl.opengl.Display.allowSoftwareOpenGL=true',
            '-cp',
            neg_cp,
            'MarketTooltipFactory8ReplayProbe',
            'negative',
        ],
        cwd=scene,
        capture_output=True,
        text=True,
        encoding='utf-8',
        check=True,
    )
    (logs_dir / 'probe-negative.log').write_text(
        neg_run.stdout + neg_run.stderr, encoding='utf-8'
    )
    assert (
        'NEGATIVE_TOOLTIP_UNINITIALIZED: java.lang.NullPointerException'
        in neg_run.stdout
    )

    probe_logs: dict[str, Path] = {}
    for mode, jdir in (
        ('stock', STOCK_CORE),
        ('base', base_build),
        ('candidate', cand_build),
        ('neg_lost_highlight', neg_build),
    ):
        cp = ';'.join([str(pcls), *(str(jdir / j) for j in JARS), *other_libs])
        run = subprocess.run(
            [
                str(STOCK_JAVA),
                '--add-opens',
                'java.base/java.nio=ALL-UNNAMED',
                '-Xverify:none',
                '-Dfile.encoding=UTF-8',
                f'-Dcom.fs.starfarer.settings.paths.logs={logs_dir}',
                f'-Dcom.fs.starfarer.settings.paths.mods={bundle / "no-mods"}',
                f'-Djava.library.path={scene}/native/windows',
                '-Dorg.lwjgl.opengl.Display.allowSoftwareOpenGL=true',
                '-cp',
                cp,
                'MarketTooltipFactory8ReplayProbe',
                mode,
            ],
            cwd=scene,
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        out_log = logs_dir / f'probe-{mode}.log'
        out_log.write_text(
            run.stdout + ('\n[STDERR]\n' + run.stderr if run.stderr else ''),
            encoding='utf-8',
        )
        assert run.returncode == 0, f'Probe {mode} failed: {out_log}'
        probe_logs[mode] = out_log

    probe_summary = verify_probe_outputs(
        probe_logs['stock'],
        probe_logs['base'],
        probe_logs['candidate'],
        probe_logs['neg_lost_highlight'],
    )

    if replay_mode == 'post_promotion':
        for j in JARS:
            assert sha256_file(cand_build / j) == sha256_file(
                current_formal / 'reviewed' / j
            ), f'candidate {j} != CURRENT_FORMAL/reviewed/{j}'
        for jar in ('starfarer.api.jar', 'starfarer_obf.jar'):
            for rel_pair in (
                (cand_meta / f'{jar}.tsv', current_formal / f'{jar}.tsv'),
                (cand_meta / f'{jar}.held.tsv', current_formal / f'{jar}.held.tsv'),
                (
                    cand_writes / f'{jar}.writes.tsv',
                    current_formal / 'writes' / f'{jar}.writes.tsv',
                ),
            ):
                assert rel_pair[0].read_bytes() == rel_pair[1].read_bytes(), (
                    f'Post-promotion mismatch: {rel_pair[0]} != {rel_pair[1]}'
                )
        assert (cand_meta / 'jar-all-dispositions.candidate.tsv').read_bytes() == (
            current_formal / 'jar-all-dispositions.tsv'
        ).read_bytes(), 'Post-promotion jar-all-dispositions.tsv mismatch'
        print('POST_PROMOTION_FORMAL_PARITY_OK')

    summary = {
        'replay_mode': replay_mode,
        'anchors': {k: str(v) for k, v in anchors.items()},
        'bundle': str(bundle),
        'manifest_counts': manifest_counts,
        'write_counts': write_counts,
        'held_counts': held_counts,
        'candidate_ledger_counts': {
            'ordinary': disp_counts['ordinary'],
            'pending_locations': disp_counts['pending_locations'],
            'pending_api': api_pending,
            'pending_obf': obf_pending,
            'other': sum(
                v
                for k, v in disp_counts.items()
                if k not in ('ordinary', 'pending_locations')
            ),
        },
        'base_jars_sha256': {j: sha256_file(base_build / j) for j in JARS},
        'candidate_jars_sha256': {j: sha256_file(cand_build / j) for j in JARS},
        'verify_bytecode': verify_line,
        'negative_controls': neg_controls,
        'probe_summary': probe_summary,
    }
    (bundle / 'verify-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    print('ALL_VERIFICATIONS_PASSED', bundle)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

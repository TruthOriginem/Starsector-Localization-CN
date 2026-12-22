"""Offline 4-Jar rebuild, bytecode verify, and Pbuffer replay for Oo0o$1 Group B."""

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

JARS = (
    'starfarer.api.jar',
    'starfarer_obf.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)

GROUP_ID = 'player-xp-bonus-max-mult'
TARGETS = {
    'starfarer_obf.jar#003077': (284, 'triples', '三倍'),
    'starfarer_obf.jar#003078': (290, 'quadruples', '四倍'),
    'starfarer_obf.jar#003079': (
        296,
        'After reaching the maximum level, bonus experience %s your experience '
        'gains instead.',
        '到达最高等级后，额外经验会将您的经验获得提高至原来的 %s 。',
    ),
    'starfarer_obf.jar#003080': (
        309,
        'After reaching the maximum level, bonus experience increases your '
        'experience gains by %s instead.',
        '到达最高等级后，额外经验会将您的经验获取量提高至 %s 。',
    ),
}
GROUP_A_KEYS = (
    'starfarer_obf.jar#003074',
    'starfarer_obf.jar#003075',
    'starfarer_obf.jar#003076',
)
GROUP_C_KEYS = (
    'starfarer_obf.jar#003081',
    'starfarer_obf.jar#003082',
    'starfarer_obf.jar#003083',
    'starfarer_obf.jar#003084',
    'starfarer_obf.jar#003085',
    'starfarer_obf.jar#003086',
)
PRESERVED_OO0O_KEYS = (
    'starfarer_obf.jar#003060',
    'starfarer_obf.jar#003061',
    'starfarer_obf.jar#003062',
    'starfarer_obf.jar#003063',
    'starfarer_obf.jar#003064',
    'starfarer_obf.jar#003065',
    'starfarer_obf.jar#003066',
    'starfarer_obf.jar#003067',
    'starfarer_obf.jar#003073',
)
PRESERVED_MTF8_KEYS = (
    'starfarer_obf.jar#000579',
    'starfarer_obf.jar#000580',
    'starfarer_obf.jar#000581',
    'starfarer_obf.jar#000582',
    'starfarer_obf.jar#000585',
    'starfarer_obf.jar#000587',
    'starfarer_obf.jar#000588',
    'starfarer_obf.jar#000589',
    'starfarer_obf.jar#000590',
    'starfarer_obf.jar#000592',
    'starfarer_obf.jar#000593',
    'starfarer_obf.jar#000594',
    'starfarer_obf.jar#000595',
)
EXPECTED_RC9_NEW_KEYS = (
    'starfarer.api.jar#900001',
    'starfarer.api.jar#900002',
    'starfarer.api.jar#900003',
    'starfarer_obf.jar#900002',
    'starfarer_obf.jar#900003',
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest().lower()


def resolve_stock_paths(temp_root: Path) -> tuple[Path, Path]:
    candidates = [
        (
            Path(r'F:\Game\Starsector\0985-RC9\starsector-core'),
            Path(r'F:\Game\Starsector\0985-RC9\jre\bin\java.exe'),
        ),
        (
            temp_root / 'rc9-cargo-weapon18-a31f1302/stock-rc9/starsector-core',
            temp_root / 'rc9-cargo-weapon18-a31f1302/stock-rc9/jre/bin/java.exe',
        ),
    ]
    for core, jre in candidates:
        if core.is_dir() and jre.is_file():
            return core, jre
    raise FileNotFoundError('Could not locate stock RC9 starsector-core and JRE')


def resolve_anchors() -> dict[str, Path]:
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
    stock_core, stock_java = resolve_stock_paths(temp_root)
    for name, p in (
        ('USE', use_dir),
        ('CURRENT_FORMAL', current_formal),
        ('DATA', data_dir),
        ('AUDIT', audit_dir),
        ('STOCK_CORE', stock_core),
        ('STOCK_JAVA', stock_java),
    ):
        assert p.exists(), f'Missing {name}: {p}'

    # Settings for the probe come from stock; LevelupPlugin is a minimal stub.
    assert not (
        data_dir / 'overlay/data/scripts/plugins/LevelupPluginImpl.java'
    ).exists()

    return {
        'USE': use_dir,
        'CURRENT_FORMAL': current_formal,
        'DATA': data_dir,
        'AUDIT': audit_dir,
        'STOCK_CORE': stock_core,
        'STOCK_JAVA': stock_java,
    }


def formal_keys(formal: Path) -> set[str]:
    return {
        row.split('\t', 1)[0]
        for row in (formal / 'starfarer_obf.jar.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    }


def resolve_baseline(formal: Path, requested: Path | None) -> tuple[Path, bool]:
    present = formal_keys(formal).intersection(TARGETS)
    assert not present or present == set(TARGETS), 'FORMAL 中额外经验倍率组不完整'
    if requested is not None:
        baseline = requested.resolve(strict=True)
    elif present:
        seal = json.loads((formal.parent / 'sealed.json').read_text(encoding='utf-8'))
        baseline = Path(seal['anchors']['prev_formal_dir']).resolve(strict=True)
    else:
        baseline = formal
    assert formal_keys(baseline).isdisjoint(TARGETS), '需使用倍率组晋升前的完整基线'
    return baseline, bool(present)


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
    stock_core: Path,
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
        str(stock_core),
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
    stock_core: Path,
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
        str(stock_core),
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
            cur = parts[1]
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
    neg_nospace_log: Path,
) -> dict[str, object]:
    for p in (stock_log, base_log, cand_log, neg_nospace_log):
        txt = p.read_text(encoding='utf-8')
        assert (
            'REAL_INIT_OK defaultFont=graphics/fonts/insignia15LTaa.fnt '
            'cjkMode=true story="story"' in txt
        ), f'Unexpected init header in {p}'

    stock_cases = parse_probe_cases(stock_log)
    base_cases = parse_probe_cases(base_log)
    cand_cases = parse_probe_cases(cand_log)
    neg_cases = parse_probe_cases(neg_nospace_log)

    expected_cases = [
        'at_cap_mult0',
        'at_cap_mult1_skipped',
        'at_cap_mult2_triples',
        'at_cap_mult3_vanilla_quad',
        'at_cap_mult4_5x',
        'at_cap_mult12_13x',
        'at_cap_mult99_100x',
        'below_cap_plural',
        'below_cap_singular',
        'below_cap_mult1_skipped',
        'third_party_story_below_cap',
        'third_party_story_at_cap_mult3',
    ]
    for m in (stock_cases, base_cases, cand_cases, neg_cases):
        assert list(m.keys()) == expected_cases, list(m.keys())

    # Candidate labels must stay within box width (410 for section heading, 400
    # for paragraphs) without {} braces
    label_checks = 0
    for cname, labels in cand_cases.items():
        for lbl in labels:
            expected_box = (
                410.0 if lbl['raw'] in ('"额外经验"', '"Bonus experience"') else 400.0
            )
            assert float(lbl['boxW']) == expected_box, (cname, lbl)
            assert lbl['overflow'] == 'false', (cname, lbl)
            assert '{' not in lbl['raw'] and '}' not in lbl['raw'], (cname, lbl)
            label_checks += 1

    # Verify at-cap mult 0, 2, 3, 4, 12, 99
    mult_expected = {
        'at_cap_mult0': ('003079', '1×'),
        'at_cap_mult2_triples': ('003079', '三倍'),
        'at_cap_mult3_vanilla_quad': ('003079', '四倍'),
        'at_cap_mult4_5x': ('003080', '5×'),
        'at_cap_mult12_13x': ('003080', '13×'),
        'at_cap_mult99_100x': ('003080', '100×'),
    }

    def verify_multiplier(lbl: dict[str, str], short_key: str, word: str) -> None:
        template = TARGETS[f'starfarer_obf.jar#{short_key}'][2]
        expected = f'"{template % word}"'
        assert lbl['raw'].replace('\\n', ' ') == expected, lbl
        assert lbl['spans'] == word, lbl
        assert word in lbl['laid'], lbl
        assert lbl['hlColor'] == '163,239,128', lbl
        assert float(lbl['boxW']) == 400.0, lbl

    for cname, (short_key, word) in mult_expected.items():
        s_lbls = stock_cases[cname]
        b_lbls = base_cases[cname]
        c_lbls = cand_cases[cname]
        assert len(c_lbls) == 6, (cname, len(c_lbls))
        assert c_lbls[:5] == b_lbls[:5], (cname, c_lbls[:5], b_lbls[:5])
        assert c_lbls[4] == s_lbls[4]
        verify_multiplier(c_lbls[5], short_key, word)
        assert b_lbls[5]['raw'] != c_lbls[5]['raw']

        # Removing the placeholder boundary loses the exact native highlight.
        assert neg_cases[cname][5]['spans'] == '', neg_cases[cname][5]

    # mult=1 skips Group B paragraph entirely
    assert len(cand_cases['at_cap_mult1_skipped']) == 5
    assert cand_cases['at_cap_mult1_skipped'] == base_cases['at_cap_mult1_skipped']

    # Non-max-level cases:
    # - below_cap_mult1_skipped: no Group B paragraph; Group A (L5) and Group C (L6)
    #   match stock & base verbatim
    bm1_s = stock_cases['below_cap_mult1_skipped']
    bm1_b = base_cases['below_cap_mult1_skipped']
    bm1_c = cand_cases['below_cap_mult1_skipped']
    assert len(bm1_c) == 7
    assert bm1_c == bm1_b
    assert bm1_c[5] == bm1_s[5] and bm1_c[6] == bm1_s[6]
    for lbl in bm1_c:
        assert '到达最高等级后，额外经验' not in lbl['raw']

    # - below_cap_plural / below_cap_singular (mult=3): L0..L5 and L7 match base;
    #   Group A (L5) and Group C (L7) match stock verbatim; L6 is Group B
    for cname in ('below_cap_plural', 'below_cap_singular'):
        s_lbls = stock_cases[cname]
        b_lbls = base_cases[cname]
        c_lbls = cand_cases[cname]
        assert len(c_lbls) == 8
        assert c_lbls[:6] == b_lbls[:6]
        assert c_lbls[5] == s_lbls[5]
        assert c_lbls[7] == b_lbls[7] == s_lbls[7]
        verify_multiplier(c_lbls[6], '003079', '四倍')

    # Third-party Misc.STORY = "chronicle":
    # - below_cap: PlayerXpStoryDisplayPatch (L3), Group A (L5), Group C (L7)
    #   all match stock verbatim with "chronicle"; Group B (L6) remains Chinese
    tb_s = stock_cases['third_party_story_below_cap']
    tb_b = base_cases['third_party_story_below_cap']
    tb_c = cand_cases['third_party_story_below_cap']
    assert tb_c[:6] == tb_b[:6] and tb_c[7] == tb_b[7]
    assert tb_c[3] == tb_s[3] and 'chronicle' in tb_c[3]['raw']
    assert tb_c[5] == tb_s[5] and 'chronicle' in tb_c[5]['raw']
    verify_multiplier(tb_c[6], '003079', '四倍')
    assert tb_c[7] == tb_s[7] and 'chronicle' in tb_c[7]['raw']

    # - at_cap mult=3 with Misc.STORY="chronicle": L2 & Group A (L4) match stock
    #   verbatim ("chronicle"), while Group B (L5) remains localized Chinese
    ta_s = stock_cases['third_party_story_at_cap_mult3']
    ta_b = base_cases['third_party_story_at_cap_mult3']
    ta_c = cand_cases['third_party_story_at_cap_mult3']
    assert ta_c[:5] == ta_b[:5]
    assert ta_c[2] == ta_s[2] and 'chronicle' in ta_c[2]['raw']
    assert ta_c[4] == ta_s[4] and 'chronicle' in ta_c[4]['raw']
    verify_multiplier(ta_c[5], '003079', '四倍')

    return {
        'boxW_and_overflow_checks': label_checks,
        'cases_verified': len(expected_cases),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--out-dir', type=Path)
    parser.add_argument('--baseline-formal', type=Path)
    args = parser.parse_args()

    anchors = resolve_anchors()
    current_formal = anchors['CURRENT_FORMAL']
    formal_dir, post_promotion = resolve_baseline(current_formal, args.baseline_formal)
    use_dir = anchors['USE']
    stock_core = anchors['STOCK_CORE']
    stock_java = anchors['STOCK_JAVA']

    if args.out_dir is not None:
        bundle = args.out_dir.resolve()
        assert bundle.is_relative_to(Path(os.environ['TEMP']).resolve(strict=True))
        assert not bundle.exists(), f'Output dir must not exist: {bundle}'
        bundle.mkdir(parents=True)
    else:
        bundle = Path(tempfile.mkdtemp(prefix='rc9-xp-bonus-max-mult-'))

    print('ANCHOR USE:', use_dir)
    print('ANCHOR CURRENT_FORMAL:', current_formal)
    print('ANCHOR BASELINE_FORMAL:', formal_dir)
    print('ANCHOR DATA:', anchors['DATA'])
    print('ANCHOR AUDIT:', anchors['AUDIT'])
    print('STOCK_CORE:', stock_core)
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

    # 1. Confirm parity with the pre-promotion baseline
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
        f'{GROUP_ID}\t{k}' for k in sorted(TARGETS)
    ]
    assert [row for row in prev_obf_rg_lines if row not in obf_rg_lines] == []

    rc9_new_rows = [
        line.split('\t')[0]
        for line in (formal_dir / 'rc9-new-keys.tsv')
        .read_text(encoding='utf-8')
        .splitlines()[1:]
        if line
    ]
    assert len(rc9_new_rows) == 5 and set(rc9_new_rows) == set(EXPECTED_RC9_NEW_KEYS), (
        rc9_new_rows
    )

    # 2. Merge manifests, export stage=0 drafts, import writes + held.tsv
    manifests_by_key: dict[str, list[str]] = {}
    base_manifest_counts: dict[str, int] = {}
    cand_manifest_counts: dict[str, int] = {}
    base_write_counts: dict[str, int] = {}
    cand_write_counts: dict[str, int] = {}
    held_counts: dict[str, int] = {}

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
        cand_manifest_counts[jar] = count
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
        prev_mf_lines = (
            (formal_dir / f'{jar}.tsv').read_text(encoding='utf-8').splitlines()
        )
        base_manifest_counts[jar] = len(prev_mf_lines)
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
            new_mf_lines = manifest.read_text(encoding='utf-8').splitlines()
            assert count == len(prev_mf_lines) + 4, (count, len(prev_mf_lines))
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

        # Held check must be byte-identical to FORMAL (e.g., 449 API / 142 OBF)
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

        written = import_snapshot(
            manifest,
            preview,
            writes,
            literal_percent_sites=lp,
            review_groups=rg_path,
        )
        cand_write_counts[jar] = written
        prev_writes_lines = (
            (formal_dir / 'writes' / f'{jar}.writes.tsv')
            .read_text(encoding='utf-8')
            .splitlines()
        )
        base_write_counts[jar] = len(prev_writes_lines)
        new_writes_lines = writes.read_text(encoding='utf-8').splitlines()
        if jar == 'starfarer.api.jar':
            assert (
                writes.read_bytes()
                == (formal_dir / 'writes' / f'{jar}.writes.tsv').read_bytes()
            )
        else:
            assert written == len(prev_writes_lines) + 4, (
                written,
                len(prev_writes_lines),
            )
            old_map = {line.split('\t', 1)[0]: line for line in prev_writes_lines}
            new_map = {line.split('\t', 1)[0]: line for line in new_writes_lines}
            assert not (old_map.keys() - new_map.keys())
            assert new_map.keys() - old_map.keys() == set(TARGETS)
            for k, v in old_map.items():
                assert new_map[k] == v, f'Existing OBF write drifted: {k}'
            for k in (*PRESERVED_OO0O_KEYS, *PRESERVED_MTF8_KEYS):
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
    base_disp_counts = collections.Counter(r['disposition'] for r in old_disp_rows)

    new_disp_rows = []
    changed_disp = set()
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
        elif k in (*GROUP_A_KEYS, *GROUP_C_KEYS):
            assert row['disposition'] == 'pending_locations', (k, row['disposition'])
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
    assert disp_counts['ordinary'] == base_disp_counts['ordinary'] + 4
    assert disp_counts['pending_locations'] == base_disp_counts['pending_locations'] - 4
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

    # 4. Full 4-Jar rebuild via Rc9BuildMain from STOCK_CORE: base and candidate
    builder_cp = compile_builder(bundle)
    base_build = bundle / 'base'
    cand_build = bundle / 'candidate'
    run_rc9_build(
        builder_cp,
        stock_core,
        formal_dir / 'starfarer.api.jar.tiny',
        formal_dir / 'starfarer_obf.jar.tiny',
        formal_dir / 'writes',
        base_build,
        logs_dir / 'build-base.log',
    )
    run_rc9_build(
        builder_cp,
        stock_core,
        tiny_root / 'starfarer.api.jar.tiny',
        tiny_root / 'starfarer_obf.jar.tiny',
        cand_writes,
        cand_build,
        logs_dir / 'build-candidate.log',
    )

    for j in JARS:
        assert sha256_file(base_build / j) == sha256_file(
            formal_dir / 'reviewed' / j
        ), f'base {j} != BASELINE_FORMAL/reviewed/{j}'

    # Build negative-control Jar stripping spaces around %s in #003079/#003080
    neg_stage = bundle / 'neg-nospace-stage'
    neg_build = bundle / 'neg-nospace'
    neg_stage.mkdir(parents=True, exist_ok=True)
    neg_build.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-cp',
            builder_cp,
            'org.fossic.starsector.preprocessing.v3.Rc9StructureMain',
            str(stock_core),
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
            str(stock_core),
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
    neg_obf_lines = []
    for line in (
        (cand_writes / 'starfarer_obf.jar.writes.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    ):
        cols = line.split('\t')
        if cols[0] in ('starfarer_obf.jar#003079', 'starfarer_obf.jar#003080'):
            no_boundaries = TARGETS[cols[0]][2].replace(' %s ', '%s')
            cols[6] = base64.b64encode(no_boundaries.encode('utf-8')).decode('ascii')
        neg_obf_lines.append('\t'.join(cols))
    neg_obf_writes = neg_stage / 'neg_nospace_obf.writes.tsv'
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
    for missing_key in sorted(TARGETS):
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
            assert GROUP_ID in str(exc) and missing_key in str(exc)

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
            stock_core,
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
        ('003077-wrong-word', 'starfarer_obf.jar#003077', '两倍', GROUP_ID),
        ('003078-braces', 'starfarer_obf.jar#003078', '{四倍}', GROUP_ID),
        (
            '003079-nospace',
            'starfarer_obf.jar#003079',
            '到达最高等级后，额外经验会将您的经验获得提高至原来的%s。',
            GROUP_ID,
        ),
        (
            '003079-nbsp',
            'starfarer_obf.jar#003079',
            '到达最高等级后，额外经验会将您的经验获得提高至原来的\u00a0%s\u00a0。',
            GROUP_ID,
        ),
        (
            '003080-nospace',
            'starfarer_obf.jar#003080',
            '到达最高等级后，额外经验会将您的经验获取量提高至 %s。',
            GROUP_ID,
        ),
        (
            '003080-braces',
            'starfarer_obf.jar#003080',
            '到达最高等级后，额外经验会将您的经验获取量提高至 {%s} 。',
            GROUP_ID,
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
            stock_core,
            tiny_root / 'starfarer.api.jar.tiny',
            tiny_root / 'starfarer_obf.jar.tiny',
            wdir,
            neg_dir / f'out-{tag}',
            err_sub,
        )
        neg_controls.append({'name': tag, 'result': 'REJECTED', 'detail': msg})

    # 6. VerifyPlayerXpBonusMaxMult (BytecodeVerifier + canonical reverse + LDCs)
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
                'VerifyPlayerXpBonusMaxMult.java'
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
            'VerifyPlayerXpBonusMaxMult',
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
    assert 'VERIFY_PLAYER_XP_BONUS_MAX_MULT_OK' in verify_line, verify_line
    print(verify_line)

    # 7. Real Pbuffer replay: stock, base, candidate, no-space and uninitialized.
    scene = ensure_scene(use_dir, bundle)
    pcls = bundle / 'probe-classes'
    pcls.mkdir(parents=True, exist_ok=True)
    other_libs = [str(p) for p in stock_core.glob('*.jar') if p.name not in JARS]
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
                'PlayerXpBonusMaxMultReplayProbe.java'
            ),
        ],
        check=True,
    )

    neg_cp = ';'.join([str(pcls), *cand_core_cp, *other_libs])
    neg_run = subprocess.run(
        [
            str(stock_java),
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
            'PlayerXpBonusMaxMultReplayProbe',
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
        ('stock', stock_core),
        ('base', base_build),
        ('candidate', cand_build),
        ('neg_nospace', neg_build),
    ):
        cp = ';'.join([str(pcls), *(str(jdir / j) for j in JARS), *other_libs])
        run = subprocess.run(
            [
                str(stock_java),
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
                'PlayerXpBonusMaxMultReplayProbe',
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
        probe_logs['neg_nospace'],
    )

    if post_promotion:
        for jar in JARS:
            assert sha256_file(cand_build / jar) == sha256_file(
                current_formal / 'reviewed' / jar
            ), jar
        assert (cand_meta / 'jar-all-dispositions.candidate.tsv').read_bytes() == (
            current_formal / 'jar-all-dispositions.tsv'
        ).read_bytes()
        print('POST_PROMOTION_FORMAL_PARITY_OK')
    assert resolve_anchors() == anchors, 'live 锚点已改变，须重新验证'

    summary = {
        'baseline_formal': str(formal_dir),
        'post_promotion_formal_parity': post_promotion,
        'anchors': {k: str(v) for k, v in anchors.items()},
        'bundle': str(bundle),
        'base_manifest_counts': base_manifest_counts,
        'candidate_manifest_counts': cand_manifest_counts,
        'base_write_counts': base_write_counts,
        'candidate_write_counts': cand_write_counts,
        'held_counts': held_counts,
        'rc9_new_keys': list(EXPECTED_RC9_NEW_KEYS),
        'base_ledger_counts': {
            'ordinary': base_disp_counts['ordinary'],
            'pending_locations': base_disp_counts['pending_locations'],
        },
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

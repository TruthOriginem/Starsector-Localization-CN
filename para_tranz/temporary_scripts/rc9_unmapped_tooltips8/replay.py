"""Isolated migration replay, guard verification, and native check for tooltips8."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import gettempdir
from typing import Any

from para_tranz.temporary_scripts.rule_firstpass_rc9 import anchors

from .guards import (
    materialize_tooltips8,
    verify_source_and_baseline,
)
from .manifest import (
    COHORT,
    HOLD_ITEMS,
    ITEMS,
    PRIORITY,
    TARGET_PATH,
    WRITE_ITEMS,
    require,
    verify_canonical_no_duplicate,
    verify_manifest_invariants,
    verify_mapping_excludes_eight,
)

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
NATIVE_PROBE_JAVA = DIR / 'VerifyTooltips8Rc9Native.java'
LEDGER_FIELDS = (
    'unmapped_cohort',
    'priority',
    'in_17847_data_ledger',
    'in_12518_jar_ledger',
    'full_key',
    'json_path',
    'disposition',
    'hold_reason',
    'rc8_source',
    'rc8_translation',
    'rc9_source',
    'overlay_target_value',
    'recommended_candidate',
    'rc9_consumer',
    'audit_notes',
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_head() -> str:
    return subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True
    ).strip()


def _default_temp_paths() -> tuple[Path, Path, Path]:
    temp_root = Path(gettempdir()).resolve()
    return (
        temp_root / 'starsector-rc9-remaining-data-f531f795',
        temp_root / 'starsector-rc9-current-use-audit.txt',
        temp_root
        / 'starsector-rc9-highlight-necessity/game/starsector/starsector-core',
    )


def _ensure_safe_output_dir(output: Path, forbidden_roots: tuple[Path, ...]) -> None:
    temp_root = Path(gettempdir()).resolve()
    resolved = output.resolve()
    require(
        resolved != temp_root and resolved.is_relative_to(temp_root),
        f'输出目录必须位于 TEMP 下的全新子目录：{resolved}',
    )
    require(not resolved.exists(), f'输出目录不得预先存在：{resolved}')
    for root in forbidden_roots:
        r = root.resolve()
        require(
            not resolved.is_relative_to(r) and not r.is_relative_to(resolved),
            f'输出目录不得与仓库或输入/锚点目录重叠：{resolved} vs {r}',
        )


def _build_ledger_rows(
    data_overlay_sha: str,
    new_overlay_sha: str,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for item in ITEMS:
        rows.append(
            {
                'unmapped_cohort': COHORT,
                'priority': PRIORITY,
                'in_17847_data_ledger': 'false',
                'in_12518_jar_ledger': 'false',
                'full_key': item.full_key,
                'json_path': item.json_path,
                'disposition': item.disposition,
                'hold_reason': item.hold_reason,
                'rc8_source': item.rc8_source,
                'rc8_translation': item.rc8_translation,
                'rc9_source': item.rc9_source,
                'overlay_target_value': item.overlay_target_value,
                'recommended_candidate': item.recommended_candidate,
                'rc9_consumer': item.rc9_consumer,
                'audit_notes': item.audit_notes,
            }
        )
    require(len(rows) == 8, f'台账行数必须为 8，当前={len(rows)}')
    require(
        data_overlay_sha != new_overlay_sha,
        '隔离输出 tooltips.json 与 DATA overlay 相同，未生效',
    )
    return rows


def _write_ledger_tsv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as fh:
        writer = csv.DictWriter(
            fh, fieldnames=LEDGER_FIELDS, delimiter='\t', lineterminator='\n'
        )
        writer.writeheader()
        writer.writerows(rows)


def _prepare_cjk_proxy_dir(
    proxy_dir: Path,
    core_dir: Path,
    overlay_tooltips_bytes: bytes,
) -> None:
    """Create a read-only TEMP proxy dir with static CJK fonts + cjkMode=true."""
    tooltips_dest = proxy_dir / TARGET_PATH
    tooltips_dest.parent.mkdir(parents=True, exist_ok=True)
    tooltips_dest.write_bytes(overlay_tooltips_bytes)

    settings_src = core_dir / 'data/config/settings.json'
    settings_text = settings_src.read_text(encoding='utf-8')
    patched_settings, count = re.subn(
        r'("cjkMode"\s*:\s*)false',
        r'\1true',
        settings_text,
        count=1,
    )
    require(count == 1, '无法在代理 settings.json 中定位 cjkMode=false')
    settings_dest = proxy_dir / 'data/config/settings.json'
    settings_dest.parent.mkdir(parents=True, exist_ok=True)
    settings_dest.write_text(patched_settings, encoding='utf-8', newline='')

    fonts_src = ROOT / 'localization/graphics/fonts'
    fonts_dest = proxy_dir / 'graphics/fonts'
    shutil.copytree(fonts_src, fonts_dest)


def _run_native_verification(
    output: Path,
    core_dir: Path,
    java_exe: Path,
    overlay_dir: Path,
    overlay_tooltips_bytes: bytes,
    *,
    run_cjk_proxy: bool,
) -> dict[str, str]:
    background = core_dir / 'graphics/backgrounds/background4.jpg'
    require(
        background.is_file(),
        '离屏验证需要完整 RC9 图形资源，请用 --core 指定'
        f'包含 {background.relative_to(core_dir).as_posix()} 的目录',
    )
    classes_dir = output / 'classes'
    classes_dir.mkdir(parents=True, exist_ok=False)
    cp_sep = ';' if os.name == 'nt' else ':'
    jars = sorted(core_dir.glob('*.jar'))
    require(bool(jars), f'在 {core_dir} 未找到游戏 Jar')
    core_cp = cp_sep.join(str(p) for p in jars)

    compile_cmd = [
        'javac',
        '-J-Dfile.encoding=UTF-8',
        '-encoding',
        'UTF-8',
        '--release',
        '17',
        '-cp',
        core_cp,
        '-d',
        str(classes_dir),
        str(NATIVE_PROBE_JAVA),
    ]
    proc = subprocess.run(
        compile_cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        check=False,
    )
    (output / 'javac.log').write_text(proc.stdout, encoding='utf-8')
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(
            proc.returncode, compile_cmd, output=proc.stdout
        )

    native_cp = f'{classes_dir}{cp_sep}{core_cp}'
    native_lib = core_dir / 'native/windows'
    probe_paths = output / 'probe-paths'
    empty_mods = probe_paths / 'mods'
    empty_saves = probe_paths / 'saves'
    empty_screenshots = probe_paths / 'screenshots'
    probe_logs = probe_paths / 'logs'
    for d in (empty_mods, empty_saves, empty_screenshots, probe_logs):
        d.mkdir(parents=True, exist_ok=True)
    reports: dict[str, str] = {}

    def invoke_probe(mode: str, overlay_arg: str, tsv_name: str, log_name: str) -> None:
        out_tsv = output / tsv_name
        cmd = [
            str(java_exe),
            '-Dfile.encoding=UTF-8',
            f'-Djava.library.path={native_lib}',
            f'-Dcom.fs.starfarer.settings.paths.mods={empty_mods}',
            f'-Dcom.fs.starfarer.settings.paths.saves={empty_saves}',
            f'-Dcom.fs.starfarer.settings.paths.screenshots={empty_screenshots}',
            f'-Dcom.fs.starfarer.settings.paths.logs={probe_logs}',
            '--enable-preview',
            '--add-opens=java.base/java.nio=ALL-UNNAMED',
            '--add-opens=java.base/jdk.internal.ref=ALL-UNNAMED',
            '-noverify',
            '-cp',
            native_cp,
            'VerifyTooltips8Rc9Native',
            mode,
            str(core_dir),
            overlay_arg,
            str(out_tsv),
        ]
        res = subprocess.run(
            cmd,
            cwd=output,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            check=False,
        )
        (output / log_name).write_text(res.stdout, encoding='utf-8')
        if res.returncode != 0:
            raise subprocess.CalledProcessError(res.returncode, cmd, output=res.stdout)
        reports[mode] = str(out_tsv)

    invoke_probe('stock', '-', 'native-verify-stock.tsv', 'native-stock.log')
    invoke_probe(
        'candidate',
        str(overlay_dir),
        'native-verify-candidate.tsv',
        'native-candidate.log',
    )

    if run_cjk_proxy:
        proxy_dir = output / 'cjk-proxy'
        _prepare_cjk_proxy_dir(proxy_dir, core_dir, overlay_tooltips_bytes)
        invoke_probe(
            'candidate-cjk-proxy',
            str(proxy_dir),
            'native-verify-cjk-proxy.tsv',
            'native-cjk-proxy.log',
        )

    return reports


def run_replay(
    *,
    pointers: Path,
    use_pointer: Path,
    core_dir: Path,
    java_exe: Path,
    output: Path,
    verify_native: bool = True,
    cjk_font_proxy: bool = True,
) -> dict[str, Any]:
    verify_manifest_invariants()
    mapping_check = verify_mapping_excludes_eight()

    data_dir, audit_dir, use_dir, formal_reviewed_dir = anchors(pointers, use_pointer)
    formal_dir = formal_reviewed_dir.parent
    canonical_check = verify_canonical_no_duplicate(audit_dir, data_dir, formal_dir)
    ledger_path = ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
    with ledger_path.open(encoding='utf-8-sig', newline='') as fh:
        reconciliation = list(csv.DictReader(fh, delimiter='\t', strict=True))
    ledger_items = {
        r['stable_key_or_path']: r
        for r in reconciliation
        if r['stable_key_or_path'] in {x.full_key for x in ITEMS}
    }
    require(
        len(reconciliation) == 354 and len(ledger_items) == 8,
        '独立映射外台账总数或八键覆盖不符',
    )
    for item in ITEMS:
        row = ledger_items[item.full_key]
        require(
            row['rc8_original'] == item.rc8_source.replace('\n', r'\n')
            and row['rc8_localization'] == item.rc8_translation.replace('\n', r'\n'),
            f'{item.full_key}: 映射外台账来源漂移',
        )
    pointer_files = (
        pointers / 'checked-data-layer-pointer.txt',
        pointers / 'checked-data-audit-pointer.txt',
        use_pointer,
        use_dir / 'latest-formal-v3-replay.txt',
    )

    rc8_orig_path = ROOT / 'original' / TARGET_PATH
    rc8_loc_path = ROOT / 'localization' / TARGET_PATH
    rc9_stock_path = core_dir / TARGET_PATH
    data_overlay_path = data_dir / 'overlay' / TARGET_PATH

    for p in (rc8_orig_path, rc8_loc_path, rc9_stock_path, data_overlay_path):
        require(p.is_file(), f'缺少必需文件：{p}')

    watched = (
        *pointer_files,
        ledger_path,
        rc8_orig_path,
        rc8_loc_path,
        rc9_stock_path,
        data_overlay_path,
        audit_dir / 'mapped-dispositions.json',
        audit_dir / 'summary.json',
        data_dir / 'verified-mapped.json',
        formal_dir / 'jar-all-dispositions.tsv',
        *sorted(core_dir.glob('*.jar')),
    )
    fingerprints = {p: _sha256_bytes(p.read_bytes()) for p in watched}

    _ensure_safe_output_dir(
        output,
        (
            ROOT,
            pointers,
            use_pointer,
            core_dir,
            data_dir,
            audit_dir,
            use_dir,
            formal_dir,
        ),
    )

    rc8_orig_text = rc8_orig_path.read_bytes().decode('utf-8')
    rc8_loc_text = rc8_loc_path.read_bytes().decode('utf-8')
    rc9_stock_text = rc9_stock_path.read_bytes().decode('utf-8')
    data_overlay_bytes = data_overlay_path.read_bytes()
    data_overlay_text = data_overlay_bytes.decode('utf-8')

    verify_source_and_baseline(
        rc8_orig_text, rc8_loc_text, rc9_stock_text, data_overlay_text
    )
    mat = materialize_tooltips8(data_overlay_text, rc8_loc_text, rc9_stock_text)
    require(mat.edit_count == len(WRITE_ITEMS), f'写入数异常：{mat.edit_count}')

    idempotent = materialize_tooltips8(mat.output_text, rc8_loc_text, rc9_stock_text)
    require(
        idempotent.edit_count == 0 and idempotent.output_text == mat.output_text,
        f'幂等重放失败：edits={idempotent.edit_count}',
    )

    output_bytes = mat.output_text.encode('utf-8')
    data_overlay_sha = _sha256_bytes(data_overlay_bytes)
    new_overlay_sha = _sha256_bytes(output_bytes)
    ledger_rows = _build_ledger_rows(data_overlay_sha, new_overlay_sha)

    output.mkdir(parents=True, exist_ok=False)
    overlay_dir = output / 'overlay'
    out_file = overlay_dir / TARGET_PATH
    out_file.parent.mkdir(parents=True, exist_ok=False)
    out_file.write_bytes(output_bytes)

    _write_ledger_tsv(output / 'unmapped-tooltips8-ledger.tsv', ledger_rows)
    ledger_doc = {
        'unmapped': True,
        'no_duplicate_with_data_17847': True,
        'no_duplicate_with_jar_12518': True,
        'cohort': COHORT,
        'priority': PRIORITY,
        'target_path': TARGET_PATH,
        'counts': {
            'total': len(ITEMS),
            'verified_write': len(WRITE_ITEMS),
            'review_hold': len(HOLD_ITEMS),
        },
        'items': ledger_rows,
    }
    (output / 'unmapped-tooltips8-ledger.json').write_text(
        json.dumps(ledger_doc, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )

    native_reports: dict[str, str] = {}
    if verify_native:
        native_reports = _run_native_verification(
            output,
            core_dir,
            java_exe,
            overlay_dir,
            output_bytes,
            run_cjk_proxy=cjk_font_proxy,
        )

    require(
        anchors(pointers, use_pointer)
        == (data_dir, audit_dir, use_dir, formal_reviewed_dir),
        '输入指针在重放期间变化，结果不可使用',
    )
    require(
        all(
            _sha256_bytes(p.read_bytes()) == value for p, value in fingerprints.items()
        ),
        '输入文件在重放期间变化，结果不可使用',
    )
    require(
        set(core_dir.glob('*.jar'))
        == {p for p in watched if p.parent == core_dir and p.suffix == '.jar'},
        '游戏 Jar 列表在重放期间变化',
    )
    result = {
        'head': _git_head(),
        'anchors': {
            'data': str(data_dir),
            'audit': str(audit_dir),
            'use': str(use_dir),
            'formal': str(formal_dir),
            'core': str(core_dir),
            'java': str(java_exe),
        },
        'mapping_check': mapping_check,
        'canonical_check': canonical_check,
        'overlay_files': [TARGET_PATH],
        'sha256': {
            'rc8_original': _sha256_bytes(rc8_orig_path.read_bytes()),
            'rc8_localized': _sha256_bytes(rc8_loc_path.read_bytes()),
            'rc9_stock': _sha256_bytes(rc9_stock_path.read_bytes()),
            'data_overlay': data_overlay_sha,
            'unmapped_tooltips8_overlay': new_overlay_sha,
        },
        'counts': {
            'total': len(ITEMS),
            'verified_write': len(WRITE_ITEMS),
            'review_hold': len(HOLD_ITEMS),
            'idempotent_edits': idempotent.edit_count,
        },
        'written_keys': list(mat.written_keys),
        'held_keys': list(mat.held_keys),
        'native_reports': native_reports,
        'native_proxy_boundaries': (
            [
                'LWJGL Pbuffer(800x600) offscreen context; full client not launched',
                'Minimal SectorAPI proxy and ProbeJumpPoint with empty destinations',
                'ProbeCampaign and ProbeFaction supply player faction heading colors; '
                'real tooltip dispatch and label rendering remain active',
                'candidate-cjk-proxy uses a TEMP font copy and cjkMode=true '
                'for CJK font glyph-width measurement',
            ]
            if verify_native
            else []
        ),
    }
    (output / 'result.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )
    return result


def build_parser() -> argparse.ArgumentParser:
    default_ptr, default_use_ptr, default_core = _default_temp_paths()
    default_java = default_core.parent / 'jre/bin/java.exe'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pointers', type=Path, default=default_ptr)
    parser.add_argument('--use-pointer', type=Path, default=default_use_ptr)
    parser.add_argument('--core', type=Path, default=default_core)
    parser.add_argument('--java', type=Path, default=default_java)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument(
        '--verify-native',
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    parser.add_argument(
        '--cjk-font-proxy',
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    result = run_replay(
        pointers=args.pointers,
        use_pointer=args.use_pointer,
        core_dir=args.core,
        java_exe=args.java,
        output=args.output,
        verify_native=args.verify_native,
        cjk_font_proxy=args.cjk_font_proxy,
    )
    print(json.dumps(result['counts'], ensure_ascii=False))


if __name__ == '__main__':
    main()

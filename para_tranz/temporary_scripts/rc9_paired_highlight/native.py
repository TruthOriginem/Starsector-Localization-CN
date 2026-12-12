"""Run native RC9 full rules.csv readback and oO0o highlight verification."""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    diff_sites,
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import MANIFEST_PATH, load_manifest
from .replay import (
    DEFAULT_STOCK_CORE,
    USE_AUDIT_PTR,
    _resolve_stock_rules,
    default_base_dir,
)

PACKAGE_DIR = Path(__file__).resolve().parent
SHARED_DIR = PACKAGE_DIR.parent
REPO_ROOT = PACKAGE_DIR.parents[2]
DEFAULT_JAVA_DIR = Path(r'F:/Game/Starsector/0985-RC9/jre/bin')

NEGATIVE_CONTROL_RULES = (
    'BFFItalkToEngineer12',
    'PLLeaveThreatsC2',
    'lppBeholderShrineOfferingEnough',
    'lppBeholderShrineOfferingNotEnough',
)


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8', errors='surrogateescape')).decode(
        'ascii'
    )


def default_formal_dir() -> Path:
    """Resolve formal v3 bundle dir read-only from live audit pointer."""
    use_dir = Path(USE_AUDIT_PTR.read_text(encoding='utf-8').strip())
    ptr = use_dir / 'latest-formal-v3-replay.txt'
    return Path(ptr.read_text(encoding='utf-8').strip())


def build_classpath(stock_core: Path, formal_dir: Path) -> tuple[list[Path], str]:
    """Assemble RC9 classpath prioritizing formal reviewed JARs."""
    reviewed = formal_dir / 'reviewed'
    jars: list[Path] = []
    for name in REVIEWED_JARS:
        jar = reviewed / name
        if not jar.is_file():
            raise ReviewRequired(f'缺少 formal reviewed JAR：{jar}')
        jars.append(jar)
    reviewed_names = set(REVIEWED_JARS)
    for jar in sorted(stock_core.glob('*.jar')):
        if jar.name not in reviewed_names:
            jars.append(jar)
    return jars, os.pathsep.join(str(p) for p in jars)


def _build_native_probe_tsv(
    out_tsv: Path,
    manifest: dict[str, Any],
    stock_table: dict[str, dict[str, str]],
    base_table: dict[str, dict[str, str]],
    cand_table: dict[str, dict[str, str]],
    loc_table: dict[str, dict[str, str]],
) -> None:
    lines: list[str] = []
    approved_rids = sorted(
        {e['rule_id'] for e in manifest['entries'] if e['disposition'] == 'approved'}
    )
    for rid in approved_rids:
        s_row, b_row, c_row = stock_table[rid], base_table[rid], cand_table[rid]
        lines.append(
            '\t'.join(
                [
                    _b64('APPROVED'),
                    _b64(rid),
                    _b64(s_row['text']),
                    _b64(s_row['script']),
                    _b64(b_row['text']),
                    _b64(b_row['script']),
                    _b64(c_row['text']),
                    _b64(c_row['script']),
                ]
            )
        )
    for rid in NEGATIVE_CONTROL_RULES:
        s_row, b_row, c_row, l_row = (
            stock_table[rid],
            base_table[rid],
            cand_table[rid],
            loc_table[rid],
        )
        lines.append(
            '\t'.join(
                [
                    _b64('HELD_CONTROL'),
                    _b64(rid),
                    _b64(s_row['text']),
                    _b64(s_row['script']),
                    _b64(b_row['text']),
                    _b64(b_row['script']),
                    _b64(c_row['text']),
                    _b64(c_row['script']),
                ]
            )
        )
        neg_text = c_row['text'] if rid == 'PLLeaveThreatsC2' else l_row['text']
        neg_script = l_row['script'] if rid == 'PLLeaveThreatsC2' else s_row['script']
        lines.append(
            '\t'.join(
                [
                    _b64('HELD_NEGATIVE'),
                    _b64(rid),
                    _b64(s_row['text']),
                    _b64(s_row['script']),
                    _b64(b_row['text']),
                    _b64(b_row['script']),
                    _b64(neg_text),
                    _b64(neg_script),
                ]
            )
        )
    out_tsv.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def run_native_checks(
    candidate_dir: Path,
    *,
    base_dir: Path | None = None,
    stock_core: Path = DEFAULT_STOCK_CORE,
    formal_dir: Path | None = None,
    localization_rules: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile and execute native readback + AST/dispatch/oO0o highlight probes."""
    use_ptr_before = (
        USE_AUDIT_PTR.read_text(encoding='utf-8').strip()
        if USE_AUDIT_PTR.exists()
        else None
    )

    candidate_dir = candidate_dir.resolve()
    base_resolved = (base_dir or default_base_dir()).resolve()
    formal_resolved = (formal_dir or default_formal_dir()).resolve()
    stock_core = stock_core.resolve()
    stock_rules = _resolve_stock_rules(stock_core)
    loc_rules = (localization_rules or (REPO_ROOT / 'localization' / RULES)).resolve()

    temp_root = Path(tempfile.gettempdir()).resolve()
    if output_dir is None:
        out_root = Path(tempfile.mkdtemp(prefix='rc9-paired-highlight-native-'))
    else:
        out_root = output_dir.resolve()
        if not out_root.is_relative_to(temp_root):
            raise ReviewRequired(f'原生校验输出必须位于 TEMP：{out_root}')
        if out_root.exists():
            raise ReviewRequired(f'原生校验输出目录已存在：{out_root}')
        out_root.mkdir(parents=True)

    manifest = load_manifest(MANIFEST_PATH)
    cand_rules = candidate_dir / 'overlay' / RULES
    base_rules = base_resolved / 'overlay' / RULES

    base_rows = rule_rows(read_rules_file(base_rules))
    cand_rows = rule_rows(read_rules_file(cand_rules))
    stock_rows = rule_rows(read_rules_file(stock_rules))
    loc_rows = rule_rows(read_rules_file(loc_rules))

    sites = diff_sites(base_rows, cand_rows)
    expected_n = manifest['counts']['approved']
    if len(sites) != expected_n:
        raise ReviewRequired(
            f'base -> candidate 改动格数异常：expected {expected_n}, got {len(sites)}'
        )
    sites_tsv = out_root / 'base-to-candidate-sites.tsv'
    write_sites_tsv(sites_tsv, sites)

    jars, cp = build_classpath(stock_core, formal_resolved)
    classes_dir = out_root / 'classes'
    classes_dir.mkdir(parents=True)

    javac_exe = DEFAULT_JAVA_DIR / 'javac.exe'
    java_exe = DEFAULT_JAVA_DIR / 'java.exe'
    java_sources = [
        SHARED_DIR / 'VerifyAddTextSmall.java',
        SHARED_DIR / 'VerifyRc9DisplayBodyReadback.java',
        PACKAGE_DIR / 'VerifyPairedHighlightNative.java',
    ]
    subprocess.run(
        [
            str(javac_exe),
            '-encoding',
            'UTF-8',
            '-cp',
            cp,
            '-d',
            str(classes_dir),
            *(str(s) for s in java_sources),
        ],
        check=True,
    )

    run_cp = os.pathsep.join([str(classes_dir), cp])
    readback_scratch = out_root / 'readback-scratch'
    readback_scratch.mkdir()

    def _run_java(main_class: str, java_args: list[str]) -> list[str]:
        proc = subprocess.run(
            [
                str(java_exe),
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-cp',
                run_cp,
                main_class,
                *java_args,
            ],
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        if proc.returncode != 0:
            raise ReviewRequired(
                f'{main_class} 失败 (rc={proc.returncode}):\n'
                f'stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}'
            )
        return proc.stdout.strip().splitlines()

    readback_out = _run_java(
        'VerifyRc9DisplayBodyReadback',
        [
            str(base_rules),
            str(cand_rules),
            str(sites_tsv),
            str(jars[0]),
            str(readback_scratch),
        ],
    )

    probe_tsv = out_root / 'native-probe.b64.tsv'
    _build_native_probe_tsv(
        probe_tsv, manifest, stock_rows, base_rows, cand_rows, loc_rows
    )
    probe_out = _run_java('VerifyPairedHighlightNative', [str(probe_tsv)])

    if use_ptr_before is not None:
        use_ptr_after = USE_AUDIT_PTR.read_text(encoding='utf-8').strip()
        if use_ptr_before != use_ptr_after:
            raise ReviewRequired('原生校验期间 use-audit 指针发生漂移')

    result = {
        'output': str(out_root),
        'candidate': str(candidate_dir),
        'formal_dir': str(formal_resolved),
        'diff_sites_count': len(sites),
        'readback_stdout': readback_out,
        'probe_stdout': probe_out,
    }
    (out_root / 'native-result.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Run native RC9 full readback and oO0o highlight probe.'
    )
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--base', type=Path, default=None)
    parser.add_argument('--stock', type=Path, default=DEFAULT_STOCK_CORE)
    parser.add_argument('--formal-dir', type=Path, default=None)
    parser.add_argument('--localization', type=Path, default=None)
    parser.add_argument('--output', type=Path, default=None)
    args = parser.parse_args()

    res = run_native_checks(
        args.candidate,
        base_dir=args.base,
        stock_core=args.stock,
        formal_dir=args.formal_dir,
        localization_rules=args.localization,
        output_dir=args.output,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

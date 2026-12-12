"""RC9 native rules.csv readback and runtime probe runner for the 15 script clues."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    diff_sites,
    snapshot_anchors,
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import EXPECTED_SITES, require
from .replay import DEFAULT_STOCK


def default_formal_dir() -> Path:
    temp = Path(os.environ.get('TEMP', tempfile.gettempdir()))
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    require(use_ptr.is_file(), f'找不到 USE 指针：{use_ptr}')
    use_dir = Path(use_ptr.read_text(encoding='utf-8').strip())
    formal_ptr = use_dir / 'latest-formal-v3-replay.txt'
    require(formal_ptr.is_file(), f'找不到 formal 指针：{formal_ptr}')
    return Path(formal_ptr.read_text(encoding='utf-8').strip())


def _safe_snapshot(ptr: Path, use_ptr: Path) -> dict[str, str] | None:
    if not (
        (ptr / 'checked-data-layer-pointer.txt').is_file()
        and (ptr / 'checked-data-audit-pointer.txt').is_file()
        and use_ptr.is_file()
    ):
        return None
    return snapshot_anchors(ptr, use_ptr)


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    formal: Path,
    output: Path,
) -> Path:
    """Compile and execute native RC9 full readback and positive/negative probes."""
    base, candidate, stock, formal, output = (
        p.resolve() for p in (base, candidate, stock, formal, output)
    )
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '原生验证输出必须是尚不存在的 TEMP 目录',
    )
    core = stock.parents[2]
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    reviewed = formal / 'reviewed'
    require(reviewed.is_dir(), f'找不到 formal/reviewed 目录：{reviewed}')

    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到游戏 JRE：{java}')

    jars = [reviewed / name for name in REVIEWED_JARS]
    require(all(jar.is_file() for jar in jars), '缺少 formal/reviewed 审计 Jar')
    jars += [p for p in sorted(core.glob('*.jar')) if p.name not in REVIEWED_JARS]
    cp = os.pathsep.join(map(str, jars))

    base_csv = base / 'overlay' / RULES
    cand_csv = candidate / 'overlay' / RULES
    require(base_csv.is_file() and cand_csv.is_file(), '缺少基底或候选 rules.csv')

    stock_table = rule_rows(read_rules_file(stock))
    base_table = rule_rows(read_rules_file(base_csv))
    cand_table = rule_rows(read_rules_file(cand_csv))

    base_cand_sites = diff_sites(base_table, cand_table)
    expected_sites = list(EXPECTED_SITES)
    require(
        base_cand_sites == expected_sites,
        f'基底到候选仅允许修改 {len(expected_sites)} 处目标，'
        f'实际：{len(base_cand_sites)}',
    )
    stock_base_sites = diff_sites(stock_table, base_table)
    stock_cand_sites = diff_sites(stock_table, cand_table)

    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = _safe_snapshot(ptr, use_ptr)

    output.mkdir(parents=True)
    if start is not None:
        (output / 'anchors-start.json').write_text(
            json.dumps(start, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyRevisedScriptReuseNative.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]

    def run(name: str, cmd: Sequence[object], marker: str | None = None) -> str:
        proc = subprocess.run(
            [str(x) for x in cmd],
            cwd=output,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
        )
        (output / f'{name}.log').write_text(proc.stdout, encoding='utf-8')
        require(
            proc.returncode == 0
            and 'Problem with command' not in proc.stdout
            and 'Exception:' not in proc.stdout
            and (marker is None or marker in proc.stdout),
            f'{name} 失败，请检查 {output / (name + ".log")}',
        )
        return proc.stdout

    run(
        'compile',
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-cp',
            cp,
            '-d',
            classes,
            *sources,
        ],
    )

    write_sites_tsv(output / 'stock-base-sites.tsv', stock_base_sites)
    write_sites_tsv(output / 'base-cand-sites.tsv', base_cand_sites)
    write_sites_tsv(output / 'stock-cand-sites.tsv', stock_cand_sites)

    readback_cp = f'{classes}{os.pathsep}{cp}'
    log4j = scripts / 'rc9_kanta_options/log4j.properties'
    java_prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        f'-Djava.library.path={core / "native/windows"}',
        '-Dlog4j.configuration=' + log4j.as_uri(),
        '-cp',
        readback_cp,
    ]
    for name, before_csv, after_csv, sites_tsv, kind, count in (
        (
            'readback-stock-base',
            stock,
            base_csv,
            output / 'stock-base-sites.tsv',
            'display field',
            len(stock_base_sites),
        ),
        (
            'readback-base-cand',
            base_csv,
            cand_csv,
            output / 'base-cand-sites.tsv',
            'display field',
            len(expected_sites),
        ),
        (
            'readback-stock-cand',
            stock,
            cand_csv,
            output / 'stock-cand-sites.tsv',
            'display field',
            len(stock_cand_sites),
        ),
    ):
        scratch = output / f'scratch-{name}'
        scratch.mkdir()
        run(
            name,
            [
                *java_prefix,
                'VerifyRc9DisplayBodyReadback',
                before_csv,
                after_csv,
                sites_tsv,
                reviewed / 'starfarer_obf.jar',
                scratch,
            ],
            marker=(
                'PASS RC9 patched merger readback: '
                f'10627 rule IDs; exactly {count} {kind} changes.'
            ),
        )

    probe_scratch = output / 'scratch-probe'
    probe_scratch.mkdir()
    probe_out = run(
        'native-probe',
        [
            *java_prefix,
            'VerifyRevisedScriptReuseNative',
            stock,
            base_csv,
            cand_csv,
            probe_scratch,
        ],
        marker='PASS VerifyRevisedScriptReuseNative: rules=10627',
    )
    (output / 'summary.json').write_text(
        json.dumps(
            {
                'base': str(base),
                'candidate': str(candidate),
                'stock': str(stock),
                'formal': str(formal),
                'diff_sites_count': len(base_cand_sites),
                'probe_tail': probe_out.strip().splitlines()[-1],
            },
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )

    end = _safe_snapshot(ptr, use_ptr)
    if end is not None:
        (output / 'anchors-end.json').write_text(
            json.dumps(end, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
    require(start == end, '原生验证期间指针或 HEAD 意外变化')
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', type=Path, default=DEFAULT_STOCK)
    parser.add_argument('--formal', type=Path, default=None)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = run_native_probe(
        base=args.base,
        candidate=args.candidate,
        stock=args.stock,
        formal=args.formal or default_formal_dir(),
        output=args.output,
    )
    print(out)


if __name__ == '__main__':
    main()

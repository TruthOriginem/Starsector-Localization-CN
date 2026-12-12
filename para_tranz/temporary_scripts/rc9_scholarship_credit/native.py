"""Native full-table readback, formal Jar unit check, and behavior probe."""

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

from .guards import HELD_TEXT_SPECS, mechanical_substitute_text, require

REPO = Path(__file__).resolve().parents[3]


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    formal: Path,
    output: Path,
) -> Path:
    """Compile and execute full-table readback plus formal/behavior/oO0o probes."""
    base, candidate, stock, formal, output = (
        p.resolve() for p in (base, candidate, stock, formal, output)
    )
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '原生验证输出必须是尚不存在的 TEMP 目录',
    )
    for protected in (REPO, base, candidate, stock.parent, formal):
        require(
            not output.is_relative_to(protected)
            and not protected.is_relative_to(output),
            f'原生验证输出不得与受保护路径重叠：{protected}',
        )

    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = (
        snapshot_anchors(ptr, use_ptr) if ptr.exists() and use_ptr.exists() else None
    )

    core = stock.parents[2]
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    reviewed = formal / 'reviewed'
    require(reviewed.is_dir(), f'找不到 formal/reviewed 目录：{reviewed}')

    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到游戏 JRE：{java}')

    jars = [reviewed / name for name in REVIEWED_JARS]
    require(all(jar.is_file() for jar in jars), '缺少 formal/reviewed 审计 Jar')
    jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
    cp = os.pathsep.join(map(str, jars))

    base_csv = base / 'overlay' / RULES
    cand_csv = candidate / 'overlay' / RULES
    require(base_csv.is_file() and cand_csv.is_file(), '缺少基底或候选 rules.csv')
    require(
        base_csv.read_bytes() == cand_csv.read_bytes(),
        '留审候选 rules.csv 必须与基底逐字节一致',
    )

    stock_table = rule_rows(read_rules_file(stock))
    base_table = rule_rows(read_rules_file(base_csv))
    cand_table = rule_rows(read_rules_file(cand_csv))

    base_cand_sites = diff_sites(base_table, cand_table)
    require(
        not base_cand_sites,
        f'基底到候选禁止修改任何字段，实际：{base_cand_sites}',
    )
    stock_base_sites = diff_sites(stock_table, base_table)
    stock_cand_sites = diff_sites(stock_table, cand_table)
    require(
        stock_base_sites == stock_cand_sites and bool(stock_cand_sites),
        '原版到基底与原版到候选差分不一致',
    )

    output.mkdir(parents=True)
    if start is not None:
        (output / 'anchors-start.json').write_text(
            json.dumps(start, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )

    previews_path = output / 'mechanical-previews.json'
    previews_path.write_text(
        json.dumps(
            [
                {
                    'id': spec.rule_id,
                    'trigger': 'DialogOptionSelected',
                    'text': mechanical_substitute_text(spec),
                }
                for spec in HELD_TEXT_SPECS
            ],
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )

    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyScholarshipCreditNative.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]

    def run(name: str, cmd: Sequence[object], marker: str | None = None) -> None:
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
            proc.returncode == 0 and (marker is None or marker in proc.stdout),
            f'{name} 失败，请检查 {output / (name + ".log")}',
        )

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
    write_sites_tsv(output / 'stock-cand-sites.tsv', stock_cand_sites)

    readback_cp = f'{classes}{os.pathsep}{cp}'
    log4j = scripts / 'rc9_kanta_options/log4j.properties'
    java_prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        f'-Djava.library.path={core / "native" / "windows"}',
        '-Dlog4j.configuration=' + log4j.as_uri(),
        '-cp',
        readback_cp,
    ]
    for name, after_csv, sites_tsv, count in (
        (
            'readback-stock-base',
            base_csv,
            output / 'stock-base-sites.tsv',
            len(stock_base_sites),
        ),
        (
            'readback-stock-cand',
            cand_csv,
            output / 'stock-cand-sites.tsv',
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
                stock,
                after_csv,
                sites_tsv,
                reviewed / 'starfarer_obf.jar',
                scratch,
            ],
            marker=(
                'PASS RC9 patched merger readback: '
                f'10627 rule IDs; exactly {count} display field changes.'
            ),
        )

    probe_scratch = output / 'scratch-probe'
    probe_scratch.mkdir()
    run(
        'native-probe',
        [
            *java_prefix,
            'VerifyScholarshipCreditNative',
            stock,
            base_csv,
            cand_csv,
            core / 'starfarer.api.jar',
            reviewed / 'starfarer.api.jar',
            previews_path,
            probe_scratch,
        ],
        marker='PASS VerifyScholarshipCreditNative: rules=10627',
    )

    if start is not None:
        end = snapshot_anchors(ptr, use_ptr)
        (output / 'anchors-end.json').write_text(
            json.dumps(end, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        require(
            start == end,
            '原生验证期间 HEAD 或 DATA、AUDIT、USE、FORMAL 指针已变化',
        )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--formal', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = run_native_probe(
        base=args.base,
        candidate=args.candidate,
        stock=args.stock,
        formal=args.formal,
        output=args.output,
    )
    print(out)


if __name__ == '__main__':
    main()

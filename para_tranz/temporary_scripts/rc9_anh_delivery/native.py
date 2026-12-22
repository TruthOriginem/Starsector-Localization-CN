"""Native readback, AddTextSmall AST, and SDR probes for rc9_anh_delivery."""

from __future__ import annotations

import argparse
import base64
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
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import (
    ADD_TEXT_SMALL_EN,
    ADD_TEXT_SMALL_ZH,
    QUEST_END_RULE,
    require,
)

ZH_SMALL_LABEL = '把可能是 Volturn 反抗军的人员交给了 辛达强权'


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    formal: Path,
    output: Path,
) -> Path:
    """Compile and run AddTextSmall, full readback, and ANH+SDR runtime probes."""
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
    jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
    cp = os.pathsep.join(map(str, jars))

    base_overlay = base / 'overlay'
    cand_overlay = candidate / 'overlay'
    base_csv = base_overlay / RULES
    cand_csv = cand_overlay / RULES
    require(base_csv.is_file() and cand_csv.is_file(), '缺少基底或候选 rules.csv')

    base_files = _files_in(base_overlay)
    cand_files = _files_in(cand_overlay)
    require(base_files.keys() == cand_files.keys(), '叠加层文件集合发生变化')
    for rel, b_file in base_files.items():
        if rel != RULES:
            require(
                b_file.read_bytes() == cand_files[rel].read_bytes(),
                f'非目标叠加文件发生变更：{rel}',
            )

    stock_table = rule_rows(read_rules_file(stock))
    base_table = rule_rows(read_rules_file(base_csv))
    cand_table = rule_rows(read_rules_file(cand_csv))

    base_cand_sites = diff_sites(base_table, cand_table)
    require(
        base_cand_sites == [(QUEST_END_RULE, 'script')],
        f'基底到候选仅允许修改 {QUEST_END_RULE}.script，实际：{base_cand_sites}',
    )
    stock_base_sites = diff_sites(stock_table, base_table)
    stock_cand_sites = diff_sites(stock_table, cand_table)

    output.mkdir(parents=True)
    (output / 'explicit-inputs.json').write_text(
        json.dumps(
            {
                'base': str(base),
                'candidate': str(candidate),
                'stock': str(stock),
                'formal': str(formal),
            },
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
        Path(__file__).with_name('VerifyAnhDeliveryNative.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]

    def run(
        name: str,
        cmd: Sequence[object],
        marker: str | None = None,
        *,
        forbid_warn: bool = False,
    ) -> None:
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
            and (marker is None or marker in proc.stdout)
            and (not forbid_warn or 'WARN ' not in proc.stdout),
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
    write_sites_tsv(output / 'base-cand-sites.tsv', base_cand_sites)
    write_sites_tsv(output / 'stock-cand-sites.tsv', stock_cand_sites)

    readback_cp = f'{classes}{os.pathsep}{cp}'
    log4j = scripts / 'rc9_kanta_options/log4j.properties'
    java_prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        '-Dlog4j.configuration=' + log4j.as_uri(),
        '-cp',
        readback_cp,
    ]

    add_tsv = output / 'anh-addtextsmall.tsv'
    add_tsv.write_text(
        '\t'.join(
            (
                _b64(f'{QUEST_END_RULE}#0'),
                _b64(ADD_TEXT_SMALL_EN),
                _b64(ADD_TEXT_SMALL_ZH),
                _b64(ZH_SMALL_LABEL),
            )
        )
        + '\n',
        encoding='utf-8',
    )
    run(
        'verify-add-text-small',
        [*java_prefix, 'VerifyAddTextSmall', add_tsv],
        marker='Verified actual RC9 parser + literal display commands: 1 commands',
    )

    for name, before_csv, after_csv, sites_tsv, count in (
        (
            'readback-stock-base',
            stock,
            base_csv,
            output / 'stock-base-sites.tsv',
            len(stock_base_sites),
        ),
        (
            'readback-base-cand',
            base_csv,
            cand_csv,
            output / 'base-cand-sites.tsv',
            1,
        ),
        (
            'readback-stock-cand',
            stock,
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
                before_csv,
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
            'VerifyAnhDeliveryNative',
            stock,
            base_csv,
            cand_csv,
            probe_scratch,
        ],
        marker='PASS VerifyAnhDeliveryNative: rules=10627',
        forbid_warn=True,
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

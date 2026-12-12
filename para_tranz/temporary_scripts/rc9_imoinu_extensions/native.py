"""Native readback and real dispatch probes for Imoinu cluster extensions."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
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

from .guards import SPECS, require

EXPECTED_RULE_COUNT = 10627
WARNING_LINE = re.compile(r'^WARNING: variable \[.+\] only used once; rule id: \[.+\]$')
NOVERIFY_WARN = re.compile(
    r'^OpenJDK .* warning: Options -Xverify:none and -noverify\b'
)
DIAGNOSTIC = re.compile(r'(?i)(?:\bwarn(?:ing)?\b|\berror\b|\bexception\b)')


def _check_dispatch_log(mode: str, stdout: str) -> Counter[str]:
    lines = stdout.splitlines()
    require(lines.count('RUNTIME_BEGIN') == 1, f'{mode}: 缺少唯一执行期标记')
    marker = lines.index('RUNTIME_BEGIN')
    load_lines, runtime_lines = lines[:marker], lines[marker + 1 :]
    warnings = Counter(line for line in load_lines if WARNING_LINE.fullmatch(line))
    require(
        not any(
            DIAGNOSTIC.search(line)
            and not WARNING_LINE.fullmatch(line)
            and not NOVERIFY_WARN.match(line)
            and not line.startswith('INFO ')
            for line in load_lines
        ),
        f'{mode}: 装载期出现意外诊断',
    )
    require(
        not any(DIAGNOSTIC.search(line) for line in runtime_lines),
        f'{mode}: 执行期出现诊断',
    )
    require(
        any(
            line.startswith(f'PASS VerifyImoinuExtensionsNative ({mode}):')
            for line in runtime_lines
        ),
        f'{mode}: 缺少通过标记',
    )
    return warnings


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    output: Path,
    formal: Path | None = None,
) -> Path:
    """Compile and run native readback plus positive/negative Imoinu dispatch."""
    base, candidate, stock, output = (
        p.resolve() for p in (base, candidate, stock, output)
    )
    if formal is not None:
        formal = formal.resolve()

    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '原生验证输出必须是尚不存在的 TEMP 目录',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = snapshot_anchors(ptr, use_ptr)

    core = stock.parents[2]
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到游戏 JRE：{java}')

    stock_jars = sorted(core.glob('*.jar'))
    require(bool(stock_jars), f'找不到游戏核心 Jar：{core}')
    if formal is not None:
        reviewed = formal / 'reviewed'
        require(reviewed.is_dir(), f'找不到 formal/reviewed 目录：{reviewed}')
        active_jars = [reviewed / name for name in REVIEWED_JARS]
        require(all(jar.is_file() for jar in active_jars), '缺少 formal/reviewed Jar')
        active_jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
        active_rules_jar = reviewed / 'starfarer_obf.jar'
    else:
        reviewed = None
        active_jars = stock_jars
        active_rules_jar = core / 'starfarer_obf.jar'

    stock_cp = os.pathsep.join(map(str, stock_jars))
    active_cp = os.pathsep.join(map(str, active_jars))

    base_csv = base / 'overlay' / RULES
    cand_csv = candidate / 'overlay' / RULES
    require(base_csv.is_file() and cand_csv.is_file(), '缺少基底或候选 rules.csv')

    stock_table = rule_rows(read_rules_file(stock))
    base_table = rule_rows(read_rules_file(base_csv))
    cand_table = rule_rows(read_rules_file(cand_csv))

    expected_sites = {(spec.target_rule_id, spec.field) for spec in SPECS}
    base_cand_sites = diff_sites(base_table, cand_table)
    require(
        len(base_cand_sites) == len(SPECS) and set(base_cand_sites) == expected_sites,
        f'基底到候选仅允许修改 {sorted(expected_sites)}，实际：{base_cand_sites}',
    )
    stock_base_sites = diff_sites(stock_table, base_table)
    stock_cand_sites = diff_sites(stock_table, cand_table)

    output.mkdir(parents=True)
    (output / 'anchors-start.json').write_text(
        json.dumps(start, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyImoinuExtensionsNative.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]

    def run(
        name: str,
        cmd: Sequence[object],
        marker: str | None = None,
    ) -> str:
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
            active_cp,
            '-d',
            classes,
            *sources,
        ],
    )

    write_sites_tsv(output / 'stock-base-sites.tsv', stock_base_sites)
    write_sites_tsv(output / 'base-cand-sites.tsv', base_cand_sites)
    write_sites_tsv(output / 'stock-cand-sites.tsv', stock_cand_sites)

    log4j = output / 'log4j.properties'
    log4j.write_text(
        'log4j.rootLogger=INFO, stdout\n'
        'log4j.appender.stdout=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.stdout.Target=System.out\n'
        'log4j.appender.stdout.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.stdout.layout.ConversionPattern=%p %c - %m%n\n',
        encoding='ascii',
    )

    def java_cmd(cp: str) -> list[object]:
        return [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            f'-Djava.library.path={core / "native" / "windows"}',
            '-Dlog4j.configuration=' + log4j.as_uri(),
            '-cp',
            f'{classes}{os.pathsep}{cp}',
        ]

    mode_label = 'patched merger' if reviewed is not None else 'native'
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
            len(SPECS),
        ),
        (
            'readback-stock-cand',
            stock,
            cand_csv,
            output / 'stock-cand-sites.tsv',
            len(stock_cand_sites),
        ),
    ):
        extra: list[object] = []
        if reviewed is not None:
            scratch = output / f'scratch-{name}'
            scratch.mkdir()
            extra = [reviewed / 'starfarer_obf.jar', scratch]
        run(
            name,
            [
                *java_cmd(active_cp),
                'VerifyRc9DisplayBodyReadback',
                before_csv,
                after_csv,
                sites_tsv,
                *extra,
            ],
            marker=(
                f'PASS RC9 {mode_label} readback: '
                f'{EXPECTED_RULE_COUNT} rule IDs; '
                f'exactly {count} display field changes.'
            ),
        )

    load_warnings: list[Counter[str]] = []
    for mode, csv_path, cp, expected_jar in (
        ('stock', stock, stock_cp, core / 'starfarer_obf.jar'),
        ('base', base_csv, active_cp, active_rules_jar),
        ('cand', cand_csv, active_cp, active_rules_jar),
    ):
        isolated = output / f'isolated-{mode}'
        (isolated / RULES).parent.mkdir(parents=True)
        shutil.copyfile(csv_path, isolated / RULES)
        stdout = run(
            f'dispatch-{mode}',
            [
                *java_cmd(cp),
                'VerifyImoinuExtensionsNative',
                mode,
                isolated,
                output,
                expected_jar,
            ],
            marker=(
                f'PASS VerifyImoinuExtensionsNative ({mode}): '
                f'rules={EXPECTED_RULE_COUNT}'
            ),
        )
        load_warnings.append(_check_dispatch_log(mode, stdout))

    require(
        load_warnings[0] == load_warnings[1] == load_warnings[2],
        '三端装载期警告多重集不一致',
    )
    traces = [
        (output / f'trace-{mode}.json').read_bytes()
        for mode in ('stock', 'base', 'cand')
    ]
    displays = {
        mode: json.loads((output / f'displays-{mode}.json').read_text(encoding='utf-8'))
        for mode in ('stock', 'base', 'cand')
    }
    require(
        traces[0] == traces[1] == traces[2],
        '原版、基底与候选控制派发轨迹不一致',
    )
    require(
        displays['stock'] != displays['base'] and displays['base'] != displays['cand'],
        '显示层三端差异校验失败',
    )
    changed_display_keys = sorted(
        k for k in displays['base'] if displays['base'][k] != displays['cand'][k]
    )
    expected_display_keys = sorted(
        [
            'SaluteLiarB_text',
            'SaluteLiarB_options',
            'DoneCheckA_text',
            'DoneCheckC_text',
            'DoneCheckB_options',
            'DoneCheckD_options',
            'DoneCheck2_options',
            'DoneCheck2during_options',
            'AllDone3a_options',
            'AllDone3b_options',
        ]
    )
    require(
        changed_display_keys == expected_display_keys,
        f'基底到候选显示变化集合异常：{changed_display_keys}',
    )

    end = snapshot_anchors(ptr, use_ptr)
    (output / 'anchors-end.json').write_text(
        json.dumps(end, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    require(start == end, '原生验证期间 HEAD 或 live 指针已变化')
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--formal', type=Path, default=None)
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

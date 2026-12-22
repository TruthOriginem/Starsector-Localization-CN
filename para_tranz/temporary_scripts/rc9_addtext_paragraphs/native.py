"""Native full-table readback and targeted positive/negative controls."""

from __future__ import annotations

import argparse
import base64
import os
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    diff_sites,
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import DEFAULT_STOCK, HELD_SPECS, approvals, require


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _unescape_addtext_literal(raw_literal: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(raw_literal):
        ch = raw_literal[i]
        if ch == '\\' and i + 1 < len(raw_literal):
            nxt = raw_literal[i + 1]
            out.append('\n' if nxt == 'n' else nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def write_addtext_tsv(path: Path) -> int:
    """Serialize all 63 changed AddText commands as base64 TSV."""
    from .guards import ADD_TEXT_LINE

    lines: list[str] = []
    for entry in approvals():
        for idx, (s_line, z_line) in enumerate(
            zip(
                entry.source.splitlines(),
                entry.translation.splitlines(),
                strict=True,
            )
        ):
            if s_line == z_line:
                continue
            m = ADD_TEXT_LINE.fullmatch(z_line)
            require(m is not None, f'{entry.key}: 非 AddText 差异行：{z_line!r}')
            assert m is not None
            decoded = _unescape_addtext_literal(m['label'])
            lines.append(
                '\t'.join(
                    (
                        _b64(f'{entry.rule_id}#{idx}'),
                        _b64(s_line),
                        _b64(z_line),
                        _b64(decoded),
                    )
                )
            )
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return len(lines)


def write_rules_spec_tsv(path: Path) -> None:
    """Write the 51 approved + 3 held rule specs for VerifyAddTextParagraphsNative."""
    rows: list[str] = []
    for entry in approvals():
        diff_count = sum(
            1
            for s_line, z_line in zip(
                entry.source.splitlines(),
                entry.translation.splitlines(),
                strict=True,
            )
            if s_line != z_line
        )
        rows.append(f'{entry.rule_id}\tfalse\t{diff_count}')
    for held in HELD_SPECS:
        rows.append(f'{held.rule_id}\ttrue\t0')
    path.write_text('\n'.join(rows) + '\n', encoding='utf-8')


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    formal: Path,
    output: Path,
) -> Path:
    """Compile and execute readback, AddText command checks, and runtime probes."""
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

    base_csv = base / 'overlay' / RULES
    cand_csv = candidate / 'overlay' / RULES
    require(base_csv.is_file() and cand_csv.is_file(), '缺少基底或候选 rules.csv')

    batch = approvals()
    expected_sites = {(entry.rule_id, 'script') for entry in batch}
    stock_table = rule_rows(read_rules_file(stock))
    base_table = rule_rows(read_rules_file(base_csv))
    cand_table = rule_rows(read_rules_file(cand_csv))

    base_cand_sites = diff_sites(base_table, cand_table)
    require(
        len(base_cand_sites) == len(batch) and set(base_cand_sites) == expected_sites,
        f'基底到候选仅允许修改 {len(batch)} 个目标脚本，实际：{len(base_cand_sites)}',
    )
    stock_base_sites = diff_sites(stock_table, base_table)
    stock_cand_sites = diff_sites(stock_table, cand_table)

    output.mkdir(parents=True)
    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyAddTextParagraphsNative.java'),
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
    write_sites_tsv(output / 'base-cand-sites.tsv', base_cand_sites)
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

    add_tsv = output / 'addtext-commands.tsv'
    cmd_count = write_addtext_tsv(add_tsv)
    require(cmd_count == 63, f'预期 63 条 AddText 差异命令，实际 {cmd_count}')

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
            len(batch),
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

    rules_spec_tsv = output / 'rules-spec.tsv'
    write_rules_spec_tsv(rules_spec_tsv)
    probe_scratch = output / 'scratch-probe'
    probe_scratch.mkdir()
    run(
        'native-probe',
        [
            *java_prefix,
            'VerifyAddTextParagraphsNative',
            stock,
            base_csv,
            cand_csv,
            rules_spec_tsv,
            add_tsv,
            probe_scratch,
        ],
        marker='PASS VerifyAddTextParagraphsNative: rules=51(+3 held), addText=63',
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', type=Path, default=DEFAULT_STOCK)
    parser.add_argument('--formal', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        out = run_native_probe(
            base=args.base,
            candidate=args.candidate,
            stock=args.stock,
            formal=args.formal,
            output=args.output,
        )
    except (OSError, ValueError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()

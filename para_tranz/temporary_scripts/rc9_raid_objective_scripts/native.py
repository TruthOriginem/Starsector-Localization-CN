"""Native RC9 readback, AST parity, and AddRaidObjective/SetStoryOption probes."""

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

from .guards import APPROVED_INDICES, load_manifest, require
from .replay import resolve_stock_rules, write_probe_tsv


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    output: Path,
    formal: Path | None = None,
) -> Path:
    """Compile and run RC9 readback, AST parity, and AddRaidObjective native probes."""
    base = base.resolve()
    candidate = candidate.resolve()
    stock_rules = resolve_stock_rules(stock)
    output = output.resolve()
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

    core = stock_rules.parents[2]
    require(stock_rules == core / RULES, f'须指定 RC9 原版 {RULES}')
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到游戏 JRE：{java}')

    formal_root = formal if formal is not None else Path(start['formal']).resolve()
    reviewed = (
        formal_root / 'reviewed' if (formal_root / 'reviewed').is_dir() else formal_root
    )
    if all((reviewed / name).is_file() for name in REVIEWED_JARS):
        jars = [reviewed / name for name in REVIEWED_JARS]
        jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
        reviewed_obf: Path | None = reviewed / 'starfarer_obf.jar'
    else:
        jars = sorted(core.glob('*.jar'))
        require(bool(jars), f'找不到游戏核心 Jar：{core}')
        reviewed_obf = None

    base_overlay = base / 'overlay'
    cand_overlay = candidate / 'overlay'
    base_files = _files_in(base_overlay)
    cand_files = _files_in(cand_overlay)
    require(set(base_files) == set(cand_files), '叠加层文件集合发生变化')
    for rel, b_file in base_files.items():
        if rel != RULES:
            require(
                b_file.read_bytes() == cand_files[rel].read_bytes(),
                f'非目标叠加文件发生变更：{rel}',
            )

    base_rules = base_overlay / RULES
    cand_rules = cand_overlay / RULES
    require(base_rules.is_file() and cand_rules.is_file(), f'缺少基底或候选 {RULES}')

    mf = load_manifest()
    stock_rows, base_rows, cand_rows = (
        rule_rows(read_rules_file(path))
        for path in (stock_rules, base_rules, cand_rules)
    )
    for h in mf.held:
        require(
            cand_rows[h.rule_id]['script'] == stock_rows[h.rule_id]['script'],
            f'留审规则 {h.rule_id}$script 发生非预期修改',
        )

    stock_base = diff_sites(stock_rows, base_rows)
    base_cand = diff_sites(base_rows, cand_rows)
    stock_cand = diff_sites(stock_rows, cand_rows)
    expected_new = {(a.rule_id, 'script') for a in mf.approved}
    require(
        set(base_cand) == expected_new
        and not (set(stock_base) & expected_new)
        and set(stock_cand) == set(stock_base) | expected_new,
        f'三端差异不等于基底加清单规定的 {len(APPROVED_INDICES)} 项脚本位点',
    )

    output.mkdir(parents=True)
    (output / 'anchors-start.json').write_text(
        json.dumps(start, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyRaidObjectiveScriptsNative.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]
    cp = os.pathsep.join(map(str, jars))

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
            f'{name} 失败，请检查 {output / f"{name}.log"}',
        )
        return proc.stdout

    run(
        'compile',
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            cp,
            '-d',
            classes,
            *sources,
        ],
    )
    run_cp = os.pathsep.join([str(classes), cp])
    log4j = scripts / 'rc9_kanta_options/log4j.properties'
    prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        f'-Dlog4j.configuration={log4j.as_uri()}',
        '-cp',
        run_cp,
    ]

    for name, first, second, sites in (
        ('stock-base', stock_rules, base_rules, stock_base),
        ('base-candidate', base_rules, cand_rules, base_cand),
        ('stock-candidate', stock_rules, cand_rules, stock_cand),
    ):
        sites_tsv = output / f'{name}-sites.tsv'
        write_sites_tsv(sites_tsv, sites)
        cmd: list[object] = [
            *prefix,
            'VerifyRc9DisplayBodyReadback',
            first,
            second,
            sites_tsv,
        ]
        if reviewed_obf is not None:
            cmd.extend([reviewed_obf, output / f'scratch-{name}'])
        kind = 'text' if all(field == 'text' for _, field in sites) else 'display field'
        run(name, cmd, f'exactly {len(sites)} {kind} changes.')

    manifest_tsv = output / 'raid-objective-scripts.b64.tsv'
    write_probe_tsv(manifest_tsv, mf)
    run(
        'raid-objective-native',
        [
            *prefix,
            'VerifyRaidObjectiveScriptsNative',
            stock_rules,
            base_rules,
            cand_rules,
            manifest_tsv,
            output / 'scratch-native',
        ],
        'PASS VerifyRaidObjectiveScriptsNative: total=10627, approved=14, held=5',
    )

    end = snapshot_anchors(ptr, use_ptr)
    (output / 'anchors-end.json').write_text(
        json.dumps(end, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    require(end == start, '原生验证期间 live 指针变化')
    print(
        f'原生回读（stock->base={len(stock_base)}, base->cand={len(base_cand)}, '
        f'stock->cand={len(stock_cand)}）、AST 对等与 AddRaidObjective/SetStoryOption '
        '正负控（14 核准 + 5 留审）'
        f'及 {len(base_files) - 1} 个非目标文件校验通过；起止指针一致'
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--formal', type=Path, default=None)
    args = parser.parse_args()
    run_native_probe(
        base=args.base,
        candidate=args.candidate,
        stock=args.stock,
        output=args.output,
        formal=args.formal,
    )


if __name__ == '__main__':
    main()

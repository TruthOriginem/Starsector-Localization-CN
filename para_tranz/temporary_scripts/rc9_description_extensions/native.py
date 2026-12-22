"""Native readback and consumer probes for the 15 descriptions.csv extensions."""

from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import normalize
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    snapshot_anchors,
)

from .guards import (
    DESCRIPTIONS,
    SPECS,
    DescId,
    description_rows,
    read_descriptions_file,
    require,
)


def _diff_sites(
    before: dict[DescId, dict[str, str]],
    after: dict[DescId, dict[str, str]],
) -> list[tuple[str, str, str]]:
    require(before.keys() == after.keys(), f'{DESCRIPTIONS}: 行键集合不一致')
    diffs: list[tuple[str, str, str]] = []
    for key_id, b_row in before.items():
        a_row = after[key_id]
        require(b_row.keys() == a_row.keys(), f'{key_id}: 列集合不一致')
        for field, b_val in b_row.items():
            if normalize(b_val) != normalize(a_row[field]):
                diffs.append((key_id[0], key_id[1], field))
    return sorted(diffs)


def _write_sites_tsv(path: Path, sites: Sequence[tuple[str, str, str]]) -> None:
    path.write_text(
        ''.join(
            f'{row_id}\t{row_type}\t{field}\n' for row_id, row_type, field in sites
        ),
        encoding='utf-8',
    )


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    output: Path,
    formal: Path | None = None,
) -> Path:
    """Compile and run isolated SpecStore readback and consumer probes."""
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
    require(
        stock == core / DESCRIPTIONS and stock.is_file(),
        f'须指定 RC9 原版 {DESCRIPTIONS}',
    )
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到游戏 JRE：{java}')

    if formal is not None:
        reviewed = formal / 'reviewed'
        require(reviewed.is_dir(), f'找不到 formal/reviewed 目录：{reviewed}')
        jars = [reviewed / name for name in REVIEWED_JARS]
        require(all(jar.is_file() for jar in jars), '缺少 formal/reviewed 审计 Jar')
        jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
    else:
        jars = sorted(core.glob('*.jar'))
        require(bool(jars), f'找不到游戏核心 Jar：{core}')
    cp = os.pathsep.join(map(str, jars))

    base_csv = base / 'overlay' / DESCRIPTIONS
    cand_csv = candidate / 'overlay' / DESCRIPTIONS
    require(
        base_csv.is_file() and cand_csv.is_file(), '缺少基底或候选 descriptions.csv'
    )

    stock_table = description_rows(read_descriptions_file(stock, strict_utf8=True))
    base_table = description_rows(read_descriptions_file(base_csv, strict_utf8=True))
    cand_table = description_rows(read_descriptions_file(cand_csv, strict_utf8=True))

    expected_sites = sorted(
        (spec.target_id, spec.target_type, spec.field) for spec in SPECS
    )
    base_cand_sites = _diff_sites(base_table, cand_table)
    require(
        len(base_cand_sites) == len(SPECS) and base_cand_sites == expected_sites,
        f'基底到候选仅允许修改 15 个目标字段，实际：{len(base_cand_sites)} 个',
    )
    stock_base_sites = _diff_sites(stock_table, base_table)
    stock_cand_sites = _diff_sites(stock_table, cand_table)

    output.mkdir(parents=True)
    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    java_src = Path(__file__).with_name('VerifyDescriptionExtensionsNative.java')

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
            java_src,
        ],
    )

    stock_base_tsv = output / 'stock-base-sites.tsv'
    base_cand_tsv = output / 'base-cand-sites.tsv'
    stock_cand_tsv = output / 'stock-cand-sites.tsv'
    _write_sites_tsv(stock_base_tsv, stock_base_sites)
    _write_sites_tsv(base_cand_tsv, base_cand_sites)
    _write_sites_tsv(stock_cand_tsv, stock_cand_sites)

    log4j = scripts / 'rc9_kanta_options/log4j.properties'
    empty_mods = output / 'empty-mods'
    empty_mods.mkdir()
    probe_scratch = output / 'scratch-probe'
    probe_scratch.mkdir()
    run(
        'native-probe',
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            f'-Dcom.fs.starfarer.settings.paths.mods={empty_mods}',
            f'-Djava.library.path={core / "native" / "windows"}',
            '-Dlog4j.configuration=' + log4j.as_uri(),
            '-cp',
            f'{classes}{os.pathsep}{cp}',
            'VerifyDescriptionExtensionsNative',
            stock,
            base_csv,
            cand_csv,
            stock_base_tsv,
            base_cand_tsv,
            stock_cand_tsv,
            probe_scratch,
        ],
        marker=(
            'PASS VerifyDescriptionExtensionsNative: '
            f'descriptions=772; base->cand={len(SPECS)}; '
            f'stock->cand={len(stock_cand_sites)}.'
        ),
    )

    end = snapshot_anchors(ptr, use_ptr)
    require(start == end, '原生验证期间 HEAD 或指针已变化')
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

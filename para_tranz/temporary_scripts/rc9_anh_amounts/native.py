"""Run the formal-Jar amount matcher and full native CSV readback in TEMP."""

from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    diff_sites,
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import IDS, ITEMS, require


def run(base: Path, candidate: Path, stock: Path, formal: Path, output: Path) -> Path:
    base, candidate, stock, formal, output = (
        p.resolve() for p in (base, candidate, stock, formal, output)
    )
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '原生输出必须是 TEMP 内新目录',
    )
    core = stock.parents[2]
    require(
        not any(
            output.is_relative_to(p)
            for p in (
                base,
                candidate,
                core,
                formal,
                Path(__file__).resolve().parents[3],
            )
        ),
        '原生输出不能位于输入或仓库内',
    )
    require(stock == core / RULES and stock.is_file(), '无效 stock 路径')
    reviewed = formal / 'reviewed'
    jars = [reviewed / n for n in REVIEWED_JARS]
    require(all(p.is_file() for p in jars), '正式 reviewed Jar 不完整')
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), '游戏 JRE 不存在')
    jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
    cp = os.pathsep.join(map(str, jars))
    before, after = base / 'overlay' / RULES, candidate / 'overlay' / RULES
    a, b, c = (rule_rows(read_rules_file(p)) for p in (stock, before, after))
    sc, bc, ac = diff_sites(a, b), diff_sites(b, c), diff_sites(a, c)
    require(bc == [(rid, 'text') for rid in IDS], f'目标差量错误: {bc}')
    for rid, item in zip(IDS, ITEMS, strict=True):
        require(
            a[rid]['text'] == b[rid]['text'] == item['source']
            and c[rid]['text'] == item['translation']
            and a[rid]['script']
            == b[rid]['script']
            == c[rid]['script']
            == item['stock']['script'],
            f'{rid}: 原生探针输入不匹配',
        )
    output.mkdir(parents=True)
    classes = output / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]

    def call(name, args, marker):
        proc = subprocess.run(
            [str(x) for x in args],
            cwd=output,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
        )
        (output / (name + '.log')).write_text(proc.stdout, encoding='utf-8')
        require(
            proc.returncode == 0 and marker in proc.stdout,
            f'{name} 失败: {output / (name + ".log")}',
        )

    call(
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
            scripts / 'VerifyAddTextSmall.java',
            scripts / 'VerifyRc9DisplayBodyReadback.java',
            Path(__file__).with_name('AnhHighlightProbe.java'),
        ],
        '',
    )
    prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        f'-Djava.library.path={core / "native/windows"}',
        '-Dlog4j.configuration='
        + (scripts / 'rc9_kanta_options/log4j.properties').as_uri(),
        '-cp',
        str(classes) + os.pathsep + cp,
    ]
    for name, left, right, sites in [
        ('stock-base', stock, before, sc),
        ('base-candidate', before, after, bc),
        ('stock-candidate', stock, after, ac),
    ]:
        tsv = output / (name + '.tsv')
        write_sites_tsv(tsv, sites)
        scratch = output / ('scratch-' + name)
        scratch.mkdir()
        kind = 'text' if all(field == 'text' for _, field in sites) else 'display field'
        call(
            name,
            [
                *prefix,
                'VerifyRc9DisplayBodyReadback',
                left,
                right,
                tsv,
                reviewed / 'starfarer_obf.jar',
                scratch,
            ],
            'PASS RC9 patched merger readback: 10627 rule IDs; '
            f'exactly {len(sites)} {kind} changes.',
        )
    for rid, item in zip(IDS, ITEMS, strict=True):
        for suffix, table in [('en', a), ('zh', c)]:
            (output / f'{item["index"]}-{suffix}.txt').write_text(
                table[rid]['text'], encoding='utf-8', newline=''
            )
    call(
        'amount-probe', [*prefix, 'AnhHighlightProbe', reviewed], 'ALL_CONTROLS_PASSED'
    )
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'candidate', 'stock', 'formal', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    print(run(a.base, a.candidate, a.stock, a.formal, a.output))


if __name__ == '__main__':
    main()

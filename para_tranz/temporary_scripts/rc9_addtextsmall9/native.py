"""Run native readback, VerifyAddTextSmall, and batch3 script probe."""

import argparse
import base64
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    diff_sites,
    snapshot_anchors,
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import HELD_RULE_ID, approvals

ADD_TEXT_SMALL_RE = re.compile(r'^\s*AddTextSmall\s+"((?:[^"\\]|\\.)*)"(?:\s+\S+)?\s*$')


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _write_addtextsmall_tsv(path: Path) -> int:
    lines: list[str] = []
    for entry in approvals():
        src_lines = entry.source.splitlines()
        zh_lines = entry.translation.splitlines()
        if len(src_lines) != len(zh_lines):
            raise ReviewRequired(f'{entry.key}：行数不匹配')
        for idx, (s_line, z_line) in enumerate(zip(src_lines, zh_lines, strict=True)):
            if s_line == z_line:
                continue
            m = ADD_TEXT_SMALL_RE.match(z_line)
            if not m:
                raise ReviewRequired(f'{entry.key}：非 AddTextSmall 差异行：{z_line!r}')
            decoded = m.group(1).replace(r'\n', '\n').replace(r'\"', '"')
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


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument('--base', required=True, type=Path)
    p.add_argument('--candidate', required=True, type=Path)
    p.add_argument('--stock', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    temp = Path(tempfile.gettempdir()).resolve()
    out = args.output.resolve()
    if not out.is_relative_to(temp) or out.exists():
        raise ReviewRequired('原生验证输出必须是新的 TEMP 目录')
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = snapshot_anchors(ptr, use_ptr)
    if Path(start['data']).resolve() != args.base.resolve():
        raise ReviewRequired('基底与当前 DATA 指针不一致')
    formal = Path(start['formal']) / 'reviewed'
    core = args.stock.resolve().parents[2]
    java = core.parent / 'jre/bin/java.exe'
    jars = [formal / name for name in REVIEWED_JARS]
    jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]
    out.mkdir(parents=True)
    (out / 'anchors-start.json').write_text(
        json.dumps(start, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    classes = out / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyScript9Batch3Native.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]
    cp = os.pathsep.join(map(str, jars))

    def run(name, cmd, marker=None):
        proc = subprocess.run(
            [str(x) for x in cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
        )
        (out / (name + '.log')).write_text(proc.stdout, encoding='utf-8')
        if proc.returncode or (marker and marker not in proc.stdout):
            raise ReviewRequired(f'{name} 失败，请检查 {out / (name + ".log")}')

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
    cp = os.pathsep.join([str(classes), cp])
    log4j = scripts / 'rc9_kanta_options/log4j.properties'
    prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        '-Dlog4j.configuration=' + log4j.as_uri(),
        '-cp',
        cp,
    ]
    add_tsv = out / 'addtextsmall-batch3.tsv'
    cmd_count = _write_addtextsmall_tsv(add_tsv)
    if cmd_count != 9:
        raise ReviewRequired(f'预期 9 条 AddTextSmall 命令，实际 {cmd_count}')
    run(
        'verify-add-text-small',
        [*prefix, 'VerifyAddTextSmall', add_tsv],
        f'Verified actual RC9 parser + literal display commands: {cmd_count} commands',
    )

    base_overlay = args.base / 'overlay'
    cand_overlay = args.candidate / 'overlay'
    base_files = {
        p.relative_to(base_overlay).as_posix(): p
        for p in base_overlay.rglob('*')
        if p.is_file()
    }
    cand_files = {
        p.relative_to(cand_overlay).as_posix(): p
        for p in cand_overlay.rglob('*')
        if p.is_file()
    }
    if set(base_files) != set(cand_files):
        raise ReviewRequired('叠加层文件集合发生变化')
    for rel, b_file in base_files.items():
        if rel != RULES and b_file.read_bytes() != cand_files[rel].read_bytes():
            raise ReviewRequired(f'非目标叠加文件发生变更：{rel}')
    base = base_overlay / RULES
    candidate = cand_overlay / RULES
    stock_rows, base_rows, candidate_rows = (
        rule_rows(read_rules_file(path)) for path in (args.stock, base, candidate)
    )
    if candidate_rows[HELD_RULE_ID]['script'] != stock_rows[HELD_RULE_ID]['script']:
        raise ReviewRequired(f'留审规则 {HELD_RULE_ID}$script 发生非预期修改')
    stock_base = diff_sites(stock_rows, base_rows)
    base_candidate = diff_sites(base_rows, candidate_rows)
    stock_candidate = diff_sites(stock_rows, candidate_rows)
    expected_new = {(entry.rule_id, 'script') for entry in approvals()}
    if (
        set(base_candidate) != expected_new
        or set(stock_base) & expected_new
        or set(stock_candidate) != set(stock_base) | expected_new
    ):
        raise ReviewRequired('三端差异不等于基底加清单规定的 AddTextSmall 脚本位点')
    for name, first, second, sites in [
        ('stock-base', args.stock, base, stock_base),
        ('base-candidate', base, candidate, base_candidate),
        ('stock-candidate', args.stock, candidate, stock_candidate),
    ]:
        path = out / (name + '-sites.tsv')
        write_sites_tsv(path, sites)
        run(
            name,
            [
                *prefix,
                'VerifyRc9DisplayBodyReadback',
                first,
                second,
                path,
                formal / 'starfarer_obf.jar',
                out / ('scratch-' + name),
            ],
            f'exactly {len(sites)} display field changes.',
        )
    run(
        'script9',
        [
            *prefix,
            'VerifyScript9Batch3Native',
            args.stock,
            base,
            candidate,
            out / 'scratch-script9',
        ],
        'rules=9(+1 held), addTextSmall=9',
    )
    end = snapshot_anchors(ptr, use_ptr)
    (out / 'anchors-end.json').write_text(
        json.dumps(end, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    if end != start:
        raise ReviewRequired('原生验证期间 live 指针变化')
    print(
        f'原生回读（stock->base={len(stock_base)}, base->cand={len(base_candidate)}, '
        f'stock->cand={len(stock_candidate)}）、AddTextSmall（{cmd_count}）、'
        f'AST、执行轨迹与 {len(base_files) - 1} 个非目标文件校验通过；起止指针一致'
    )


if __name__ == '__main__':
    main()

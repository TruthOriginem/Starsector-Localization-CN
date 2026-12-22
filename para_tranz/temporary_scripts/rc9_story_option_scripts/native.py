"""Native RC9 readback, AST signature, SetStoryOption execution and dispatch probes."""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import tempfile
from collections.abc import Sequence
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

from .guards import load_manifest, parse_set_story_option_line


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _resolve_stock_rules(stock_path: Path) -> Path:
    resolved = stock_path.resolve()
    if resolved.is_dir():
        resolved = resolved / RULES
    if not resolved.is_file():
        raise ReviewRequired(f'找不到 RC9 原版规则文件：{resolved}')
    return resolved


def _extract_diff_log_texts(
    source: str, translation: str, *, context: str
) -> tuple[str, str]:
    diffs = [
        (s_line, z_line)
        for s_line, z_line in zip(
            source.splitlines(), translation.splitlines(), strict=True
        )
        if s_line != z_line
    ]
    if len(diffs) != 1:
        raise ReviewRequired(f'{context}：预期恰好 1 行 SetStoryOption 差异')
    src_call = parse_set_story_option_line(diffs[0][0], context=f'{context}[en]')
    zh_call = parse_set_story_option_line(diffs[0][1], context=f'{context}[zh]')
    return src_call.log_text, zh_call.log_text


def write_manifest_tsv(path: Path) -> int:
    """Serialize all 42 B4 rules (39 approved + 3 held) as base64 TSV for Java probe."""
    manifest = load_manifest()
    lines: list[str] = []
    for item in manifest.approved:
        en_log, zh_log = _extract_diff_log_texts(
            item.source, item.translation, context=item.key
        )
        cols = (
            item.rule_id,
            'false',
            item.option_id,
            item.option_owner_id,
            str(item.num_points),
            item.bonus_xp_id,
            item.sound_id,
            en_log,
            zh_log,
            ','.join(item.variables),
        )
        lines.append('\t'.join(_b64(col) for col in cols))
    for held in manifest.held:
        en_log, zh_log = _extract_diff_log_texts(
            held.source, held.rc8_translation, context=held.key
        )
        cols = (
            held.rule_id,
            'true',
            held.option_id,
            held.option_owner_id,
            str(held.num_points),
            held.bonus_xp_id,
            held.sound_id,
            en_log,
            zh_log,
            ','.join(held.variables),
        )
        lines.append('\t'.join(_b64(col) for col in cols))
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return len(lines)


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock: Path,
    output: Path,
    formal_dir: Path | None = None,
) -> None:
    """Compile and run RC9 readback, SetStoryOption execution and dispatch probes."""
    temp = Path(tempfile.gettempdir()).resolve()
    out = output.resolve()
    if out == temp or not out.is_relative_to(temp) or out.exists():
        raise ReviewRequired('原生验证输出必须是新的 TEMP 目录')

    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = snapshot_anchors(ptr, use_ptr)

    formal_root = (
        formal_dir.resolve()
        if formal_dir is not None
        else Path(start['formal']).resolve()
    )
    if formal_dir is not None and Path(start['formal']).resolve() != formal_root:
        raise ReviewRequired('formal 与当前指针不一致')
    formal = (
        formal_root / 'reviewed' if (formal_root / 'reviewed').is_dir() else formal_root
    )
    stock_rules_path = _resolve_stock_rules(stock)
    core = stock_rules_path.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    jars = [formal / name for name in REVIEWED_JARS]
    jars += [p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS]

    out.mkdir(parents=True)
    (out / 'anchors-start.json').write_text(
        json.dumps(start, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    classes = out / 'classes'
    classes.mkdir()
    scripts = Path(__file__).resolve().parents[1]
    sources = [
        Path(__file__).with_name('VerifyStoryOptionScriptsNative.java'),
        scripts / 'VerifyRc9DisplayBodyReadback.java',
        scripts / 'VerifyAddTextSmall.java',
    ]
    cp = os.pathsep.join(map(str, jars))

    def run(name: str, cmd: Sequence[object], marker: str | None = None) -> None:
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

    manifest = load_manifest()
    base_overlay = base / 'overlay'
    cand_overlay = candidate / 'overlay'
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

    base_rules = base_overlay / RULES
    cand_rules = cand_overlay / RULES
    stock_rows, base_rows, candidate_rows = (
        rule_rows(read_rules_file(path))
        for path in (stock_rules_path, base_rules, cand_rules)
    )
    for held in manifest.held:
        if candidate_rows[held.rule_id]['script'] != stock_rows[held.rule_id]['script']:
            raise ReviewRequired(f'留审规则 {held.rule_id}$script 发生非预期修改')

    stock_base = diff_sites(stock_rows, base_rows)
    base_candidate = diff_sites(base_rows, candidate_rows)
    stock_candidate = diff_sites(stock_rows, candidate_rows)
    expected_new = {(item.rule_id, 'script') for item in manifest.approved}
    if (
        set(base_candidate) != expected_new
        or set(stock_base) & expected_new
        or set(stock_candidate) != set(stock_base) | expected_new
    ):
        raise ReviewRequired(
            '三端差异不等于基底加清单规定的 39 处 SetStoryOption 脚本位点'
        )

    for name, first, second, sites in [
        ('stock-base', stock_rules_path, base_rules, stock_base),
        ('base-candidate', base_rules, cand_rules, base_candidate),
        ('stock-candidate', stock_rules_path, cand_rules, stock_candidate),
    ]:
        tsv_path = out / (name + '-sites.tsv')
        write_sites_tsv(tsv_path, sites)
        run(
            name,
            [
                *prefix,
                'VerifyRc9DisplayBodyReadback',
                first,
                second,
                tsv_path,
                formal / 'starfarer_obf.jar',
                out / ('scratch-' + name),
            ],
            f'exactly {len(sites)} display field changes.',
        )

    manifest_tsv = out / 'story-option-manifest.tsv'
    total_rows = write_manifest_tsv(manifest_tsv)
    if total_rows != 42:
        raise ReviewRequired(f'预期写入 42 条探测清单，实际 {total_rows}')

    run(
        'story-option-native',
        [
            *prefix,
            'VerifyStoryOptionScriptsNative',
            stock_rules_path,
            base_rules,
            cand_rules,
            manifest_tsv,
            out / 'scratch-story-option-native',
        ],
        'PASS VerifyStoryOptionScriptsNative: approved=39(+3 held)',
    )

    end = snapshot_anchors(ptr, use_ptr)
    (out / 'anchors-end.json').write_text(
        json.dumps(end, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    if Path(end['formal']).resolve() != formal_root:
        raise ReviewRequired('原生验证期间 formal 指针发生变化')
    print(
        f'原生回读（stock->base={len(stock_base)}, '
        f'base->cand={len(base_candidate)}, '
        f'stock->cand={len(stock_candidate)}）、'
        'SetStoryOption 42 规则（39 写入 + 3 留审）、'
        'AST、脚本执行、选项关联与派发正负控及 '
        f'{len(base_files) - 1} 个非目标文件校验通过；formal 指针一致'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--base', required=True, type=Path, help='隔离基线 candidate 目录'
    )
    parser.add_argument(
        '--candidate', required=True, type=Path, help='本批重放产出 candidate 目录'
    )
    parser.add_argument(
        '--stock',
        required=True,
        type=Path,
        help='RC9 原版 starsector-core 或 data/campaign/rules.csv',
    )
    parser.add_argument(
        '--formal',
        type=Path,
        default=None,
        help='可选：formal Jar 目录（默认读取当前指针）',
    )
    parser.add_argument('--output', required=True, type=Path, help='新的 TEMP 验证目录')
    args = parser.parse_args()
    run_native_probe(
        base=args.base,
        candidate=args.candidate,
        stock=args.stock,
        output=args.output,
        formal_dir=args.formal,
    )


if __name__ == '__main__':
    main()

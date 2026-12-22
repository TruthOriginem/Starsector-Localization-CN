"""Replay 11 reviewed Tseen Ke lines and the gated Daud option in isolation."""

import argparse
import json
import re
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import HERE, write_json
from .rule_body_firebest50 import files_in, option_ids
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, read_ledger
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    VARIABLE,
    check_options,
    check_rule_text,
    rule_text_alternatives,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    apply_batch,
    read_rules_file,
    rule_rows,
)

WITNESS = HERE / 'rule_tseen_ke_daud_witness_rc9.json'
PREFIX = 'TseenKeAskDaud'
ACTION = 'tseenKe_askDaud'
HOLD = PREFIX + 'OpE2'
REF = re.compile(
    r'\b(?:tseenKe_askDaud\w*|TseenKeAskDaudOpts|\$?heg_ga_officer)\b', re.I
)
BUCKETS = {
    'PopulateOptions': 371,
    'DialogOptionSelected': 6546,
    PREFIX + 'Opts': 6,
    'FireAllIntercept': 1,
}
TARGETS = {
    (PREFIX, 'options'),
    *(
        (PREFIX + s, 'text')
        for s in (
            '2',
            'OptF',
            'SelA',
            'SelB',
            'SelC',
            'OpA',
            'OpB',
            'OpC2',
            'OpD',
            'OpE',
            'OpF',
        )
    ),
}
PREWRITTEN = {
    *((PREFIX + s, 'options') for s in ('OptA', 'OptB', 'OptC', 'OptD', 'OpC')),
    (PREFIX + 'OptD', 'text'),
    (PREFIX + 'OpC', 'text'),
}
JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)


class Witness(TypedDict):
    stock: Rows
    base: Rows
    old: Rows
    donor: Rows
    approved: list[tuple[str, str, str, str]]


def closure(rows: Rows) -> Rows:
    return {
        rid: row
        for rid, row in rows.items()
        if rid.startswith(PREFIX)
        or any(REF.search(row[k]) for k in ('conditions', 'script', 'options'))
    }


def dispatch_shape(rows: Rows) -> dict[str, list[tuple[str, str, set[str]]]]:
    return {
        trigger: [
            (rid, row['conditions'], option_ids(row['options']))
            for rid, row in rows.items()
            if row['trigger'] == trigger
        ]
        for trigger in BUCKETS
    }


def approve(
    w: Witness, stock: Rows, base: Rows, old: Rows, donor: Rows
) -> list[tuple[str, Approval]]:
    require(len(stock) == 10627 and list(stock) == list(base), '规则 ID 或顺序漂移')
    shape = dispatch_shape(stock)
    require(
        {name: len(bucket) for name, bucket in shape.items()} == BUCKETS
        and shape == dispatch_shape(base),
        '有序匹配桶、谓词或选项 ID 漂移',
    )
    for name, rows, diff in [
        ('stock', stock, {}),
        ('base', base, w['base']),
        ('old', old, w['old']),
        ('donor', donor, w['donor']),
    ]:
        expected = {rid: row | diff.get(rid, {}) for rid, row in w['stock'].items()}
        actual = closure(rows)
        require(
            list(actual) == list(expected) and actual == expected,
            f'{name}: 同族完整字段或全表路由引用漂移',
        )
    require(
        not any(
            HOLD.lower() in (r['options'] + '\n' + r['script']).lower()
            or (ACTION + 'OpE2').lower() in (r['options'] + '\n' + r['script']).lower()
            for r in stock.values()
        ),
        '保留项出现入口，应重新审核',
    )
    require(
        len(w['approved']) == 12
        and {(i, f) for i, f, _, _ in w['approved']} == TARGETS,
        '固定批准集不符',
    )
    approvals = []
    for rid, field, src, dst in w['approved']:
        s, b, o, d = (rows[rid] for rows in (stock, base, old, donor))
        require(
            s[field] == b[field] == o[field] == src and d[field] == dst and src != dst,
            f'{rid}: 同源原文、基底或旧译漂移',
        )
        require(
            s == b and all(o[k] == d[k] for k in s if k != field),
            f'{rid}: 旧译污染非显示列或基底已写入',
        )
        for k in s:
            if k != field:
                legacy = (
                    s[k].replace('\n$player.metDaud\n', '\n#$player.metDaud\n')
                    if rid == PREFIX and k == 'conditions'
                    else s[k]
                )
                require(o[k] == legacy, f'{rid}: 非目标字段跨版变化不在白名单')
        if field == 'options':
            require(
                s['conditions'] == '$id == heg_ga_officer\n$player.metDaud\n!$saidDaud'
                and not s['script']
                and not check_options(src, dst)
                and option_ids(src) == option_ids(dst) == {ACTION},
                '入口门槛或选项形状漂移',
            )
        else:
            require(
                not check_rule_text(src, dst)
                and not VARIABLE.search(src + dst)
                and len(rule_text_alternatives(src)) == 1
                and src.count('\n') == dst.count('\n'),
                f'{rid}: 正文标记或段落漂移',
            )
        approvals.append((field, Approval(rule_key(rid, field)[2], rid, src, dst)))
    return approvals


def native(
    core: Path, structured: Path, stock: Path, before: Path, after: Path, out: Path
) -> None:
    classes = out / 'classes'
    classes.mkdir()
    java = core.parent / 'jre/bin/java.exe'
    jars = [structured / jar for jar in JARS]
    require(
        java.is_file() and all(p.is_file() for p in jars),
        '缺 Windows 原版 JRE 或四个结构 Jar',
    )
    log4j = out / 'log4j.properties'
    log4j.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    sources = (
        'VerifyAddTextSmall.java',
        'VerifyDaudReadback.java',
        'VerifyDaudDispatch.java',
    )
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-d',
            str(classes),
            '-cp',
            str(core / '*'),
            *(str(HERE / f) for f in sources),
        ],
        cwd=out,
        check=True,
    )

    def run(name: str, cls: str, patched: bool, args: list[Path | str]) -> None:
        cp = ';'.join(str(p) for p in (classes, *(jars if patched else ()), core / '*'))
        with (out / f'{name}.log').open('w', encoding='utf-8', newline='\n') as log:
            subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={log4j.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    cp,
                    cls,
                    *map(str, args),
                ],
                check=True,
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

    run(
        'native-readback',
        'VerifyDaudReadback',
        True,
        [before, after, out / 'manifest.tsv', jars[0], out],
    )
    traces = []
    for label, path in [('stock', stock), ('baseline', before), ('overlay', after)]:
        isolated = out / f'dispatch-{label}'
        (isolated / RULES).parent.mkdir(parents=True)
        shutil.copyfile(path, isolated / RULES)
        trace = out / f'trace-{label}.json'
        run(
            f'native-dispatch-{label}',
            'VerifyDaudDispatch',
            label != 'stock',
            [isolated, label, out / 'expected.json', trace],
        )
        traces.append(json.loads(trace.read_text(encoding='utf-8')))
    require(
        len(traces[0]) == 15 and traces[0] == traces[1] == traces[2],
        '原生派发、选项或状态轨迹漂移',
    )


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and not any(out.is_relative_to(p) for p in (baseline, ROOT, core, structured)),
        '输出须为输入和仓库外全新 TEMP 子目录',
    )
    require(stock == core / RULES and stock.is_file(), '须指定原版核心的 rules.csv')
    w: Witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    tree = baseline / 'overlay'
    before = tree / RULES
    files = files_in(tree)
    raw_stock, raw = map(read_rules_file, (stock, before))
    s, b, o, d = map(
        rule_rows,
        (
            raw_stock,
            raw,
            read_rules_file(ROOT / 'original' / RULES),
            read_rules_file(ROOT / 'localization' / RULES),
        ),
    )
    approvals = approve(w, s, b, o, d)
    prior = read_ledger(baseline, files, {a.key for _, a in approvals})
    receipts = {(kind, path, key) for kind, path, key, _ in prior}
    require(
        {
            (rid, f)
            for rid in b
            if rid.startswith(PREFIX)
            for f in ('text', 'options', 'script')
            if rule_key(rid, f) in receipts
        }
        == PREWRITTEN,
        '同族原有回执集合漂移',
    )
    verify_rule_receipts(s, b, receipts)
    changes: list[Change] = []
    patched = raw
    fields = {a.key: (a.rule_id, f) for f, a in approvals}
    for f in ('text', 'options'):
        group = [a for field, a in approvals if field == f]
        patched, delta, already = apply_batch(patched, raw_stock, group, column=f)
        require(len(delta) == len(group) and not already, '并非全新精确写入')
        repeat, repeated, seen = apply_batch(patched, raw_stock, group, column=f)
        require(
            repeat == patched and not repeated and len(seen) == len(group),
            '二次拼接非幂等',
        )
        changes.extend(delta)
    merged = rule_rows(patched)
    verify_rule_receipts(s, merged, receipts | {rule_key(rid, f) for rid, f in TARGETS})
    require(
        {(rid, f) for rid in b for f in b[rid] if b[rid][f] != merged[rid][f]}
        == TARGETS,
        '实际字段差分与清单不符',
    )

    out.mkdir(exist_ok=False)
    to = out / 'overlay'
    shutil.copytree(tree, to)
    after = to / RULES
    after.write_bytes(patched.encode('utf-8', 'surrogateescape'))
    output_files = files_in(to)
    require(
        files.keys() == output_files.keys()
        and {k for k in files if files[k].read_bytes() != output_files[k].read_bytes()}
        == {RULES},
        '非规则数据变化',
    )
    (out / 'manifest.tsv').write_text(
        ''.join(f'{rid}\t{f}\n' for rid, f in fields.values()),
        encoding='utf-8',
        newline='\n',
    )
    write_json(
        out / 'expected.json',
        {
            label: {
                rid: {f: r[f] for f in ('text', 'options')}
                for rid, r in rows.items()
                if rid.startswith(PREFIX)
            }
            for label, rows in [('stock', s), ('baseline', b), ('overlay', merged)]
        },
    )
    native(core, structured, stock, before, after, out)
    delta_receipts = [[*rule_key(*fields[c.key]), 'verified_write'] for c in changes]
    write_json(
        out / 'changes.json',
        {
            'baseline': str(baseline),
            'stock': str(stock),
            'writes': [asdict(c) for c in changes],
        },
    )
    write_json(out / 'result.json', delta_receipts)
    write_json(out / 'verified-mapped.json', prior + delta_receipts)
    return len(changes), len(prior) + len(changes)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        p.add_argument('--' + name, required=True, type=Path)
    a = p.parse_args()
    try:
        count, total = replay(a.baseline, a.stock, a.structured_jars, a.output)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))
    print(
        f'PASS {total - count} + {count} = {total}; 673 identical files; '
        '15 equal native scenario traces'
    )


if __name__ == '__main__':
    main()

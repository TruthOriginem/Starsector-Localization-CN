"""Replay the 14 reviewed Bornanew buyer-planning bodies on RC9 Windows."""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from typing import TypedDict

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import HERE, write_json, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    ADD_TEXT_SMALL,
    bornanew_literal_text,
    check_rule_text,
    fire_all_option_layout,
)
from .rule_options_first_batch import RULES, Approval, read_rules_file, rule_rows

WITNESS = HERE / 'rule_bornanew_buyer_witness_rc9.json'
PREFIX = 'BFFImmBorn'
CLICK = 'DialogOptionSelected'
TOP = 'BFFImeetMenesBornanewOpts'
HUB = PREFIX + 'BuyerOptHub'
BUCKETS = {CLICK: 6546, TOP: 9, HUB: 13, 'FireAllIntercept': 1}
REF = re.compile(
    r'\b(?:bffi_mmBorn(?:Buyer\w*|Arroyo\w*|DoBuyer|OptsBack)'
    rf'|{TOP}|{HUB})\b',
    re.I,
)
IDS = {
    PREFIX + suffix
    for suffix in (
        'BuyerOpt3',
        'ArroyoA',
        'ArroyoB',
        'ArroyoC',
        'ArroyoD',
        'BuyerChurch',
        'BuyerPoor',
        'BuyerDestroy',
        'BuyerColony',
        'BuyerLeague',
        'BuyerCheatA',
        'BuyerCheatB',
        'BuyerCheatC',
        'BuyerOptSelAgain',
    )
}
COLUMNS = ('trigger', 'conditions', 'script', 'text', 'options', 'notes')
JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
MARK = re.compile(r'\$(?:[A-Za-z]+ = true 0|player\.ethos[A-Za-z]+\+\+)')
OPTION_HEAD = re.compile(r'^\s*(?:(?P<priority>-?\d+(?:\.\d+)?):)?(?P<id>[\w.\-]+):')
BASELINE_COUNT = 13924


class Witness(TypedDict):
    stock: Rows
    baseline_display: Rows
    rc8_script: dict[str, str]
    donor_script: dict[str, str]
    approved_zh: dict[str, str]
    other_script_display: dict[str, tuple[str, str]]


def closure(rows: Rows) -> Rows:
    return {
        rid: row
        for rid, row in rows.items()
        if row['trigger'] in (TOP, HUB)
        or any(REF.search(row[k]) for k in ('conditions', 'script', 'options'))
    }


def options_shape(cell: str) -> list[tuple[str, ...]]:
    if layout := fire_all_option_layout(cell):
        return [tuple(site) for site in layout]
    # The full click bucket includes variable labels and legacy formatting.
    # Retain option order, IDs and any priority prefix; freeze opaque lines.
    return [
        (match['id'], match['priority'] or '')
        if (match := OPTION_HEAD.match(line))
        else (line,)
        for line in cell.splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]


def bucket_shape(rows: Rows) -> dict[str, list[tuple[str, str, list[tuple[str, ...]]]]]:
    return {
        trigger: [
            (rid, row['conditions'], options_shape(row['options']))
            for rid, row in rows.items()
            if row['trigger'] == trigger
        ]
        for trigger in BUCKETS
    }


def display_only_script(before: str, after: str) -> bool:
    # Unrelated, receipted AddTextSmall translations share the full click bucket.
    # Ignore only the literal parameter, never the surrounding script or arguments.
    def mask(line: str) -> str:
        match = ADD_TEXT_SMALL.fullmatch(line)
        return match['prefix'] + 'BODY' + match['suffix'] if match else line

    return [mask(s) for s in before.split('\n')] == [mask(s) for s in after.split('\n')]


def check_buckets(w: Witness, stock: Rows, base: Rows, keys: set[str]) -> None:
    shape = bucket_shape(stock)
    require(
        {trigger: len(rows) for trigger, rows in shape.items()} == BUCKETS
        and shape == bucket_shape(base),
        '有序匹配桶、条件、选项 ID 或优先级漂移',
    )
    exceptions = set()
    for bucket in shape.values():
        for rid, _, _ in bucket:
            before, after = stock[rid]['script'], base[rid]['script']
            if before == after:
                continue
            require(rule_key(rid, 'script')[2] in keys, f'{rid}: 脚本差异缺回执')
            if rid in w['other_script_display']:
                require(
                    [before, after] == list(w['other_script_display'][rid]),
                    f'{rid}: 既有 AddText/AddBarEvent 显示差分漂移',
                )
                exceptions.add(rid)
            else:
                require(
                    display_only_script(before, after),
                    f'{rid}: 匹配桶脚本控制结构漂移',
                )
    require(exceptions == w['other_script_display'].keys(), '既有脚本差分集合漂移')


def approvals(w: Witness) -> list[Approval]:
    require(w['approved_zh'].keys() == IDS, '批准正文集合漂移')
    return [
        Approval(rule_key(rid, 'text')[2], rid, w['stock'][rid]['text'], zh)
        for rid, zh in w['approved_zh'].items()
    ]


def guard(
    w: Witness, stock: Rows, base: Rows, old: Rows, donor: Rows, keys: set[str]
) -> None:
    require(len(stock) == 10627 and list(stock) == list(base), '规则 ID 或顺序漂移')
    check_buckets(w, stock, base, keys)
    source = {
        rid: {'id': rid, **dict.fromkeys(COLUMNS, ''), **row}
        for rid, row in w['stock'].items()
    }
    require(len(source) == 55, '买家分支路由见证大小漂移')
    expected_keys = {
        rule_key(rid, field)[2]
        for rid, patch in w['baseline_display'].items()
        for field in patch
    }
    require(
        len(expected_keys) == 43
        and expected_keys
        == {
            rule_key(rid, field)[2]
            for rid in source
            for field in ('text', 'options', 'script')
            if rule_key(rid, field)[2] in keys
        },
        '买家分支既有回执漂移',
    )
    for name, rows in [('RC9 原版', stock), ('13924 基底', base), ('RC8 原文', old)]:
        expected = {}
        for rid, row in source.items():
            if name == '13924 基底':
                expected[rid] = row | w['baseline_display'].get(rid, {})
            elif name == 'RC8 原文' and rid in w['rc8_script']:
                expected[rid] = row | {'script': w['rc8_script'][rid]}
            else:
                expected[rid] = row
        actual = closure(rows)
        require(
            list(actual) == list(expected) and actual == expected,
            f'{name}: 同族字段、动作发布或路由引用漂移',
        )
    translated = closure(donor)
    require(list(translated) == list(source), 'RC8 旧译同族路由引用漂移')
    for rid in source:
        require(
            all(
                translated[rid][f] == old[rid][f]
                for f in ('trigger', 'conditions', 'notes')
            )
            and options_shape(translated[rid]['options'])
            == options_shape(old[rid]['options'])
            and translated[rid]['script']
            == w['donor_script'].get(rid, old[rid]['script']),
            f'{rid}: RC8 旧译的既有控制结构漂移',
        )
    for a in approvals(w):
        rid = a.rule_id
        s, b, o, d = (rows[rid] for rows in (stock, base, old, donor))
        require(
            s == b == o
            and s['text'] == a.source
            and d['text'] == a.translation != a.source
            and all(d[f] == s[f] for f in COLUMNS if f != 'text'),
            f'{rid}: 原文、旧译、基底或控制字段漂移',
        )
        lines = s['script'].splitlines()
        require(
            s['trigger'] == CLICK
            and not s['options']
            and bool(lines)
            and lines[-1] == f'FireAll {HUB}'
            and all(MARK.fullmatch(line) for line in lines[:-1])
            and bornanew_literal_text(a.source)
            and bornanew_literal_text(a.translation)
            and not check_rule_text(a.source, a.translation)
            and a.source.count('\n') == a.translation.count('\n'),
            f'{rid}: 正文格式或局部转接结构不符',
        )
    verify_rule_receipts(stock, base, {('csv', RULES, key) for key in keys})


def dispatch(
    core: Path, structured: Path, stock: Path, before: Path, out: Path
) -> None:
    classes = out / 'classes'
    classes.mkdir()
    java = core.parent / 'jre/bin/java.exe'
    jars = [structured / jar for jar in JARS]
    log4j = out / 'log4j.properties'
    log4j.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    cls = 'VerifyBornanewBuyerDispatchRc9'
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
            str(HERE / 'VerifyAddTextSmall.java'),
            str(HERE / f'{cls}.java'),
        ],
        cwd=out,
        check=True,
    )
    inputs = [
        ('stock', stock),
        ('baseline', before),
        ('overlay', out / 'overlay' / RULES),
    ]
    write_json(
        out / 'expected.json',
        {
            label: {
                rid: {f: row[f] for f in ('text', 'options')}
                for rid, row in closure(rule_rows(read_rules_file(path))).items()
            }
            for label, path in inputs
        },
    )
    traces = []
    for label, path in inputs:
        isolated = out / f'dispatch-{label}'
        (isolated / RULES).parent.mkdir(parents=True)
        shutil.copyfile(path, isolated / RULES)
        trace = out / f'trace-{label}.json'
        cp = ';'.join(
            map(str, [classes, *(jars if label != 'stock' else []), core / '*'])
        )
        log_path = out / f'native-dispatch-{label}.log'
        with log_path.open('w', encoding='utf-8', newline='\n') as log:
            result = subprocess.run(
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
                    str(isolated),
                    label,
                    str(out / 'expected.json'),
                    str(trace),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-12:]))
        traces.append(json.loads(trace.read_text(encoding='utf-8')))
    require(
        len(traces[0]) == 11 and traces[0] == traces[1] == traces[2],
        '三方原生派发、选项或状态轨迹不一致',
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
        and out.parent.is_dir()
        and not any(out.is_relative_to(p) for p in (baseline, ROOT, core, structured)),
        '输出须为输入和仓库外全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES and stock.is_file(), '须指定 RC9 原版核心的 rules.csv'
    )
    w: Witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )

    def check(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        guard(w, rule_rows(raw_stock), rule_rows(raw_base), old, donor, keys)
        return {}

    # Reuse the common exact CSV splice and native UTF-8 merger readback.
    # Do not publish the output until the three full dispatch runs also pass.
    with TemporaryDirectory(prefix='bornanew-buyer-', dir=out.parent) as directory:
        staged = Path(directory) / 'layer'
        count, total = write_layer(
            baseline, stock, staged, approvals(w), check, structured_jars=structured
        )
        require(count == len(IDS) and total - count == BASELINE_COUNT, '基底非 13924')
        dispatch(core, structured, stock, baseline / 'overlay' / RULES, staged)
        staged.rename(out)
    return count, total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    a = parser.parse_args()
    try:
        count, total = replay(a.baseline, a.stock, a.structured_jars, a.output)
    except (
        OSError,
        KeyError,
        ValueError,
        IndexError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(
        f'PASS {total - count} + {count} = {total}; '
        '673 identical files; 11 equal native traces'
    )


if __name__ == '__main__':
    main()

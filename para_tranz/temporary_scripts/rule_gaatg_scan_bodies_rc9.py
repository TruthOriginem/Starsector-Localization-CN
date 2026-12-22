"""Append reviewed RC9 gaATG scan jammer & tripwire alarm bodies to Windows RC9."""

import argparse
import csv
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import (
    HERE as SHARED_HERE,
)
from .rule_body_display_overlay_rc9 import (
    write_json,
    write_layer,
)
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS, display_only_script, options_shape
from .rule_data_guards import check_rule_text, rule_text_alternatives
from .rule_hesperus_initiate_rc9 import read_tsv, read_witness
from .rule_options_first_batch import (
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
    rule_rows,
)

LOCAL_HERE = Path(__file__).resolve().parent
MANIFEST = LOCAL_HERE / 'rule_gaatg_scan_bodies_rc9.tsv'
PROBE = LOCAL_HERE / 'VerifyGaAtgScanBodies.java'

BUCKETS = {
    'OpenInteractionDialog': 124,
    'DialogOptionSelected': 6546,
    'PopulateGateOptions': 8,
    'GAATGGateScanSummary': 3,
    'FireAllIntercept': 1,
}
CONTROL = ('trigger', 'conditions', 'script', 'options')
TARGET_VARS = {
    'gaATGscanJammerDestroy2': '$playerSirOrMadam',
    'gaATGscanJammerRecover3': '$playerSirOrMadam',
    'gaATGscanTripwireAlarm': '$shipOrFleet',
}
NEIGHBOR_BODY_IDS = (
    'gaATGscanJammerOpenDialog',
    'gaATGscanJammer1',
    'gaATGscanJammerDestroy1',
    'gaATGscanJammerRecover1',
    'gaATGscanJammerRecover2',
)
OPEN_DISPLAY_SCRIPTS = {
    'abyssalLightBeginAgain': (
        'ShowDefaultVisual\n'
        'AddTextSmall "    - Use an Active Sensor Burst to increase sensor range\\n'
        '    - Use an Interdiction Pulse to increase burn level\\n'
        '    - Lasts for a certain number of light-years traveled\\n'
        '    - Larger increase when used near the Abyssal Light" highlight\n'
        'FireAll AbyssalLightOptions',
        'ShowDefaultVisual\n'
        'AddTextSmall "    - 使用主动传感器扫描来提高传感器探测范围\\n'
        '    - 使用阻断脉冲来提高最大宇宙航速\\n'
        '    - 效果持续到航行若干光年后\\n'
        '    - 在 深渊光点 附近使用时会有更大增幅" highlight\n'
        'FireAll AbyssalLightOptions',
    ),
    'gaDHOjustFoundArrayStart': (
        'ShowDefaultVisual\n'
        'PrintDescription 1\n'
        'AddText "A routine scan shows that this sensor array has been modified."',
        'ShowDefaultVisual\n'
        'PrintDescription 1\n'
        'AddText "常规扫描显示该传感器阵列已被改装。"',
    ),
}
MIN_BASELINE_RECEIPTS = 14056


def witness() -> tuple[Rows, list[Approval], dict[str, dict[str, str]]]:
    route: Rows = {}
    approvals: list[Approval] = []
    baseline_display: dict[str, dict[str, str]] = {}
    for scope, rid, raw, body, base_disp in read_tsv(
        MANIFEST,
        (
            'scope',
            'id',
            'stock_json',
            'approved_zh_json',
            'baseline_display_json',
        ),
    ):
        row, zh, disp = map(json.loads, (raw, body, base_disp))
        require(
            rid not in route
            and scope in ('target', 'route')
            and isinstance(row, dict)
            and row.keys() == (set(CONTROL) | {'text'})
            and all(isinstance(v, str) for v in row.values())
            and isinstance(disp, dict)
            and disp.keys() <= {'script', 'text', 'options'}
            and all(isinstance(v, str) and v != row[k] for k, v in disp.items()),
            f'{rid}: 见证行漂移',
        )
        route[rid] = row
        if disp:
            baseline_display[rid] = disp
        if scope == 'route':
            require(zh is None, f'{rid}: 非批准行含旧译')
            continue
        require(
            rid in TARGET_VARS and not disp and isinstance(zh, str) and bool(zh),
            f'{rid}: 目标行字段或译文无效',
        )
        approvals.append(Approval(rule_key(rid, 'text')[2], rid, row['text'], zh))
    require(
        len(route) == 38
        and {a.rule_id for a in approvals} == set(TARGET_VARS)
        and set(NEIGHBOR_BODY_IDS) <= baseline_display.keys(),
        '见证集合漂移',
    )
    return route, approvals, baseline_display


def guard(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    keys: set[str],
    route: Rows,
    approvals: list[Approval],
    baseline_display: dict[str, dict[str, str]],
) -> None:
    require(len(stock) == 10627 and list(stock) == list(base), '全表规则 ID 或顺序漂移')
    exceptions: dict[str, tuple[str, str]] = {}
    for trigger, count in BUCKETS.items():
        ordered = [k for k, r in stock.items() if r['trigger'] == trigger]
        require(
            len(ordered) == count
            and ordered == [k for k, r in base.items() if r['trigger'] == trigger],
            f'{trigger}: 桶成员或顺序漂移',
        )
        if trigger == 'PopulateGateOptions':
            require(set(ordered) <= route.keys(), 'PopulateGateOptions: 非见证发布器')
        for rid in ordered:
            a, b = stock[rid], base[rid]
            require(
                a['conditions'] == b['conditions']
                and options_shape(a['options']) == options_shape(b['options']),
                f'{rid}: 匹配分数、谓词或菜单结构漂移',
            )
            if a['script'] != b['script']:
                require(rule_key(rid, 'script')[2] in keys, f'{rid}: 无回执脚本变化')
                if not display_only_script(a['script'], b['script']):
                    exceptions[rid] = (a['script'], b['script'])
    expected_exceptions = read_witness().other_scripts | OPEN_DISPLAY_SCRIPTS
    require(exceptions == expected_exceptions, '已核验的全桶脚本显示差分漂移')

    for rid, expected in route.items():
        require(stock[rid] == (stock[rid] | expected), f'{rid}: 原版见证漂移')
        want_base = stock[rid] | baseline_display.get(rid, {})
        require(base[rid] == want_base, f'{rid}: 参与基底或已试写邻项漂移')
        for field in baseline_display.get(rid, {}):
            require(rule_key(rid, field)[2] in keys, f'{rid}.{field}: 邻项缺少回执')

    for approval in approvals:
        key, rid, en, zh = (
            approval.key,
            approval.rule_id,
            approval.source,
            approval.translation,
        )
        token = TARGET_VARS[rid]
        require(
            key not in keys
            and stock[rid] == old.get(rid)
            and base[rid]['text'] == en == stock[rid]['text']
            and donor.get(rid) == (stock[rid] | {'text': zh}),
            f'{rid}: RC8、RC9、参与层或旧译不符合精确门槛',
        )
        require(
            bool(zh.strip())
            and en != zh
            and en.count(token) == zh.count(token) == 1
            and '$' not in en.replace(token, '')
            and '$' not in zh.replace(token, '')
            and en.count('\n') == zh.count('\n')
            and not check_rule_text(en, zh)
            and len(rule_text_alternatives(en)) == len(rule_text_alternatives(zh)) == 1,
            f'{rid}: 变量、段落或格式校验未通过',
        )


def apply_expected_tokens(text: str, *, male: bool, fleet_size: int) -> str:
    sir = 'sir' if male else "ma'am"
    ship_or_fleet = 'ship' if fleet_size == 1 else 'fleet'
    return text.replace('$playerSirOrMadam', sir).replace('$shipOrFleet', ship_or_fleet)


def dispatch(
    stock: Path,
    before: Path,
    structured: Path,
    out: Path,
    route: Rows,
    approvals: list[Approval],
    tables: tuple[Rows, Rows, Rows],
) -> None:
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    classes = out / 'classes'
    classes.mkdir()
    logging = out / 'log4j.properties'
    logging.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-d',
            str(classes),
            '-cp',
            str(core / '*'),
            str(SHARED_HERE / 'VerifyAddTextSmall.java'),
            str(PROBE),
        ],
        cwd=out,
        check=True,
    )
    traces: list[bytes] = []
    menus_by_label: dict[str, dict[str, list[str]]] = {}
    bodies_by_label: dict[str, dict[str, str]] = {}
    target_ids = [a.rule_id for a in approvals]
    for label, path, rows in zip(
        ('stock', 'baseline', 'overlay'),
        (stock, before, out / 'overlay' / RULES),
        tables,
        strict=True,
    ):
        root = out / f'input-{label}'
        target = root / RULES
        target.parent.mkdir(parents=True)
        shutil.copyfile(path, target)
        oracle = out / f'expected-{label}.json'
        trace = out / f'trace-{label}.json'
        bodies = out / f'bodies-{label}.json'
        menus = out / f'menus-{label}.json'
        write_json(
            oracle,
            {
                'rows': {rid: rows[rid]['text'] for rid in route},
                'targets': target_ids,
                'neighbors': list(NEIGHBOR_BODY_IDS),
                'buckets': BUCKETS,
            },
        )
        jars = [] if label == 'stock' else [structured / j for j in JARS]
        log_path = out / f'dispatch-{label}.log'
        with log_path.open('wb') as log:
            result = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={logging.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    os.pathsep.join(map(str, [classes, *jars, core / '*'])),
                    PROBE.stem,
                    str(root),
                    str(oracle),
                    str(trace),
                    str(bodies),
                    str(menus),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-18:]))
        traces.append(trace.read_bytes())
        bodies_by_label[label] = json.loads(bodies.read_bytes())
        menus_by_label[label] = json.loads(menus.read_bytes())

    require(traces[0] == traces[1] == traces[2], '实际菜单、获胜规则或状态轨迹不一致')
    require(
        menus_by_label['baseline'] == menus_by_label['overlay'],
        'Gate 菜单文案相对基底发生漂移',
    )

    expected_keys = {
        'gaATGscanJammerDestroy2@destroy2_sir': ('gaATGscanJammerDestroy2', True, 2),
        'gaATGscanJammerDestroy2@destroy2_maam': ('gaATGscanJammerDestroy2', False, 1),
        'gaATGscanJammerRecover3@recover3_sir': ('gaATGscanJammerRecover3', True, 2),
        'gaATGscanJammerRecover3@recover3_maam': ('gaATGscanJammerRecover3', False, 1),
        'gaATGscanTripwireAlarm@alarm_fleet': ('gaATGscanTripwireAlarm', True, 3),
        'gaATGscanTripwireAlarm@alarm_ship': ('gaATGscanTripwireAlarm', False, 1),
    }
    for label, rows in zip(('stock', 'baseline', 'overlay'), tables, strict=True):
        actual = bodies_by_label[label]
        for body_key, (rid, male, fleet_size) in expected_keys.items():
            require(
                actual.get(body_key, '').strip()
                == apply_expected_tokens(
                    rows[rid]['text'].strip(), male=male, fleet_size=fleet_size
                ),
                f'{label}: {body_key} 逐键实际正文或代入变量漂移',
            )
    for body_key, val in bodies_by_label['baseline'].items():
        rid = body_key.split('@', 1)[0]
        if rid in NEIGHBOR_BODY_IDS:
            require(
                bodies_by_label['overlay'].get(body_key) == val,
                f'已试写邻项正文漂移: {body_key}',
            )


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, structured)),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES
        and stock.is_file()
        and PROBE.is_file()
        and all((structured / j).is_file() for j in JARS),
        '缺少原版或四 Jar 输入',
    )
    route, approvals, baseline_display = witness()
    before = baseline / 'overlay' / RULES
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(ROOT / p / RULES))
        for p in ('original', 'localization')
    )

    def check(s: str, b: str, keys: set[str]) -> dict[str, object]:
        require((s, b) == (raw_stock, raw_base), '读取时原版或基底改变')
        guard(
            stock_rows,
            base_rows,
            old,
            donor,
            keys,
            route,
            approvals,
            baseline_display,
        )
        verify_rule_receipts(
            stock_rows, base_rows, {('csv', RULES, key) for key in keys}
        )
        return {}

    with TemporaryDirectory(prefix='gaatg-scan-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        count, total = write_layer(
            baseline, stock, stage, approvals, check, structured_jars=structured
        )
        require(
            count == 3 and total - count >= MIN_BASELINE_RECEIPTS,
            f'基底须至少包含 {MIN_BASELINE_RECEIPTS} 条回执',
        )
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        again, changes, already = apply_batch(
            raw_after, raw_stock, approvals, column='text'
        )
        require(
            again == raw_after and not changes and len(already) == count, '二次拼接漂移'
        )
        after = rule_rows(raw_after)
        approved = {a.rule_id: a.translation for a in approvals}
        require(
            list(after) == list(base_rows)
            and all(
                after[rid]
                == (row | {'text': approved[rid]} if rid in approved else row)
                for rid, row in base_rows.items()
            ),
            '试写改变非批准单元格',
        )
        dispatch(
            stock,
            before,
            structured,
            stage,
            route,
            approvals,
            (stock_rows, base_rows, after),
        )
        stage.rename(out)
    return count, total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f'PASS {total - count} + {count} = {total}; 673 unchanged data files')


if __name__ == '__main__':
    main()

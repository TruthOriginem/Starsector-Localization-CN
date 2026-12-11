"""Append the reviewed Hesperus shrine wrap-up body to an RC9 Windows layer."""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import HERE, write_json, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS
from .rule_data_guards import check_rule_text, rule_text_alternatives
from .rule_hesperus_initiate_rc9 import (
    DISPLAY,
    FIELDS,
    check_buckets,
    read_tsv,
    read_witness,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
    rule_rows,
)

RID = 'lppHesperusShrineWrapUp'
KEY = rule_key(RID, 'text')[2]
XP = 'LPPShrineVisitXP'
LEAVE = 'shrineDoLeave:'
MIN_BASELINE_RECEIPTS = 14000
PROBE = Path(__file__).with_name('VerifyHesperusWrapup.java')
WITNESS = Path(__file__).with_suffix('.tsv')
REF = re.compile(r'\blpp_?hesperusShrineWrapUp\b', re.I)


def wrap_route(rows: Rows) -> Rows:
    return {
        rid: row
        for rid, row in rows.items()
        if any(
            REF.search(row[f])
            for f in ('id', 'trigger', 'conditions', 'script', 'options')
        )
    }


def reward_bucket(rows: Rows) -> Rows:
    return {rid: row for rid, row in rows.items() if row['trigger'] == XP}


def reward_witness() -> Rows:
    rows: Rows = {}
    for rid, value in read_tsv(WITNESS, ('id', 'stock_fields_json')):
        row = json.loads(value)
        require(
            rid not in rows
            and isinstance(row, dict)
            and row.keys() == {'id', *FIELDS}
            and all(isinstance(v, str) for v in row.values())
            and row['id'] == rid
            and row['trigger'] == XP,
            f'{rid}: XP 桶见证无效',
        )
        rows[rid] = row
    require(len(rows) == 6 and 'lppShrineGiveXPHesperus' in rows, 'XP 桶见证集合漂移')
    return rows


def guard(stock: Rows, base: Rows, old: Rows, donor: Rows, keys: set[str]) -> Approval:
    require(
        len(stock) == 10627 and list(stock) == list(base), '规则 ID、数量或顺序漂移'
    )
    prior = read_witness()
    route = wrap_route(prior.stock)
    require(len(route) == 7 and RID in route, '收束入口与发布器见证集合漂移')
    wanted_base = {
        rid: row | prior.baseline_display.get(rid, {}) for rid, row in route.items()
    }
    for label, got, expected in (
        ('RC9 原版', wrap_route(stock), route),
        ('参与基底', wrap_route(base), wanted_base),
    ):
        require(
            got == expected and list(got) == list(expected),
            f'{label}: 收束路由或引用漂移',
        )
    expected_receipts = {
        rule_key(rid, f)[2]
        for rid in route
        for f in prior.baseline_display.get(rid, {})
    }
    actual_receipts = {rule_key(rid, f)[2] for rid in route for f in DISPLAY} & keys
    require(actual_receipts == expected_receipts, '收束 13 条既有显示回执漂移')
    require(
        {a.key for a in prior.approvals} <= keys
        and all(base[a.rule_id]['text'] == a.translation for a in prior.approvals),
        '年轻骑士已完成的十条回执或正文漂移',
    )
    rewards = reward_witness()
    for label, rows in (('RC9 原版', stock), ('参与基底', base)):
        bucket = reward_bucket(rows)
        require(
            bucket == rewards and list(bucket) == list(rewards), f'{label}: XP 桶漂移'
        )
    require(
        not ({rule_key(rid, f)[2] for rid in rewards for f in DISPLAY} & keys),
        'XP 桶不允许显示回执',
    )
    check_buckets(prior, stock, base, keys)
    (hold,) = prior.holds
    row = route[RID]
    zh = hold.donor
    require(
        hold.rid == RID
        and hold.field == 'text'
        and hold.stock == hold.rc8 == row['text']
        and zh is not None
        and zh != hold.stock
        and stock[RID] == old.get(RID)
        and donor.get(RID) == (wanted_base[RID] | {'text': zh})
        and KEY not in keys,
        '原版、参与基底、RC8 原文或旧译精确门槛不符',
    )
    assert (
        zh is not None
    )  # Narrow the previously checked Optional for the type checker.
    require(
        len(rule_text_alternatives(hold.stock)) == len(rule_text_alternatives(zh)) == 1
        and hold.stock.count('\n') == zh.count('\n')
        and not check_rule_text(hold.stock, zh),
        '正文段落、变量或标记漂移',
    )
    verify_rule_receipts(stock, base, {('csv', RULES, key) for key in keys})
    return Approval(KEY, RID, hold.stock, zh)


def dispatch(
    stock: Path, before: Path, structured: Path, out: Path, tables: tuple[Rows, ...]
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
            str(HERE / 'VerifyAddTextSmall.java'),
            str(PROBE),
        ],
        cwd=out,
        check=True,
    )
    traces: list[object] = []
    bodies: list[object] = []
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
        text = out / f'bodies-{label}.json'
        option = rows[RID]['options']
        require(option.startswith(LEAVE) and '\n' not in option, '离开选项见证漂移')
        write_json(
            oracle, {'text': rows[RID]['text'], 'leave': option.removeprefix(LEAVE)}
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
                    str(text),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-16:]))
        traces.append(trace.read_bytes())
        bodies.append(text.read_bytes())
        events = json.loads(trace.read_bytes())
        emitted = json.loads(text.read_bytes())
        require(
            len(events) == 50
            and sum(x.startswith('click:') for x in events) == 4
            and emitted == [rows[RID]['text'].strip()] * 4,
            f'{label}: 实际正文或四次收束轨迹漂移',
        )
    require(traces[0] == traces[1] == traces[2], '三方访问、任务、XP 与菜单轨迹不一致')
    require(bodies[0] == bodies[1] != bodies[2], '原版、参与基底或试写层实际正文漂移')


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
        stock == core / RULES and stock.is_file(), '须指定 RC9 原版核心的 rules.csv'
    )
    require(PROBE.is_file(), '缺少 Hesperus 神殿收束探针')
    before = baseline / 'overlay' / RULES
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(ROOT / p / RULES))
        for p in ('original', 'localization')
    )
    # The previous batch's one held entry already stores the exact source and donor.
    (hold,) = read_witness().holds
    zh = hold.donor
    require(zh is not None, '缺少既有旧译见证')
    assert zh is not None
    approved = Approval(KEY, RID, hold.stock, zh)

    def check(s: str, b: str, keys: set[str]) -> dict[str, object]:
        require((s, b) == (raw_stock, raw_base), '读取时原版或基底改变')
        require(
            guard(stock_rows, base_rows, old, donor, keys) == approved, '批准记录漂移'
        )
        return {}

    with TemporaryDirectory(prefix='hesperus-wrapup-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        count, total = write_layer(
            baseline, stock, stage, [approved], check, structured_jars=structured
        )
        require(
            count == 1 and total - count >= MIN_BASELINE_RECEIPTS,
            '基底须为 14000 或兼容后续层',
        )
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        again, changes, already = apply_batch(
            raw_after, raw_stock, [approved], column='text'
        )
        require(
            again == raw_after and not changes and len(already) == 1,
            '二次精确拼接改变字节',
        )
        after = rule_rows(raw_after)
        require(
            list(after) == list(base_rows)
            and all(
                after[rid] == (row | {'text': zh} if rid == RID else row)
                for rid, row in base_rows.items()
            ),
            '试写仅允许一个正文单元格改变',
        )
        write_json(
            stage / 'control.json',
            {'route': wrap_route(base_rows), 'reward_bucket': reward_bucket(base_rows)},
        )
        dispatch(stock, before, structured, stage, (stock_rows, base_rows, after))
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
    print(
        f'PASS {total - count} + {count} = {total}; '
        '4 clicks, 50 equal native control events'
    )


if __name__ == '__main__':
    main()

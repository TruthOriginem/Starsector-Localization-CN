"""Append reviewed Menes glove negotiation dialogue bodies to Windows RC9."""

import argparse
import csv
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import HERE, write_json, write_layer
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

BUCKETS = {
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'BFFImpBuyerHubOpts': 5,
    'BFFImpBuyerHub2Opts': 3,
    'BFFImpBuyerHub3Opts': 15,
}
CONTROL = ('trigger', 'conditions', 'script', 'options')
MANIFEST = Path(__file__).with_suffix('.tsv')
PROBE = Path(__file__).with_name('VerifyMenesBuyerDialogue.java')


def witness() -> tuple[Rows, list[Approval], dict[str, str], dict[str, str]]:
    route: Rows = {}
    approvals = []
    donor_opts = {}
    base_scripts = {}
    for scope, rid, raw, body, opts, script in read_tsv(
        MANIFEST,
        (
            'scope',
            'id',
            'stock_json',
            'approved_zh_json',
            'donor_options_json',
            'baseline_script_json',
        ),
    ):
        row, zh, localized_options = map(json.loads, (raw, body, opts))
        require(
            rid not in route
            and rid.startswith('BFFImpBuyer')
            and scope in ('target', 'route')
            and isinstance(row, dict)
            and row.keys()
            == (set(CONTROL) | ({'text'} if scope == 'target' else set()))
            and all(isinstance(v, str) for v in row.values()),
            f'{rid}: 见证行漂移',
        )
        route[rid] = row
        baseline_script = json.loads(script)
        if baseline_script is not None:
            require(
                isinstance(baseline_script, str) and baseline_script != row['script'],
                f'{rid}: 既有脚本见证无效',
            )
            base_scripts[rid] = baseline_script
        if scope == 'route':
            require(zh is None and localized_options is None, f'{rid}: 非批准行含旧译')
            continue
        require(isinstance(zh, str) and bool(zh), f'{rid}: 缺少旧译')
        require(
            localized_options is None
            or (
                isinstance(localized_options, str)
                and options_shape(localized_options) == options_shape(row['options'])
            ),
            f'{rid}: RC8 旧译选项结构改变',
        )
        donor_opts[rid] = (
            row['options'] if localized_options is None else localized_options
        )
        approvals.append(Approval(rule_key(rid, 'text')[2], rid, row['text'], zh))
    require(
        len(route) == 57
        and len(approvals) == 20
        and base_scripts.keys() == {'BFFImpBuyerHub3OptGagain'},
        '见证集合漂移',
    )
    return route, approvals, donor_opts, base_scripts


def guard(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    keys: set[str],
    route: Rows,
    approvals: list[Approval],
    donor_opts: dict[str, str],
    base_scripts: dict[str, str],
) -> None:
    require(len(stock) == 10627 and list(stock) == list(base), '全表规则 ID 或顺序漂移')
    exceptions = {}
    # Keep the full competing click/intercept buckets and all three publisher
    # buckets in scope. Permit only receipted display-only script changes.
    for trigger, count in BUCKETS.items():
        ordered = [k for k, r in stock.items() if r['trigger'] == trigger]
        require(
            len(ordered) == count
            and ordered == [k for k, r in base.items() if r['trigger'] == trigger],
            f'{trigger}: 桶成员或顺序漂移',
        )
        if trigger.startswith('BFFImpBuyer'):
            require(set(ordered) <= route.keys(), f'{trigger}: 非见证发布器')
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
                    exceptions[rid] = a['script'], b['script']
    expected_exceptions = read_witness().other_scripts | {
        rid: (route[rid]['script'], script) for rid, script in base_scripts.items()
    }
    require(exceptions == expected_exceptions, '已核验的全桶脚本显示差分漂移')
    for rid, expected in route.items():
        require(
            all(stock[rid][f] == v for f, v in expected.items()), f'{rid}: 原版漂移'
        )
        require(
            base[rid]['script'] == base_scripts.get(rid, expected['script']),
            f'{rid}: 路由命令漂移',
        )
    for approval in approvals:
        key, rid, en, zh = (
            approval.key,
            approval.rule_id,
            approval.source,
            approval.translation,
        )
        require(
            key not in keys
            and stock[rid] == old.get(rid)
            and base[rid]['text'] == en == stock[rid]['text']
            and donor.get(rid)
            == (stock[rid] | {'text': zh, 'options': donor_opts[rid]}),
            f'{rid}: RC8、RC9、参与层或旧译不符合精确门槛',
        )
        require(
            bool(zh.strip())
            and en != zh
            and '$' not in en.replace('$global.jethroName', '')
            and '$' not in zh.replace('$global.jethroName', '')
            and en.count('\n') == zh.count('\n')
            and not check_rule_text(en, zh)
            and len(rule_text_alternatives(en)) == len(rule_text_alternatives(zh)) == 1,
            f'{rid}: 非单一纯显示正文，或段落及标记改变',
        )


def dispatch(
    stock: Path,
    before: Path,
    structured: Path,
    out: Path,
    route: Rows,
    approvals: list[Approval],
    tables: tuple[Rows, ...],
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
    traces = []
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
        text = out / f'bodies-{label}.json'
        write_json(
            oracle,
            {
                'rows': {rid: rows[rid]['text'] for rid in route},
                'targets': target_ids,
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
                    str(text),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-18:]))
        traces.append(trace.read_bytes())
        actual = json.loads(text.read_bytes())
        require(
            actual.keys() == set(target_ids)
            and all(
                actual[rid].strip()
                == rows[rid]['text']
                .strip()
                .replace('$global.jethroName', 'JethroFixture')
                for rid in target_ids
            ),
            f'{label}: 逐键实际正文漂移',
        )
    require(traces[0] == traces[1] == traces[2], '实际菜单、获胜规则或状态轨迹不一致')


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
    route, approvals, donor_opts, base_scripts = witness()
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
            donor_opts,
            base_scripts,
        )
        verify_rule_receipts(
            stock_rows, base_rows, {('csv', RULES, key) for key in keys}
        )
        return {}

    with TemporaryDirectory(prefix='menes-buyer-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        count, total = write_layer(
            baseline, stock, stage, approvals, check, structured_jars=structured
        )
        require(count == 20 and total - count >= 14011, '基底须为 14011 或兼容后续层')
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

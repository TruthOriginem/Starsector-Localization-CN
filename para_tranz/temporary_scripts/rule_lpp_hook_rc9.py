"""Append 28 reviewed lppHook / lppHookCurate dialogue bodies to Windows RC9."""

import argparse
import csv
import difflib
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import (
    HERE as REPO_SCRIPTS,
)
from .rule_body_display_overlay_rc9 import (
    write_json,
    write_layer,
)
from .rule_body_firebest_handoff_rc9 import ROOT as REPO_ROOT
from .rule_body_firebest_handoff_rc9 import Rows
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS, options_shape
from .rule_data_guards import check_rule_text, rule_text_alternatives
from .rule_options_first_batch import (
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
    rule_rows,
)


def read_tsv(path: Path, header: tuple[str, ...]) -> list[list[str]]:
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.reader(stream, delimiter='\t', strict=True)
        require(next(reader, []) == list(header), f'{path.name}: 见证列漂移')
        rows = list(reader)
        for idx, cells in enumerate(rows, start=2):
            require(len(cells) == len(header), f'{path.name}:{idx}: 列数不符')
        return rows


WORK = Path(__file__).resolve().parent
MANIFEST = WORK / 'rule_lpp_hook_rc9.tsv'
HOLDS = WORK / 'rule_lpp_hook_rc9_holds.tsv'
PROBE = WORK / 'VerifyLppHookDialogue.java'

BUCKETS = {
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'PopulateOptions': 371,
    'GiveLuddicShrineIntel': 1,
    'LPPHookAttitudeAdjustment': 3,
    'LPPHookCurateCottonCheck': 1,
    'LPPHookCurateIntro': 2,
    'LPPHookCurateIntroResponses': 6,
    'LPPHookCurateShrineCoordsIntro': 2,
    'LPPHookResponses': 6,
    'PPHookAttitudeAdjustment': 3,
    'PPHookCurateResponses': 5,
    'LPPShrineVisitXP': 6,
    'BeholderShrineMainOptions': 2,
    'ShrineMainOptions': 0,
}
FIELDS = ('trigger', 'conditions', 'script', 'text', 'options', 'notes')
DISPLAY = ('script', 'text', 'options')
MIN_BASELINE_RECEIPTS = 14072


def load_witness(
    manifest: Path = MANIFEST,
    holds_path: Path = HOLDS,
) -> tuple[Rows, Rows, list[Approval], dict[str, dict[str, object]]]:
    route: Rows = {}
    base_display: Rows = {}
    approvals: list[Approval] = []
    for scope, rid, raw_fields, raw_patch, raw_zh in read_tsv(
        manifest,
        (
            'scope',
            'id',
            'stock_fields_json',
            'baseline_display_json',
            'approved_zh_json',
        ),
    ):
        row = json.loads(raw_fields)
        patch = json.loads(raw_patch)
        zh = json.loads(raw_zh)
        require(
            rid not in route
            and scope in ('target', 'route')
            and isinstance(row, dict)
            and row.keys() == set(FIELDS)
            and all(isinstance(v, str) for v in row.values())
            and isinstance(patch, dict)
            and patch.keys() <= set(DISPLAY),
            f'{rid}: 见证行格式无效',
        )
        route[rid] = {'id': rid, **row}
        if patch:
            base_display[rid] = patch
        if scope == 'route':
            require(zh is None, f'{rid}: route 行不应含批准旧译')
            continue
        require(
            rid.lower().startswith('lpphook')
            and isinstance(zh, str)
            and bool(zh.strip())
            and 'text' not in patch,
            f'{rid}: target 行见证无效',
        )
        approvals.append(Approval(rule_key(rid, 'text')[2], rid, row['text'], zh))

    holds: dict[str, dict[str, object]] = {}
    for cells in read_tsv(
        holds_path,
        (
            'key',
            'id',
            'hold_status',
            'reason',
            'in_ranked_json',
            'audit_14072_status',
            'rc9_trigger_json',
            'rc9_conditions_json',
            'rc9_script_json',
            'rc9_text_json',
            'rc8_text_json',
            'rc8_script_json',
            'rc8_zh_text_json',
            'rc8_zh_script_json',
        ),
    ):
        key, rid, status, reason, *_rest = cells
        rc9_text = json.loads(cells[9])
        rc8_text = json.loads(cells[10])
        require(
            key == rule_key(rid, 'text')[2]
            and rid in route
            and rid not in {a.rule_id for a in approvals}
            and bool(status and reason)
            and rc9_text == route[rid]['text'],
            f'{rid}: 留人审见证漂移',
        )
        holds[rid] = {'key': key, 'rc9_text': rc9_text, 'rc8_text': rc8_text}

    require(
        len(route) == 105 and len(approvals) == 28 and len(holds) == 9,
        f'见证规模漂移: route={len(route)}, approvals={len(approvals)}, '
        f'holds={len(holds)}',
    )
    return route, base_display, approvals, holds


def guard(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    keys: set[str],
    route: Rows,
    base_display: Rows,
    approvals: list[Approval],
    holds: dict[str, dict[str, object]],
) -> None:
    require(len(stock) == 10627 and list(stock) == list(base), '全表规则 ID 或顺序漂移')
    for trigger, count in BUCKETS.items():
        ordered_stock = [
            (k, r['conditions'], options_shape(r['options']))
            for k, r in stock.items()
            if r['trigger'] == trigger
        ]
        ordered_base = [
            (k, r['conditions'], options_shape(r['options']))
            for k, r in base.items()
            if r['trigger'] == trigger
        ]
        require(
            len(ordered_stock) == count and ordered_stock == ordered_base,
            f'{trigger}: 桶成员、顺序、条件或选项结构漂移',
        )
    for rid, expected in route.items():
        require(stock.get(rid) == expected, f'{rid}: RC9 原版见证漂移')
        want_base = expected | base_display.get(rid, {})
        require(base.get(rid) == want_base, f'{rid}: 参与基底见证漂移')
        for f in DISPLAY:
            k = rule_key(rid, f)[2]
            if f in base_display.get(rid, {}):
                require(k in keys, f'{rid}${f}: 缺少既有显示回执')
            else:
                require(k not in keys, f'{rid}${f}: 意外回执')

    for rid, h in holds.items():
        require(
            h['key'] not in keys
            and stock[rid]['text'] == base[rid]['text'] == h['rc9_text']
            and old.get(rid, {}).get('text') == h['rc8_text'],
            f'{rid}: 留人审键状态改变',
        )

    for a in approvals:
        rid, en, zh = a.rule_id, a.source, a.translation
        require(
            a.key not in keys
            and stock[rid] == old.get(rid)
            and base[rid]['text'] == en == stock[rid]['text']
            and donor.get(rid)
            == (stock[rid] | {'text': zh, 'options': base[rid]['options']}),
            f'{rid}: RC8/RC9 同源、脚本、选项或旧译门槛不符',
        )
        require(
            bool(zh.strip())
            and en != zh
            and en.count('\n') == zh.count('\n')
            and len(rule_text_alternatives(en)) == len(rule_text_alternatives(zh)) == 1
            and check_rule_text(en, zh) is None,
            f'{rid}: 正文变量、标记或段落边界异常',
        )

    verify_rule_receipts(stock, base, {('csv', RULES, key) for key in keys})


def dispatch(
    stock: Path,
    before: Path,
    structured: Path,
    out: Path,
    approvals: list[Approval],
    tables: tuple[Rows, ...],
) -> None:
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), 'RC9 随附 JRE 缺失')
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
            str(REPO_SCRIPTS / 'VerifyAddTextSmall.java'),
            str(PROBE),
        ],
        cwd=out,
        check=True,
    )
    traces = []
    bodies = []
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
                'rows': {rid: rows[rid]['text'] for rid in rows},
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
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-25:]))
        print(log_path.read_text(encoding='utf-8', errors='replace').strip())
        traces.append(trace.read_bytes())
        bodies.append(text.read_bytes())
    require(
        traces[0] == traces[1] == traces[2],
        '三方菜单、获胜规则、声望/任务/情报或状态轨迹不一致',
    )
    require(bodies[0] == bodies[1] != bodies[2], '原版、基底或候选层正文未按预期生效')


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
        and not any(
            out.is_relative_to(p) for p in (REPO_ROOT, baseline, core, structured)
        ),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES
        and stock.is_file()
        and PROBE.is_file()
        and all((structured / j).is_file() for j in JARS),
        '缺少原版、探针或四 Jar 输入',
    )
    route, base_display, approvals, holds = load_witness()
    before = baseline / 'overlay' / RULES
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(REPO_ROOT / p / RULES))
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
            base_display,
            approvals,
            holds,
        )
        return {}

    with TemporaryDirectory(prefix='lpp-hook-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        count, total = write_layer(
            baseline, stock, stage, approvals, check, structured_jars=structured
        )
        require(
            count == 28 and total - count >= MIN_BASELINE_RECEIPTS,
            f'基底或写入数量不符: count={count}, total={total}',
        )
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        again, changes, already = apply_batch(
            raw_after, raw_stock, approvals, column='text'
        )
        require(
            again == raw_after and not changes and len(already) == count,
            '二次精确拼接改变字节',
        )
        after = rule_rows(raw_after)
        approved_map = {a.rule_id: a.translation for a in approvals}
        require(
            list(after) == list(base_rows)
            and all(
                after[rid]
                == (row | {'text': approved_map[rid]} if rid in approved_map else row)
                for rid, row in base_rows.items()
            ),
            '试写改变非批准单元格',
        )
        dispatch(
            stock,
            before,
            structured,
            stage,
            approvals,
            (stock_rows, base_rows, after),
        )
        patch_text = ''.join(
            difflib.unified_diff(
                raw_base.splitlines(keepends=True),
                raw_after.splitlines(keepends=True),
                fromfile='baseline/overlay/data/campaign/rules.csv',
                tofile='candidate/overlay/data/campaign/rules.csv',
            )
        )
        (stage / 'lppHook_rules_csv.patch').write_bytes(
            patch_text.encode('utf-8', 'strict')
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

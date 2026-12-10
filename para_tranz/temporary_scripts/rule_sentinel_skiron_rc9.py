"""Append the 28 reviewed Sentinel/Skiron dialogue bodies to an RC9 Windows layer."""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import HERE, write_json, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS, display_only_script, options_shape
from .rule_data_guards import check_rule_text, rule_text_alternatives
from .rule_options_first_batch import (
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
    rule_rows,
)

MANIFEST = Path(__file__).with_suffix('.tsv')
HOLDS = MANIFEST.with_name(f'{MANIFEST.stem}_holds.tsv')
PROBE = Path(__file__).with_name('VerifySentinelDialogue.java')
REF = re.compile(r'\bpk_?sentinel\w*', re.I)
BUCKETS = {
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'PKSentinelHubOptionsCheck': 5,
    'PKSentinelHubOptions': 10,
    'PKSentinelHubQuestions': 8,
    'PKSentinelHubConfront': 11,
}
FIELDS = ('trigger', 'conditions', 'script', 'text', 'options', 'notes')
DISPLAY = ('script', 'text', 'options')
MIN_BASELINE_RECEIPTS = 13938
TARGETS = ('pkSentinel4',) + tuple(
    'PKSentinel' + suffix
    for suffix in (
        'HubQuestionsInA HubQuestionsInB HubQuestionsInC HubConfInA HubConfInC '
        'AskWhereFromNotTrust2 AskWhereFromTrust2 AskProtocols AskAboutStarships '
        'AskAboutStarshipsTrust AskAboutStarshipsHeg3 StayHere StayHereTrust '
        'ConfrontGantry ConfrontGantryTrust ConfrontGantryHegCom ConfrontGantryOutA '
        'ConfrontGantryOutB ConfrontGantryOutB2 ConfrontPK ConfrontPKTrust '
        'ConfrontPKHegCom2 ConfrontAIFleet ConfrontAIFleetTrust ConfrontAIFleetHegCom2 '
        'AskDangerVague2 AskDangerSpecific2'
    ).split()
)
HELD_FIELDS = {
    ('PKSentinel' + suffix, 'text')
    for suffix in (
        'DockyardOpen Interaction HubConfInB ShowHegCom2 GiveDatapads2 '
        'TakeMedicalCases ConfrontFoundFleetAIB ConfrontFoundFleetAIB2 '
        'CrewSel OutSequenceInterrupt CrewSelAlt'
    ).split()
} | {
    ('pkSentinelVisitAgain3', 'text'),
    ('pkSentinelHubLeaveCrewCheck', 'script'),
    ('PKSentinelOutSequenceIntCrewCheck', 'script'),
}
KNOWN_SCRIPTS = {
    'lppHesperusShrineWaitCancelShuttle',
    'lppHesperusShrineDeniedCancelShuttle',
    'lppHesperusShrineFirstTime1c',
    'gaATGmeetCottonAvoid',
}
HOLD_COLUMNS = (
    'key',
    'inventory_status',
    'reason',
    'rc9_text_or_script_json',
    'rc8_source_json',
    'old_zh_json',
)


@dataclass
class Hold:
    rid: str
    field: str
    stock: str
    rc8: str | None
    donor: str | None
    evidence: list[str]


@dataclass
class Witness:
    stock: Rows
    baseline_display: Rows
    other_scripts: dict[str, tuple[str, str]]
    approvals: list[Approval]
    holds: list[Hold]


def read_tsv(path: Path, header: tuple[str, ...]) -> Iterable[list[str]]:
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        require(next(reader, []) == list(header), f'{path.name}: 见证列漂移')
        for cells in reader:
            require(
                len(cells) == len(header), f'{path.name}:{reader.line_num}: 列数不符'
            )
            yield cells


def read_holds() -> list[Hold]:
    known = {rule_key(rid, f)[2]: (rid, f) for rid, f in HELD_FIELDS}
    holds = []
    for cells in read_tsv(HOLDS, HOLD_COLUMNS):
        key, status, reason, *values = cells
        rid, field = known.pop(key)
        stock, rc8, donor = map(json.loads, values)
        require(
            bool(status and reason)
            and isinstance(stock, str)
            and all(v is None or isinstance(v, str) for v in (rc8, donor)),
            f'{key}: 挂起见证无效',
        )
        holds.append(Hold(rid, field, stock, rc8, donor, cells))
    require(not known and len(holds) == 14, '12 条挂起正文与 2 条脚本的集合漂移')
    return holds


def read_witness() -> Witness:
    stock: Rows = {}
    previous: Rows = {}
    outside: dict[str, tuple[str, str]] = {}
    approvals: dict[str, Approval] = {}
    seen: set[str] = set()
    header = ('scope', 'id', *FIELDS, 'baseline_display', 'approved_zh')
    for cells in read_tsv(MANIFEST, header):
        scope, rid, *values, patch, approved = cells
        require(bool(rid) and rid not in seen, f'{rid}: 见证 ID 无效或重复')
        seen.add(rid)
        row = {
            f: json.loads(v) if v else '' for f, v in zip(FIELDS, values, strict=True)
        }
        prior = json.loads(patch or '{}')
        zh = json.loads(approved)
        require(
            all(isinstance(v, str) for v in row.values())
            and isinstance(prior, dict)
            and prior.keys() <= set(DISPLAY)
            and all(isinstance(v, str) and v != row[f] for f, v in prior.items()),
            f'{rid}: 基底见证含非显示差分或无效值',
        )
        if scope == 'bucket-script':
            require(
                bool(row['script'])
                and prior.keys() == {'script'}
                and zh is None
                and not any(row[f] for f in FIELDS if f != 'script'),
                f'{rid}: 既有脚本见证不符',
            )
            outside[rid] = row['script'], prior['script']
            continue
        require(scope == 'route', f'{rid}: 未知见证范围')
        stock[rid] = {'id': rid, **row}
        if prior:
            previous[rid] = prior
        if zh is not None:
            require(
                isinstance(zh, str) and bool(zh and row['text']) and not prior,
                f'{rid}: 批准正文见证不符',
            )
            approvals[rid] = Approval(rule_key(rid, 'text')[2], rid, row['text'], zh)
    require(
        len(stock) == 126
        and sum(map(len, previous.values())) == 100
        and len(approvals) == 28
        and approvals.keys() == set(TARGETS)
        and outside.keys() == KNOWN_SCRIPTS,
        'Sentinel 路由、批准键或既有显示差分集合漂移',
    )
    return Witness(
        stock, previous, outside, [approvals[k] for k in TARGETS], read_holds()
    )


def closure(rows: Rows) -> Rows:
    return {
        rid: row
        for rid, row in rows.items()
        if any(
            REF.search(row[f])
            for f in ('id', 'trigger', 'conditions', 'script', 'options')
        )
    }


def check_buckets(w: Witness, stock: Rows, base: Rows, keys: set[str]) -> None:
    def shape(rows: Rows, trigger: str) -> list[tuple[str, str, list[tuple[str, ...]]]]:
        return [
            (rid, row['conditions'], options_shape(row['options']))
            for rid, row in rows.items()
            if row['trigger'] == trigger
        ]

    exceptions = {}
    for trigger, count in BUCKETS.items():
        ordered = shape(stock, trigger)
        require(
            len(ordered) == count and ordered == shape(base, trigger),
            f'{trigger}: 全桶顺序、谓词、选项 ID 或优先级漂移',
        )
        for rid, _, _ in ordered:
            en, zh = stock[rid]['script'], base[rid]['script']
            if en != zh:
                require(rule_key(rid, 'script')[2] in keys, f'{rid}: 非回执脚本漂移')
                if not display_only_script(en, zh):
                    exceptions[rid] = en, zh
    require(exceptions == w.other_scripts, '全桶四条已审核脚本显示差分漂移')


def guard(
    w: Witness, stock: Rows, base: Rows, old: Rows, donor: Rows, keys: set[str]
) -> None:
    require(
        len(stock) == 10627 and list(stock) == list(base), '规则 ID、数量或顺序漂移'
    )
    wanted_base = {
        rid: row | w.baseline_display.get(rid, {}) for rid, row in w.stock.items()
    }
    for label, rows, expected in [
        ('RC9 原版', stock, w.stock),
        ('参与基底', base, wanted_base),
    ]:
        route = closure(rows)
        require(
            route == expected and list(route) == list(expected),
            f'{label}: Sentinel 同族规则或全表路由引用漂移',
        )
    expected_keys = {
        rule_key(rid, f)[2] for rid, patch in w.baseline_display.items() for f in patch
    }
    require(
        expected_keys
        == {
            rule_key(rid, f)[2]
            for rid in w.stock
            for f in DISPLAY
            if rule_key(rid, f)[2] in keys
        },
        '同族 100 条既有回执漂移',
    )
    check_buckets(w, stock, base, keys)
    for h in w.holds:
        require(
            stock[h.rid][h.field] == base[h.rid][h.field] == h.stock
            and old.get(h.rid, {}).get(h.field) == h.rc8
            and donor.get(h.rid, {}).get(h.field) == h.donor
            and rule_key(h.rid, h.field)[2] not in keys,
            f'{h.rid}${h.field}: 挂起边界、原版或 RC8 见证漂移',
        )
    for a in w.approvals:
        rid = a.rule_id
        en, zh = a.source, a.translation
        require(
            stock[rid] == base[rid] == old.get(rid)
            and donor.get(rid) == (stock[rid] | {'text': zh})
            and stock[rid]['text'] == en
            and en != zh,
            f'{rid}: 原版、基底、RC8 原文或旧译精确门槛不符',
        )
        require(
            len(rule_text_alternatives(en)) == len(rule_text_alternatives(zh)) == 1
            and en.count('\n') == zh.count('\n')
            and not check_rule_text(en, zh),
            f'{rid}: 正文段落、变量或标记漂移',
        )
    verify_rule_receipts(stock, base, {('csv', RULES, key) for key in keys})


def write_tsv(
    path: Path, columns: tuple[str, ...], rows: Iterable[Sequence[str]]
) -> None:
    with path.open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(rows)


def evidence(w: Witness, base: Rows, after: Rows, out: Path) -> None:
    translated = {a.rule_id: a.translation for a in w.approvals}
    require(
        list(base) == list(after)
        and all(
            after[rid]
            == (row | {'text': translated[rid]} if rid in translated else row)
            for rid, row in base.items()
        ),
        '试写只允许精确修改批准的 28 个正文字段',
    )
    require(all(after[h.rid][h.field] == h.stock for h in w.holds), '挂起字段被改')

    def cell(s: str) -> str:
        return json.dumps(s, ensure_ascii=False)

    write_tsv(
        out / 'delta.tsv',
        (
            'key',
            'trigger',
            'conditions_json',
            'script_json',
            'stock_rc8_rc9_text_json',
            'reviewed_rc8_zh_json',
        ),
        (
            (
                a.key,
                row['trigger'],
                cell(row['conditions']),
                cell(row['script']),
                cell(a.source),
                cell(a.translation),
            )
            for a in w.approvals
            for row in (w.stock[a.rule_id],)
        ),
    )
    write_tsv(
        out / 'hold.tsv',
        (*HOLD_COLUMNS, 'unchanged'),
        ((*h.evidence, 'True') for h in w.holds),
    )
    write_tsv(
        out / 'control.tsv',
        (
            'rule_id',
            'trigger',
            'conditions_json',
            'script_json',
            'baseline_options_json',
            'all_other_fields_identical',
        ),
        (
            (
                rid,
                row['trigger'],
                cell(row['conditions']),
                cell(row['script']),
                cell(row['options']),
                'True',
            )
            for rid, row in closure(base).items()
        ),
    )


def dispatch(
    stock: Path,
    before: Path,
    structured: Path,
    out: Path,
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
            str(HERE / 'VerifyAddTextSmall.java'),
            str(PROBE),
        ],
        cwd=out,
        check=True,
    )
    traces = []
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
        write_json(
            oracle,
            {
                'targets': TARGETS,
                'rows': {rid: {'text': r['text']} for rid, r in closure(rows).items()},
            },
        )
        jars = [] if label == 'stock' else [structured / name for name in JARS]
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
                    str(out / f'bodies-{label}.json'),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-12:]))
        traces.append(trace.read_bytes())
    events: list[str] = json.loads(traces[0])
    require(
        traces[0] == traces[1] == traces[2]
        and len(events) == 378
        and sum(e.startswith('scene:') for e in events) == 7,
        '三方原生派发轨迹不等，或场景数/事件数漂移',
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
        stock == core / RULES and stock.is_file(), '须指定 RC9 原版核心的 rules.csv'
    )
    require(PROBE.is_file(), '缺少 Sentinel 原生派发探针源码')
    w = read_witness()
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    before = baseline / 'overlay' / RULES
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))

    def check(s: str, b: str, keys: set[str]) -> dict[str, object]:
        require((s, b) == (raw_stock, raw_base), '读取期间原版或基底改变')
        guard(w, stock_rows, base_rows, old, donor, keys)
        return {}

    with TemporaryDirectory(prefix='sentinel-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        count, total = write_layer(
            baseline, stock, stage, w.approvals, check, structured_jars=structured
        )
        require(
            count == 28 and total - count >= MIN_BASELINE_RECEIPTS,
            '基底须为 13938 或其后续兼容层',
        )
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        replayed, changes, already = apply_batch(
            raw_after, raw_stock, w.approvals, column='text'
        )
        require(
            replayed == raw_after and not changes and len(already) == count,
            '二次精确拼接须识别 28 条已应用且不改字节',
        )
        after = rule_rows(raw_after)
        evidence(w, base_rows, after, stage)
        dispatch(stock, before, structured, stage, (stock_rows, base_rows, after))
        stage.rename(out)
    return count, total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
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
        '7 scenes, 378 equal control events; 14 holds'
    )


if __name__ == '__main__':
    main()

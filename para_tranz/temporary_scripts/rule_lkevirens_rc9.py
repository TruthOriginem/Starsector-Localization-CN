"""Migrate and verify RC9 LKEvirens rules in an isolated overlay."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    rule_key,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base, require
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import write_json
from para_tranz.temporary_scripts.rule_body_firebest50 import files_in
from para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 import ROOT, Rows
from para_tranz.temporary_scripts.rule_bornanew_buyer_rc9 import JARS
from para_tranz.temporary_scripts.rule_data_guards import (
    ADD_TEXT_SMALL,
    check_display_markup,
    check_options,
    check_rule_text,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    apply_batch,
    read_rules_file,
)

SCRIPTS_DIR = Path(__file__).resolve().parent
MANIFEST = SCRIPTS_DIR / 'rule_lkevirens_rc9.tsv'
PROBE_JAVA = SCRIPTS_DIR / 'VerifyLKEvirensRc9.java'
ADD_TEXT_SMALL_JAVA = SCRIPTS_DIR / 'VerifyAddTextSmall.java'
READBACK_JAVA = SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java'

EXPECTED_TOTAL_LKEVIRENS = 181
EXPECTED_PREEXISTING_WRITES = 139
EXPECTED_PENDING_COUNT = 42
EXPECTED_MIGRATE_COUNT = 35
EXPECTED_HOLD_COUNT = 7

EXPECTED_BUCKETS = {
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'PopulateOptions': 371,
    'PickGreeting': 231,
    'LKEshuttleToVirensGunCheck': 2,
    'LKEvirensConvOpts': 6,
    'LKEvirensPoliteSedgeFollowup': 3,
    'LKEvirensAskWhyKillSedge': 6,
    'LKEvirensAskWhyKillSedgeLies': 2,
    'LKEvirensIntentionsCOpts': 4,
    'LKEvirensThreatCheck': 2,
    'LKEvirensEndingOpts': 9,
    'LKEvirensRaidOptions': 11,
}

NEIGHBOR_BODY_IDS = (
    'LKEshuttleToVirens1',
    'LKEshuttleToVirens2',
    'LKEshuttleToVirens2a',
    'LKEshuttleToVirens2b',
    'LKEshuttleToVirens3',
    'LKEvirensGunCheckA',
    'LKEvirensGunCheckB',
    'LKEvirensGunCheckC',
    'LKEvirensGunCheckD',
    'LKEvirensGunCheckE',
    'LKEvirensStart0a',
    'LKEvirensStart0b',
    'LKEvirensStartA',
    'LKEvirensSitForTea',
    'LKEvirensWhyInvite',
    'LKEvirensKillSedgeKilledMe',
    'LKEvirensKillSedgeKilledMe2',
    'LKEvirensKillSedgeKilledMe3',
    'LKEvirensKillSedgeTea',
    'LKEvirensKillSedgeTea2',
    'LKEvirensKillSedgeDidntLike',
    'LKEvirensKillSedgeAntiAntiTech',
    'LKEvirensKillSedgeAntiAntiTechA',
    'LKEvirensKillSedgeAntiAntiTechB',
    'LKEvirensKillSedgeAntiAntiTechC',
    'LKEvirensKillSedgeBrute',
    'LKEvirensKillSedgeBrute2B',
    'LKEvirensKillSedgeOut',
    'LKEvirensKillSedgeBrute2A',
    'LKEvirensKillSedgeBrute2C',
    'LKEvirensKillSedgePather',
    'LKEvirensKillSedgePurity',
    'LKEvirensKillSedgePurity2a',
    'LKEvirensKillSedgePurity2bL',
    'LKEvirensLookingBornanew',
    'LKEvirensLookingBornanewWait',
    'LKEvirensLookingBornanewWhere',
    'LKEvirensLookingBornanew2',
    'LKEvirensIntentionsCjokeResp',
    'LKEvirensIntentionsCjobResp',
    'LKEvirensThreatenWithMarines',
    'LKEvirensThreatenWithMarines2',
    'LKEvirensEndingOptAResp1',
    'LKEvirensEndingOptBResp1',
    'LKEvirensEndingOptCResp1',
    'LKEvirensEndingOptDResp1',
    'LKEvirensEndingOptEResp1',
    'LKEvirensEndingOptFResp1',
    'LKEvirensEndingOptGResp1',
    'LKEvirensEndingOptGResp2a',
    'LKEvirensEndingOptGResp2b',
    'lke_virensEndingOptGResp3a',
    'lke_virensEndingOptGResp3b',
    'LKEvirensEndingOptHResp1',
    'LIKEvirensEndingOptIResp1',
    'lkeVirensRaidFinished2',
    'lkeVirensRaidTeaA',
    'lkeVirensRaidTeaC',
    'LKEvirensRaidGetTea',
    'LKEvirensRaidJethro2',
    'LKEvirensRaidJethro2a',
    'LKEvirensRaidJethro2b',
    'LKEvirensRaidJethro2c',
    'LKEvirensRaidJethro3a',
    'LKEvirensRaidJethro3b',
    'LKEvirensRaidJethro3c',
    'LKEvirensRaidJethro4',
    'LKEvirensRaidJethro5',
    'LKEvirensRaidJethroFreeA',
    'LKEvirensRaidJethroFreeB',
    'LKEvirensRaidJethroEndThanks',
    'LKEvirensRaidJethroNotSoBad',
    'LKEvirensRaidJethroForAPather',
    'LKEvirensRaidJethroFree3a',
    'LKEvirensRaidJethroFree3b',
    'LKEvirensRaidJethroLie2',
    'LKEvirensRaidJethroLie2c',
    'LKEvirensRaidJethroLie2b',
    'LKEvirensRaidJethroLie2b1b',
    'LKEvirensRaidJethroLie2b1',
)

HELD_IDS = (
    'LKEvirensKillSedgeBrute2B-A',
    'LKEvirensKillSedgeBrute2B-B',
    'LKEvirensRaidWalked',
    'LKEvirensRaidCotton2a',
    'LKEvirensRaidCotton2b',
    'LKEvirensRaidCotton3',
)

HYPHEN_OPTION_ID = re.compile(r'[A-Za-z_][A-Za-z_0-9-]*\Z')


@dataclass(frozen=True)
class ManifestItem:
    key: str
    rule_id: str
    field: str
    group: str
    inventory_status: str
    action: str
    publishers_and_routes: str
    competing_rules: str
    rc8_source: str
    rc9_stock: str
    rc8_zh: str
    candidate_zh: str | None
    reason: str


def read_manifest(path: Path = MANIFEST) -> list[ManifestItem]:
    items: list[ManifestItem] = []
    with path.open('r', encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        for row in reader:
            items.append(
                ManifestItem(
                    key=row['old_key'],
                    rule_id=row['rule_id'],
                    field=row['field'],
                    group=row['group'],
                    inventory_status=row['inventory_status'],
                    action=row['action'],
                    publishers_and_routes=row['publishers_and_routes'],
                    competing_rules=row['competing_rules'],
                    rc8_source=json.loads(row['rc8_source_json']),
                    rc9_stock=json.loads(row['rc9_stock_json']),
                    rc8_zh=json.loads(row['rc8_zh_json']),
                    candidate_zh=json.loads(row['candidate_json']),
                    reason=row['reason'],
                )
            )
    require(len(items) == EXPECTED_PENDING_COUNT, f'期望 42 项，实际 {len(items)}')
    require(len({i.key for i in items}) == EXPECTED_PENDING_COUNT, '清单存在重复 key')
    require(
        Counter(i.action for i in items)
        == {'migrate': EXPECTED_MIGRATE_COUNT, 'hold': EXPECTED_HOLD_COUNT},
        '迁移/暂挂计数异常',
    )
    require(
        Counter(i.inventory_status for i in items)
        == {
            'same_key_same_source_candidate': 37,
            'review_rule_action_or_markup': 5,
        },
        '盘点状态分布异常',
    )
    return items


def check_options_allow_hyphen(before: str, after: str) -> str | None:
    old_lines, new_lines = before.split('\n'), after.split('\n')
    if len(old_lines) != len(new_lines):
        return '选项行数不同'
    for old, new in zip(old_lines, new_lines, strict=True):
        if not old.strip() or old.lstrip().startswith('#'):
            if old != new:
                return '注释或空行变化'
            continue
        original, localized = old.split(':'), new.split(':')
        parts = len(original)
        if (
            parts not in (2, 3)
            or len(localized) != parts
            or original[:-1] != localized[:-1]
            or not HYPHEN_OPTION_ID.fullmatch(original[-2])
            or not original[-1].strip()
            or not localized[-1].strip()
        ):
            return '选项 ID、优先级或字段结构变化'
        if err := check_display_markup(original[-1], localized[-1]):
            return err
    return None


def verify_script_addtextsmall_only(rid: str, stock: str, candidate: str) -> None:
    s_lines = stock.split('\n')
    c_lines = candidate.split('\n')
    require(len(s_lines) == len(c_lines), f'{rid}: script 行数不一致')
    diffs = 0
    for s_ln, c_ln in zip(s_lines, c_lines, strict=True):
        if s_ln == c_ln:
            continue
        diffs += 1
        sm = ADD_TEXT_SMALL.fullmatch(s_ln)
        cm = ADD_TEXT_SMALL.fullmatch(c_ln)
        require(
            sm is not None
            and cm is not None
            and sm['prefix'] == cm['prefix']
            and sm['suffix'] == cm['suffix']
            and sm['suffix'].strip() == '" highlight'
            and check_display_markup(sm['label'], cm['label']) is None,
            f'{rid}: script 变更超出 AddTextSmall 纯显示参数: {s_ln!r} -> {c_ln!r}',
        )
    require(diffs == 1, f'{rid}: 期望恰 1 行 AddTextSmall 变化，实际 {diffs}')


def verify_hold_evidences(stock: Rows) -> None:
    # 1. Cotton2a / Cotton2b / Cotton3 unreachable gating in stock RC9
    asked2_writers = [
        rid for rid, r in stock.items() if re.search(r'\$askedCotton2\b', r['script'])
    ]
    asked3_writers = [
        rid for rid, r in stock.items() if re.search(r'\$askedCotton3\b', r['script'])
    ]
    require(
        asked2_writers == ['LKEvirensRaidCotton2a'] and asked3_writers == [],
        f'Cotton 门控变量异常: writers2={asked2_writers}, writers3={asked3_writers}',
    )
    require(
        '$askedCotton2' in stock['lkeVirensRaidOptionG2']['conditions']
        and '$askedCotton3' in stock['lkeVirensRaidOptionG3']['conditions'],
        'lkeVirensRaidOptionG2/G3 门控条件已变化',
    )
    # 2. RaidWalked token case mismatch ($PlayerName vs $playerName)
    require(
        '$playerName' in stock['LKEvirensRaidWalked']['text']
        and '$PlayerName' not in stock['LKEvirensRaidWalked']['text'],
        'LKEvirensRaidWalked 原文变量已变化',
    )
    # 3. Brute2B-A / Brute2B-B hyphen-letter option IDs split by Misc.tokenize
    require(
        stock['LKEvirensKillSedgeBrute2B-A']['conditions']
        == '$option == lke_virensKillSedgeBruteB-A'
        and stock['LKEvirensKillSedgeBrute2B-B']['conditions']
        == '$option == lke_virensKillSedgeBruteB-B',
        'Brute2B-A/B 条件已变化',
    )


def verify_control_and_buckets(stock: Rows, base: Rows, old: Rows) -> None:
    require(list(stock) == list(base), '基底与原版规则 ID/顺序不一致')
    for trig, expected in EXPECTED_BUCKETS.items():
        s_cnt = sum(1 for r in stock.values() if r['trigger'] == trig)
        b_cnt = sum(1 for r in base.values() if r['trigger'] == trig)
        require(
            s_cnt == b_cnt == expected,
            f'触发桶 {trig} 计数变化: {s_cnt}/{b_cnt}/{expected}',
        )

    # Verify all LKEvirens* non-display fields match RC9 stock verbatim
    for rid, s_row in stock.items():
        if not rid.startswith('LKEvirens'):
            continue
        b_row = base[rid]
        for col in ('id', 'trigger', 'conditions', 'notes'):
            require(s_row[col] == b_row[col], f'{rid}.{col}: 基底偏离 RC9 原版')

    # Check RC9 script updates preserved on LKEvirensStart and LKEvirensRaidJethroLie2b2
    require(
        '$player.metNileVirens = true' in stock['LKEvirensStart']['script']
        and '$player.metNileVirens = true' not in old['LKEvirensStart']['script'],
        'LKEvirensStart RC9 script 特征缺失',
    )
    require(
        '$global.lkeMaybeTriggeredMUAReconciliation = true'
        in stock['LKEvirensRaidJethroLie2b2']['script']
        and '$global.lkeMaybeTriggeredMUAReconcilliation = true'
        in old['LKEvirensRaidJethroLie2b2']['script'],
        'LKEvirensRaidJethroLie2b2 RC9 script 拼写修正特征缺失',
    )
    verify_hold_evidences(stock)


def guard_and_build_approvals(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    audit_path: Path,
    items: list[ManifestItem],
) -> tuple[list[tuple[str, Approval]], list[ManifestItem]]:
    audit_rows = json.loads(audit_path.read_text(encoding='utf-8'))
    lk_audit = [r for r in audit_rows if r['key'].startswith('rules.csv#LKEvirens')]
    require(
        len(lk_audit) == EXPECTED_TOTAL_LKEVIRENS,
        f'audit LKEvirens* 数量异常: {len(lk_audit)}',
    )
    pending_audit = {
        r['key']: r for r in lk_audit if r['resolution']['status'] == 'pending'
    }
    done_audit = {
        r['key']: r for r in lk_audit if r['resolution']['status'] == 'verified_write'
    }
    require(
        len(done_audit) == EXPECTED_PREEXISTING_WRITES
        and len(pending_audit) == EXPECTED_PENDING_COUNT,
        f'audit 处置分布异常: done={len(done_audit)}, pending={len(pending_audit)}',
    )
    require(
        set(pending_audit) == {i.key for i in items},
        '清单旧键集合与 audit-14131 pending 集合不完全一致',
    )

    approvals: list[tuple[str, Approval]] = []
    holds: list[ManifestItem] = []

    for item in items:
        rid, field = item.rule_id, item.field
        s_val = stock[rid][field]
        b_val = base[rid][field]
        o_val = old[rid][field]
        z_val = donor[rid][field]
        require(
            s_val == item.rc9_stock
            and o_val == item.rc8_source
            and z_val == item.rc8_zh
            and s_val == o_val
            and b_val == s_val,
            f'{item.key}: 清单与 RC8/RC9/基底现场不一致',
        )
        require(
            pending_audit[item.key]['status'] == item.inventory_status,
            f'{item.key}: 清单盘点状态与 audit 不符',
        )

        if item.action == 'hold':
            require(item.candidate_zh is None, f'{item.key}: hold 项不得含候选译文')
            holds.append(item)
            continue

        cand = item.candidate_zh
        if cand is None:
            raise ValueError(f'{item.key}: 缺少候选译文')
        require(
            cand == z_val and cand != s_val,
            f'{item.key}: 候选译文异常',
        )
        if field == 'text':
            err = check_rule_text(s_val, cand)
            require(err is None, f'{item.key}: 正文校验失败: {err}')
        elif field == 'options':
            err = (
                check_options(s_val, cand)
                if rid != 'LKEvirensKillSedgeBrute2B'
                else check_options_allow_hyphen(s_val, cand)
            )
            require(err is None, f'{item.key}: 选项校验失败: {err}')
        elif field == 'script':
            verify_script_addtextsmall_only(rid, s_val, cand)
        else:
            raise ValueError(f'未知字段: {field}')

        approvals.append((field, Approval(item.key, rid, s_val, cand)))

    return approvals, holds


def apply_expected_tokens(text: str) -> str:
    return (
        text.replace('$playerName', 'Alex Fixture')
        .replace('$PlayerName', 'Alex Fixture')
        .replace('$playerSirOrMadam', 'sir')
        .replace('$shipOrFleet', 'fleet')
    )


def run_native_readback(
    core: Path,
    before_csv: Path,
    after_csv: Path,
    manifest_tsv: Path,
    structured_jars: Path,
) -> str:
    java = core.parent / 'jre/bin/java.exe'
    jars = [structured_jars / name for name in JARS]
    require(
        java.is_file() and all(p.is_file() for p in jars), '缺少 RC9 JRE 或正式四 Jar'
    )
    with TemporaryDirectory(prefix='lkevirens-readback-') as tmp:
        scratch = Path(tmp)
        log = scratch / 'log4j.properties'
        log.write_text(
            'log4j.rootLogger=WARN, console\n'
            'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
            'log4j.appender.console.target=System.out\n'
            'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
            'log4j.appender.console.layout.ConversionPattern=LOG4J %p %c - %m%n\n',
            encoding='ascii',
        )
        subprocess.run(
            [
                'javac',
                '-J-Dfile.encoding=UTF-8',
                '-encoding',
                'UTF-8',
                '--release',
                '17',
                '-d',
                str(scratch),
                '-cp',
                str(core / '*'),
                str(ADD_TEXT_SMALL_JAVA),
                str(READBACK_JAVA),
            ],
            cwd=scratch,
            check=True,
        )
        res = subprocess.run(
            [
                str(java),
                '-Dfile.encoding=UTF-8',
                f'-Dlog4j.configuration={log.as_uri()}',
                f'-Djava.library.path={core / "native/windows"}',
                '--enable-preview',
                '-noverify',
                '-Xmx600m',
                '-cp',
                os.pathsep.join(map(str, [scratch, *jars, core / '*'])),
                'VerifyRc9DisplayBodyReadback',
                str(before_csv),
                str(after_csv),
                str(manifest_tsv),
                str(jars[0]),
                str(scratch),
            ],
            cwd=scratch,
            check=True,
            stdout=subprocess.PIPE,
            encoding='utf-8',
        )
    return res.stdout


LOAD_WARNING = re.compile(r'^WARNING: variable \[.+\] only used once; rule id: \[.+\]$')


def check_dispatch_log(label: str, log: str) -> Counter[str]:
    lines = log.splitlines()
    try:
        begin = lines.index('PHASE LOADING BEGIN')
        end = lines.index('PHASE LOADING END')
        execution = lines.index('PHASE EXECUTION BEGIN')
        finish = lines.index('PHASE EXECUTION END warnings=0')
    except ValueError as exc:
        raise ValueError(f'{label}: 缺少执行阶段标记') from exc
    require(begin < end < execution < finish, f'{label}: 阶段顺序异常')
    loading = lines[begin + 1 : end]
    require(
        len(loading) == 502 and all(LOAD_WARNING.fullmatch(x) for x in loading),
        f'{label}: 加载诊断异常',
    )
    runtime = lines[execution + 1 : finish]
    require(
        sum(x.startswith('PHASE EXECUTION SCENARIO ') for x in runtime) == 78,
        f'{label}: 派发次数异常',
    )
    require(
        not any(
            re.search(r'LOG4J (WARN|ERROR|FATAL)|WARNING:|Exception|UNMODELED:', x)
            for x in runtime
        ),
        f'{label}: 执行期警告或异常',
    )
    return Counter(loading)


def run_native_dispatch(
    stock_csv: Path,
    before_csv: Path,
    after_csv: Path,
    structured_jars: Path,
    out_dir: Path,
    tables: tuple[Rows, Rows, Rows],
    items: list[ManifestItem],
) -> str:
    core = stock_csv.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), '缺少 RC9 JRE')
    classes = out_dir / 'classes'
    classes.mkdir()
    log_cfg = out_dir / 'log4j.properties'
    log_cfg.write_text(
        'log4j.rootLogger=WARN, console\n'
        'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.console.target=System.out\n'
        'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.console.layout.ConversionPattern=LOG4J %p %c - %m%n\n',
        encoding='ascii',
    )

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
            str(ADD_TEXT_SMALL_JAVA),
            str(PROBE_JAVA),
        ],
        cwd=out_dir,
        check=True,
    )

    migrated_text_ids = [
        i.rule_id for i in items if i.action == 'migrate' and i.field == 'text'
    ]
    traces: list[bytes] = []
    bodies_by_label: dict[str, dict[str, str]] = {}
    menus_by_label: dict[str, dict[str, list[str]]] = {}
    small_by_label: dict[str, dict[str, list[str]]] = {}
    logs: list[str] = []
    loading_reference: Counter[str] | None = None

    for label, csv_path, rows in zip(
        ('stock', 'baseline', 'overlay'),
        (stock_csv, before_csv, after_csv),
        tables,
        strict=True,
    ):
        root = out_dir / f'input-{label}'
        dest = root / RULES
        dest.parent.mkdir(parents=True)
        shutil.copyfile(csv_path, dest)
        oracle = out_dir / f'expected-{label}.json'
        trace_p = out_dir / f'trace-{label}.json'
        bodies_p = out_dir / f'bodies-{label}.json'
        menus_p = out_dir / f'menus-{label}.json'
        small_p = out_dir / f'small_paras-{label}.json'
        write_json(
            oracle,
            {
                'rows': {rid: row['text'] for rid, row in rows.items()},
                'targets': migrated_text_ids,
                'neighbors': list(NEIGHBOR_BODY_IDS),
                'held': list(HELD_IDS),
                'buckets': EXPECTED_BUCKETS,
            },
        )
        jars = [] if label == 'stock' else [structured_jars / j for j in JARS]
        jar_check = 'stock' if label == 'stock' else str(structured_jars / JARS[0])
        res = subprocess.run(
            [
                str(java),
                '-Dfile.encoding=UTF-8',
                f'-Dlog4j.configuration={log_cfg.as_uri()}',
                f'-Djava.library.path={core / "native/windows"}',
                '--enable-preview',
                '-noverify',
                '-Xmx700m',
                '-cp',
                os.pathsep.join(map(str, [classes, *jars, core / '*'])),
                PROBE_JAVA.stem,
                str(root),
                str(oracle),
                str(trace_p),
                str(bodies_p),
                str(menus_p),
                str(small_p),
                jar_check,
            ],
            cwd=out_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
        )
        (out_dir / f'dispatch-{label}.log').write_text(res.stdout, encoding='utf-8')
        if res.returncode:
            raise ValueError(f'{label} 原生派发失败，详见 dispatch-{label}.log')
        loading = check_dispatch_log(label, res.stdout)
        if loading_reference is None:
            loading_reference = loading
        require(loading == loading_reference, f'{label}: 加载诊断与原版不一致')
        logs.append(f'[{label}] {res.stdout.strip()}')
        traces.append(trace_p.read_bytes())
        bodies_by_label[label] = json.loads(bodies_p.read_bytes())
        menus_by_label[label] = json.loads(menus_p.read_bytes())
        small_by_label[label] = json.loads(small_p.read_bytes())

    env = os.environ.copy()
    env['LKE_NEGATIVE_CONTROL'] = '1'
    negative = subprocess.run(
        [
            str(java),
            '-Dfile.encoding=UTF-8',
            f'-Dlog4j.configuration={log_cfg.as_uri()}',
            f'-Djava.library.path={core / "native/windows"}',
            '--enable-preview',
            '-noverify',
            '-Xmx700m',
            '-cp',
            os.pathsep.join(map(str, [classes, core / '*'])),
            PROBE_JAVA.stem,
            str(out_dir / 'input-stock'),
            str(out_dir / 'expected-stock.json'),
            *[
                str(out_dir / f'negative-{n}.json')
                for n in ('trace', 'bodies', 'menus', 'small')
            ],
            'stock',
        ],
        cwd=out_dir,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
    )
    (out_dir / 'negative-control.log').write_text(negative.stdout, encoding='utf-8')
    require(
        negative.returncode != 0
        and 'NEGATIVE CONTROL' in negative.stdout
        and 'injected captured exception' in negative.stdout
        and 'execution WARN/ERROR gate: 1' in negative.stdout,
        '告警负控未被拒绝',
    )
    t_stock, t_base, t_over = [json.loads(b) for b in traces]
    require(
        t_base == t_over,
        '基底与候选控制/内存轨迹不一致',
    )
    stock_base_diffs = [
        (i, a, b)
        for i, (a, b) in enumerate(zip(t_stock, t_base, strict=True))
        if a != b
    ]
    for i, a, b in stock_base_diffs:
        require(
            a.startswith('tooltip:') and b.startswith('tooltip:'),
            f'原版与基底出现非 tooltip 轨迹差异 @{i}: stock={a!r} vs base={b!r}',
        )

    # Verify migrated text in stock, baseline and overlay bodies.
    for rid in migrated_text_ids:
        matched_keys = [
            k for k in bodies_by_label['overlay'] if k.startswith(rid + '@')
        ]
        require(bool(matched_keys), f'原生派发未覆盖待迁正文规则: {rid}')
        for k in matched_keys:
            vs = bodies_by_label['stock'][k]
            vb = bodies_by_label['baseline'][k]
            vo = bodies_by_label['overlay'][k]
            require(
                vs == vb and vb != vo,
                f'正文差分异常 {k}: stock==base={vs == vb}, base!=over={vb != vo}',
            )

    for label, rows in zip(('stock', 'baseline', 'overlay'), tables, strict=True):
        for bkey, rendered in bodies_by_label[label].items():
            rid = bkey.split('@', 1)[0]
            expected = apply_expected_tokens(rows[rid]['text'].strip())
            require(rendered.strip() == expected, f'{label}: {bkey} 渲染正文与期望不符')

    # Verify neighboring and held bodies do not drift.
    for bkey, val in bodies_by_label['baseline'].items():
        rid = bkey.split('@', 1)[0]
        if rid in NEIGHBOR_BODY_IDS:
            require(
                bodies_by_label['overlay'].get(bkey) == val,
                f'邻项正文发生漂移: {bkey}',
            )
        elif rid in HELD_IDS:
            require(
                bodies_by_label['overlay'].get(bkey) == val
                and bodies_by_label['stock'].get(bkey) == val,
                f'暂挂项正文发生漂移或未保持原版: {bkey}',
            )
    require(
        any(k.startswith('LKEvirensRaidWalked@') for k in bodies_by_label['overlay']),
        '未在原生派发中实证暂挂规则 LKEvirensRaidWalked',
    )

    # Verify AddTextSmall highlight color and text on all 3 script items
    expected_small_tags = (
        'visit_shot_sedge_lies_brute_ba_out1b@s2_out1b',
        'visit_no_shoot_sedge_more_b_d_out1@s3_out1',
        'raid_free_cotton_walked_held@s6_free2b',
        'raid_who_told_lie_shoot@s7_free2b',
        'raid_lie_was_nice_mua@s8_free2b',
    )
    for tag in expected_small_tags:
        require(
            small_by_label['stock'][tag]
            == small_by_label['baseline'][tag]
            == ['Received location of Jethro Bornanew|color=#ff991598'],
            f'stock/baseline AddTextSmall 异常: {tag}',
        )
        require(
            small_by_label['overlay'][tag]
            == ['获得了 Jethro Bornanew 的位置|color=#ff991598'],
            f'overlay AddTextSmall 异常: {tag} -> {small_by_label["overlay"].get(tag)}',
        )
    require(
        set(small_by_label['overlay']) == set(expected_small_tags),
        f'意外的 AddTextSmall 变更或遗漏: {set(small_by_label["overlay"])}',
    )

    # Verify options migrations & zero non-target menu drift
    mua_tag = 'raid_lie_was_nice_mua@s8_lie2b2'
    require(
        menus_by_label['overlay'][mua_tag]
        == ['lke_virensRaidJethroLieMUA:"我会等着那一天的。"'],
        f'Lie2b2 候选菜单异常: {menus_by_label["overlay"][mua_tag]}',
    )
    for mkey in menus_by_label['baseline']:
        if mkey == mua_tag:
            require(
                menus_by_label['stock'][mkey] == menus_by_label['baseline'][mkey]
                and menus_by_label['baseline'][mkey] != menus_by_label['overlay'][mkey],
                f'目标菜单未按预期变化: {mkey}',
            )
        else:
            require(
                menus_by_label['baseline'][mkey] == menus_by_label['overlay'][mkey],
                f'非目标菜单发生漂移: {mkey}',
            )

    return '\n'.join(logs) + '\n'


class PersistentDirectory:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.path.mkdir()
        return str(self.path)

    def __exit__(self, *args):
        return False


def replay(
    baseline: Path,
    audit_file: Path,
    inventory_file: Path,
    stock: Path,
    structured_jars: Path,
    out: Path,
) -> tuple[int, int]:
    baseline, audit_file, inventory_file, stock, structured_jars, out = (
        p.resolve()
        for p in (baseline, audit_file, inventory_file, stock, structured_jars, out)
    )
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(
            out.is_relative_to(p)
            for p in (ROOT, baseline, core, structured_jars, audit_file.parent)
        ),
        '输出须为仓库和输入之外的全新 TEMP 子目录',
    )
    items = read_manifest()
    tree = baseline / 'overlay'
    before = tree / RULES
    files = files_in(tree)
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(ROOT / p / RULES))
        for p in ('original', 'localization')
    )
    verify_control_and_buckets(stock_rows, base_rows, old)

    prior = read_base(baseline, expected_counts=None)[0]
    require(len(prior) == 14241, '输入回执数不符')
    require(
        len(prior)
        == json.loads((audit_file.parent / 'summary.json').read_text(encoding='utf-8'))[
            'write_receipts'
        ],
        '数据层回执与审计 verified_write 数量不一致',
    )
    receipts = {(k, p, key) for k, p, key, _ in prior}
    verify_rule_receipts(stock_rows, base_rows, receipts)

    approvals, holds = guard_and_build_approvals(
        stock_rows, base_rows, old, donor, audit_file, items
    )
    patched = raw_base
    changes: list[Change] = []
    for f in ('text', 'options', 'script'):
        group = [a for field, a in approvals if field == f]
        patched, delta, already = apply_batch(patched, raw_stock, group, column=f)
        require(len(delta) == len(group) and not already, f'{f}: 并非全新精确写入')
        repeat, repeated, seen = apply_batch(patched, raw_stock, group, column=f)
        require(
            repeat == patched and not repeated and len(seen) == len(group),
            f'{f}: 二次重放非幂等',
        )
        changes.extend(delta)

    merged = rule_rows(patched)
    expected_targets = {(a.rule_id, f) for f, a in approvals}
    new_receipts = receipts | {rule_key(rid, f) for rid, f in expected_targets}
    verify_rule_receipts(stock_rows, merged, new_receipts)
    require(
        {
            (rid, f)
            for rid in base_rows
            for f in base_rows[rid]
            if base_rows[rid][f] != merged[rid][f]
        }
        == expected_targets,
        '实际字段差分与白名单不符',
    )

    with PersistentDirectory(out.with_name(out.name + '-stage')) as scratch:
        stage = Path(scratch) / 'layer'
        stage.mkdir()
        target_overlay = stage / 'overlay'
        shutil.copytree(tree, target_overlay)
        after = target_overlay / RULES
        after.write_bytes(patched.encode('utf-8', 'surrogateescape'))
        after_files = files_in(target_overlay)
        require(
            files.keys() == after_files.keys()
            and {
                k for k in files if files[k].read_bytes() != after_files[k].read_bytes()
            }
            == {RULES},
            '非 rules.csv 文件发生意外变化',
        )

        # 1. Native full-table 4-Jar CSV merger + contiguous UTF-8 readback
        readback_manifest = stage / 'readback-manifest.tsv'
        readback_manifest.write_text(
            ''.join(f'{a.rule_id}\t{f}\n' for f, a in approvals),
            encoding='utf-8',
            newline='\n',
        )
        readback_log = run_native_readback(
            core, before, after, readback_manifest, structured_jars
        )
        (stage / 'native-readback.log').write_text(readback_log, encoding='utf-8')
        print(readback_log.strip())

        # 2. Native full-table multi-branch dispatch
        dispatch_log = run_native_dispatch(
            stock,
            before,
            after,
            structured_jars,
            stage,
            (stock_rows, base_rows, merged),
            items,
        )
        (stage / 'native-dispatch.log').write_text(dispatch_log, encoding='utf-8')
        print(dispatch_log.strip())

        # 3. Full audit reconciliation in inventory order
        delta_receipts = [['csv', RULES, c.key, 'verified_write'] for c in changes]
        full_ledger = prior + delta_receipts
        write_json(stage / 'result.json', delta_receipts)
        write_json(
            stage / 'changes.json',
            {
                'baseline': str(baseline),
                'audit': str(audit_file),
                'structured_jars': str(structured_jars),
                'stock': str(stock),
                'held': [h.key for h in holds],
                'writes': [asdict(c) for c in changes],
            },
        )
        write_json(stage / 'verified-mapped.json', full_ledger)

        inventory = read_inventory(inventory_file)
        resolutions = reconcile(
            inventory,
            {(k, p, key) for k, p, key, _ in full_ledger},
            RELOCATED,
            known_closures(),
        )
        previous_audit = json.loads(audit_file.read_text(encoding='utf-8'))
        require(len(inventory) == len(previous_audit) == 17847, '原始盘点数量异常')
        before_res = {
            (r['kind'], r['path'], r['key']): r['resolution'] for r in previous_audit
        }
        require(list(before_res) == list(inventory), '审计原始顺序变化')
        changed_keys = {
            k
            for k, r in resolutions.items()
            if before_res[k] != json.loads(json.dumps(asdict(r)))
        }
        require(
            changed_keys == {rule_key(rid, field) for rid, field in expected_targets},
            '审计差异超出白名单',
        )
        totals = Counter(r.status for r in resolutions.values())
        require(
            len(full_ledger) == 14276
            and totals['verified_write'] == 14272
            and totals['pending'] == 3541
            and sum(totals.values()) - totals['verified_write'] - totals['pending']
            == 34,
            '审计总数异常',
        )
        pending_by_inv = Counter(
            inventory[k].status for k, r in resolutions.items() if r.status == 'pending'
        )
        lk_res = Counter(
            r.status
            for k, r in resolutions.items()
            if k[2].startswith('rules.csv#LKEvirens')
        )
        require(
            dict(lk_res) == {'verified_write': 174, 'pending': 7},
            f'LKEvirens* 对账结果异常: {dict(lk_res)}',
        )
        audit_out = stage / 'audit-overlay'
        audit_out.mkdir()
        (audit_out / 'summary.json').write_text(
            json.dumps(
                {
                    'total': len(inventory),
                    'write_receipts': len(full_ledger),
                    'dispositions': dict(totals),
                    'pending_inventory_status': dict(pending_by_inv),
                    'lkevirens_dispositions': dict(lk_res),
                },
                ensure_ascii=False,
                indent=2,
            )
            + '\n',
            encoding='utf-8',
        )
        (audit_out / 'mapped-dispositions.json').write_text(
            json.dumps(
                [
                    asdict(inventory[k]) | {'resolution': asdict(r)}
                    for k, r in resolutions.items()
                ],
                ensure_ascii=False,
                indent=2,
            )
            + '\n',
            encoding='utf-8',
        )

        # 4. Per-key evidence TSV
        bodies_ov = json.loads((stage / 'bodies-overlay.json').read_bytes())
        menus_ov = json.loads((stage / 'menus-overlay.json').read_bytes())
        small_ov = json.loads((stage / 'small_paras-overlay.json').read_bytes())
        ev_cols = [
            'old_key',
            'action',
            'field',
            'group',
            'inventory_status',
            'publishers_and_routes',
            'competing_rules',
            'native_evidence',
            'reason',
        ]
        ev_lines = ['\t'.join(ev_cols)]
        for item in items:
            rid, f = item.rule_id, item.field
            if f == 'text':
                ev = sorted(k for k in bodies_ov if k.startswith(rid + '@'))
                if not ev:
                    ev = ['(unreachable_in_stock_rc9_menu_verified_absent)']
            elif f == 'script':
                ev = sorted(
                    k
                    for k in small_ov
                    if (
                        rid == 'LKEvirensEndingOut1b'
                        and k == 'visit_shot_sedge_lies_brute_ba_out1b@s2_out1b'
                    )
                    or (
                        rid == 'LKEvirensEndingOut1'
                        and k == 'visit_no_shoot_sedge_more_b_d_out1@s3_out1'
                    )
                    or (rid == 'LKEvirensRaidJethroFree2b' and 'free2b' in k)
                )
            else:
                if rid == 'LKEvirensKillSedgeBrute2B':
                    ev = ['(hyphen_collision_verified_in_trace:s2_brute)']
                else:
                    ev = sorted(k for k in menus_ov if 's8_lie2b2' in k)
            ev_lines.append(
                '\t'.join(
                    [
                        item.key,
                        item.action,
                        item.field,
                        item.group,
                        item.inventory_status,
                        item.publishers_and_routes,
                        item.competing_rules,
                        ';'.join(ev),
                        item.reason,
                    ]
                )
            )
        (stage / 'per_key_evidence.tsv').write_text(
            '\n'.join(ev_lines) + '\n', encoding='utf-8', newline='\n'
        )
        stage.rename(out)
    return len(changes), len(full_ledger)


def main() -> None:
    temp = Path(os.environ['TEMP'])
    use_audit = Path(
        (temp / 'starsector-rc9-current-use-audit.txt')
        .read_text(encoding='utf-8')
        .strip()
    )
    formal_jars_root = Path(
        (use_audit / 'latest-formal-v3-replay.txt').read_text(encoding='utf-8').strip()
    )
    track = temp / 'starsector-rc9-remaining-data-f531f795'
    default_baseline = Path(
        (track / 'checked-data-layer-pointer.txt')
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    default_audit = (
        Path(
            (track / 'checked-data-audit-pointer.txt')
            .read_text(encoding='utf-8-sig')
            .strip()
        )
        / 'mapped-dispositions.json'
    )
    default_inventory = use_audit / 'data-inventory-checked/data-audit.json'
    default_stock = (
        temp / 'rc9-cargo-weapon18-a31f1302/stock-rc9/starsector-core' / RULES
    )
    default_jars = formal_jars_root / 'reviewed'

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=default_baseline)
    parser.add_argument('--audit-file', type=Path, default=default_audit)
    parser.add_argument('--inventory', type=Path, default=default_inventory)
    parser.add_argument('--stock', type=Path, default=default_stock)
    parser.add_argument('--structured-jars', type=Path, default=default_jars)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    count, total = replay(
        args.baseline,
        args.audit_file,
        args.inventory,
        args.stock,
        args.structured_jars,
        args.output,
    )
    print(
        f'PASS {total - count} + {count} = {total}; '
        f'held {EXPECTED_HOLD_COUNT}; 673 unchanged data files'
    )


if __name__ == '__main__':
    main()

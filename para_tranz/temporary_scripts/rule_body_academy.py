"""Replay 33 reviewed RC9 Academy rule bodies from the merged RC9 data layer."""

import argparse
import csv
import json
import re
import shutil
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import (
    BORNANEW_OPTION_GATE,
    BORNANEW_TRIGGER,
    CONDITION,
    OPTION_ID,
    bornanew_literal_text,
    check_options,
    fire_all_option_layout,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    Change,
    apply_batch,
    read_option_manifest,
    read_rules_file,
)
from para_tranz.temporary_scripts.rule_relationship_body_batch import (
    read_approvals as read_relationship_approvals,
)

MANIFEST = Path(__file__).with_name('rule_body_academy_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_body_academy_routes_rc9.json')
TRANSACTION = Path(__file__).with_name('rule_options_transaction_rc9.tsv')
COLUMNS = ['old_key', 'rc9_original_json', 'rc8_translation_json']
KEY = re.compile(r'rules\.csv#([A-Za-z_][A-Za-z_0-9]*)\$text\Z')
WORD = re.compile(r'[A-Za-z_][A-Za-z_0-9]*')
FIELDS = ('trigger', 'conditions', 'script', 'options')
BUCKET_SIZE = 6546
PREFIX_COUNT = 60
BATCH_SIZE = 33
BASE_SIZE = 13_260
BASE_RULES = {'options': 5111, 'text': 2935, 'script': 127}
LOAN = 'ttli_noRepaymentMessageMajor'
LOAN_PREFIX = ['CallEvent $global.ttli_unpaidEventRef isMajorLoan']
FALLBACKS = {'GAFCSiyavongStonewall1', 'GAFCSiyavongStonewall1mem'}


class Witness(TypedDict):
    entries: dict[str, list[str]]
    producers: dict[str, list[str]]
    leaves: dict[str, list[str]]
    ambient: dict[str, list[str]]
    native_gate_exceptions: dict[str, list[str]]


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    approvals: list[Approval] = []
    seen: set[str] = set()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('学院正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('学院正文白名单列数不符')
            key, source, localized = row
            gate = KEY.fullmatch(key)
            if not gate or key in seen:
                raise ReviewRequired(f'{key}：学院正文键无效或重复')
            en, zh = json.loads(source), json.loads(localized)
            if not isinstance(en, str) or not isinstance(zh, str):
                raise ReviewRequired(f'{key}：白名单内容必须为 JSON 字符串')
            approvals.append(Approval(key, gate[1], en, zh))
            seen.add(key)
    if len(approvals) != BATCH_SIZE:
        raise ReviewRequired(f'学院正文白名单须恰含 {BATCH_SIZE} 条')
    return approvals


def read_witness(path: Path = WITNESS) -> Witness:
    return json.loads(path.read_text(encoding='utf-8'))


def predicates(row: dict[str, str]) -> list[str]:
    return [
        s
        for line in row['conditions'].splitlines()
        if (s := line.strip()) and not s.startswith('#')
    ]


def full_bucket(
    stock: dict[str, dict[str, str]],
    baseline: dict[str, dict[str, str]],
    proof: Witness,
) -> dict[str, list[str]]:
    def index(rows: dict[str, dict[str, str]]) -> list[tuple[str, str]]:
        return [
            (rid, row['conditions'])
            for rid, row in rows.items()
            if row['trigger'] == BORNANEW_TRIGGER
        ]

    # Compare the complete ordered bucket, not only the approved rules.
    complete = index(stock)
    if len(complete) != BUCKET_SIZE or complete != index(baseline):
        raise ReviewRequired('原版与合并层的完整 DialogOptionSelected 桶不匹配')

    options: dict[str, list[str]] = defaultdict(list)
    ambient: set[str] = set()
    odd: set[str] = set()
    prefix_count = 0
    for rid, _ in complete:
        conditions = predicates(stock[rid])
        matches = [
            (i, m[1])
            for i, c in enumerate(conditions)
            if (m := BORNANEW_OPTION_GATE.fullmatch(c))
        ]
        if not matches and rid in FALLBACKS:
            pos = len(conditions)
            ambient.add(rid)
        elif len(matches) == 1:
            pos, literal = matches[0]
            if not OPTION_ID.fullmatch(literal):
                spelling = proof['native_gate_exceptions'].get(rid)
                if spelling is None or spelling[0] != literal:
                    raise ReviewRequired(f'{rid}：出现未核实的原版选项词法')
                literal = spelling[1]
                odd.add(rid)
            options[literal].append(rid)
        else:
            raise ReviewRequired(f'{rid}：出现未知无门槛规则或多重选项门槛')

        prefix = conditions[:pos]
        prefix_count += len(prefix)
        if rid == LOAN and prefix == LOAN_PREFIX:
            ambient.add(rid)
        elif not all(CONDITION.fullmatch(c) for c in prefix):
            raise ReviewRequired(f'{rid}：选项门槛前出现未知可执行条件')
    if (
        ambient != FALLBACKS | {LOAN}
        or odd != proof['native_gate_exceptions'].keys()
        or prefix_count != PREFIX_COUNT
    ):
        raise ReviewRequired('完整桶的前置条件、拦截器或原版选项词法边界漂移')
    return options


def option_witnesses(
    stock: dict[str, dict[str, str]],
    baseline: dict[str, dict[str, str]],
    witnesses: dict[str, list[str]],
) -> None:
    for rid, shape in witnesses.items():
        original, current = stock.get(rid, {}), baseline.get(rid, {})
        layout = fire_all_option_layout(shape[-1])
        if (
            [original.get(k) for k in FIELDS] != shape
            or [current.get(k) for k in FIELDS[:-1]] != shape[:-1]
            or 'options' not in current
            or not layout
            or fire_all_option_layout(current['options']) != layout
            or check_options(shape[-1], current['options'])
        ):
            raise ReviewRequired(f'{rid}：核准的原版路由或合并选项结构漂移')


def publishers(
    rows: dict[str, dict[str, str]],
    gates: set[str],
) -> dict[str, set[str]]:
    published = {gate: set() for gate in gates}
    for rid, row in rows.items():
        if gates.intersection(WORD.findall(row['script'])):
            raise ReviewRequired(f'{rid}：学院入口选项新增了脚本引用')
        for line in row['options'].strip().split('\n'):
            if line.lstrip().startswith('#'):
                continue
            # RC9 takes ID from field 0 for two fields, or field 1 after
            # the priority otherwise. Even an unverified priority is a candidate.
            parts = line.rstrip(':').split(':')
            if len(parts) >= 2:
                candidate = parts[0 if len(parts) == 2 else 1]
                if candidate in gates:
                    published[candidate].add(rid)
    return published


def verify_routes(
    stock: dict[str, dict[str, str]],
    baseline: dict[str, dict[str, str]],
    approvals: list[Approval],
    proof: Witness,
) -> None:
    entries = proof['entries']
    if len(approvals) != BATCH_SIZE or {a.rule_id for a in approvals} != entries.keys():
        raise ReviewRequired('学院名单与路由证据的入口不一致')
    routes = full_bucket(stock, baseline, proof)
    option_witnesses(
        stock, baseline, proof['producers'] | proof['leaves'] | proof['ambient']
    )

    # The only non-option-scoped winners, and the only command before an option gate.
    if proof['ambient'].keys() != FALLBACKS | {LOAN}:
        raise ReviewRequired('学院正文同桶兜底或贷款条件证据缺失')
    if any(
        not stock[r]['text'].strip() or not baseline[r]['text'].strip()
        for r in FALLBACKS
    ):
        raise ReviewRequired('无选项门槛兜底正文缺失')

    gates = {pair[0] for pair in entries.values()}
    if len(gates) != BATCH_SIZE or not all(OPTION_ID.fullmatch(g) for g in gates):
        raise ReviewRequired('学院入口必须各有一个独立的字面选项 ID')
    expected_publishers: dict[str, set[str]] = {gate: set() for gate in gates}
    for rid, witness in proof['producers'].items():
        layout = fire_all_option_layout(witness[-1])
        if not layout:
            raise ReviewRequired(f'{rid}：原版选项发布证据无法复读')
        for gate, _ in layout:
            if gate in gates:
                expected_publishers[gate].add(rid)
    if not all(expected_publishers.values()) or any(
        publishers(rows, gates) != expected_publishers for rows in (stock, baseline)
    ):
        raise ReviewRequired('原版或合并层的学院选项发布者漂移')

    expected_leaves: dict[str, set[str]] = defaultdict(set)
    for rid in proof['leaves']:
        row = stock[rid]
        conditions = predicates(row)
        gate = BORNANEW_OPTION_GATE.fullmatch(conditions[0]) if conditions else None
        if (
            not gate
            or row['trigger'] != BORNANEW_TRIGGER
            or row['script']
            or not row['text'].strip()
            or not baseline[rid]['text'].strip()
            or not all(CONDITION.fullmatch(c) for c in conditions)
            or not fire_all_option_layout(row['options'])
        ):
            raise ReviewRequired(f'{rid}：学院后继须仅追加正文并发布选项')
        expected_leaves[gate[1]].add(rid)
    if (
        len(expected_leaves) != 13
        or gates & expected_leaves.keys()
        or {dest for _, dest in entries.values()} != expected_leaves.keys()
    ):
        raise ReviewRequired('学院后继目标数或作用域不符')

    for rid, (gate, dest) in entries.items():
        expected = [
            BORNANEW_TRIGGER,
            f'$option == {gate}',
            f'$option = {dest} 0\nFireBest {BORNANEW_TRIGGER}',
            '',
        ]
        if any(
            [rows.get(rid, {}).get(k) for k in FIELDS] != expected
            for rows in (stock, baseline)
        ):
            raise ReviewRequired(f'{rid}：原版或合并层的学院入口/本地派发漂移')
        if (
            routes.get(gate) != [rid]
            or set(routes.get(dest, ())) != expected_leaves[dest]
        ):
            raise ReviewRequired(f'{rid}：学院入口或后继选项存在未知候选')


def apply_academy(
    baseline: str,
    stock: str,
    original: str,
    localized: str,
    approvals: list[Approval],
    proof: Witness,
) -> tuple[str, list[Change]]:
    base, vanilla, old, zh = map(rule_rows, (baseline, stock, original, localized))
    verify_routes(vanilla, base, approvals, proof)
    for a in approvals:
        row = vanilla[a.rule_id]
        before, translated = old.get(a.rule_id, {}), zh.get(a.rule_id, {})
        if (
            not bornanew_literal_text(a.source)
            or not bornanew_literal_text(a.translation)
            or a.source == a.translation
            or a.source != before.get('text')
            or a.translation != translated.get('text')
            or any(
                row[k] != before.get(k) or row[k] != translated.get(k) for k in FIELDS
            )
        ):
            raise ReviewRequired(f'{a.key}：仅批准稳定入口的单段字面旧译')
    patched, changes, already = apply_batch(baseline, stock, approvals, column='text')
    if already or len(changes) != BATCH_SIZE:
        raise ReviewRequired('学院正文已有写入或变更数不符')
    return patched, changes


def merge_ledger(
    previous: list[list[str]],
    approvals: list[Approval],
    *,
    baseline_count: int = BASE_SIZE,
) -> tuple[list[list[str]], list[list[str]]]:
    if baseline_count < BASE_SIZE:
        raise ReviewRequired(f'基线条数不得低于 {BASE_SIZE:,}')
    if len(previous) != baseline_count or any(
        len(row) != 4 or row[3] != 'verified_write' for row in previous
    ):
        raise ReviewRequired(f'须使用 {baseline_count:,} 条完整合并台账')
    keys = {(row[1], row[2]) for row in previous}
    counts = Counter(row[2].rpartition('$')[2] for row in previous if row[1] == RULES)
    if len(keys) != baseline_count or counts != BASE_RULES:
        raise ReviewRequired('合并台账重复或规则字段计数漂移')
    prior = [*read_relationship_approvals(), *read_option_manifest(TRANSACTION)]
    if any((RULES, a.key) not in keys for a in prior):
        raise ReviewRequired('合并台账缺少已写的势力关系或交易选项')
    excluded = {a.rule_id for a in prior}
    if any(a.rule_id in excluded or (RULES, a.key) in keys for a in approvals):
        raise ReviewRequired('学院正文与既有写入有交叠')
    delta = [['csv', RULES, a.key, 'verified_write'] for a in approvals]
    return delta, previous + delta


def write_academy_batch(
    baseline: Path,
    stock: Path,
    output: Path,
    *,
    baseline_count: int = BASE_SIZE,
    original: Path = Path('original'),
    localized: Path = Path('localization'),
) -> tuple[int, int]:
    baseline, stock, output, original, localized = (
        p.resolve() for p in (baseline, stock, output, original, localized)
    )
    temp = Path(gettempdir()).resolve()
    inputs = (
        baseline,
        stock.parent,
        original,
        localized,
        Path(__file__).resolve().parents[2],
    )
    if (
        output == temp
        or not output.is_relative_to(temp)
        or output.exists()
        or any(output.is_relative_to(p) for p in inputs)
    ):
        raise ReviewRequired('输出须在仓库及输入树外、指向尚不存在的 TEMP 目录')
    approvals = read_approvals()
    previous = json.loads(
        (baseline / 'verified-mapped.json').read_text(encoding='utf-8')
    )
    delta, ledger = merge_ledger(previous, approvals, baseline_count=baseline_count)
    patched, changes = apply_academy(
        read_rules_file(baseline / 'overlay' / RULES),
        read_rules_file(stock),
        read_rules_file(original / RULES),
        read_rules_file(localized / RULES),
        approvals,
        read_witness(),
    )
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(baseline / 'overlay', output / 'overlay')
    (output / 'overlay' / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger),
        (
            'changes.json',
            {
                'baseline': str(baseline),
                'stock': str(stock),
                'writes': [asdict(c) for c in changes],
            },
        ),
    ):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), len(ledger)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--baseline', required=True, type=Path, help='含完整台账的合并层'
    )
    parser.add_argument(
        '--baseline-count',
        type=int,
        default=BASE_SIZE,
        help=f'预期台账条数（默认 {BASE_SIZE:,}；仅在规则计数不变时提高）',
    )
    parser.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    parser.add_argument(
        '--output', required=True, type=Path, help='尚不存在的 TEMP 输出目录'
    )
    args = parser.parse_args()
    try:
        writes, total = write_academy_batch(
            args.baseline, args.stock, args.output, baseline_count=args.baseline_count
        )
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f'仅写入 rules.csv $text：{writes} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

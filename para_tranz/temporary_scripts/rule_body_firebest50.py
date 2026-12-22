"""Replay 50 reviewed, local FireBest handoff bodies on the 13,315 RC9 layer."""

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
from para_tranz.temporary_scripts.rule_body_academy import (
    COLUMNS,
    FALLBACKS,
    FIELDS,
    KEY,
    LOAN,
    WORD,
    full_bucket,
    predicates,
)
from para_tranz.temporary_scripts.rule_body_academy import (
    read_approvals as read_academy_approvals,
)
from para_tranz.temporary_scripts.rule_body_academy import (
    read_witness as read_bucket_witness,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    BORNANEW_OPTION_GATE,
    BORNANEW_TRIGGER,
    CONDITION,
    OPTION_ID,
    VARIABLE,
    check_options,
    check_rule_text,
    fire_all_option_layout,
    rule_rows,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    Change,
    apply_batch,
    read_rules_file,
)
from para_tranz.temporary_scripts.rule_options_transaction import (
    freighter_ledger,
    read_freighter_approval,
)

MANIFEST = Path(__file__).with_name('rule_body_firebest50_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_body_firebest50_routes_rc9.json')
BASE_SIZE = 13_315
BASE_RULES = {'options': 5_132, 'text': 2_968, 'script': 127}
SIZE = 50
STABLE_TOKENS = {'$PersonName', '$heOrShe', '$HeOrShe', '$hisOrHer'}
EXTRA_MARKUP = re.compile(r'[\\|<>]')
Rows = dict[str, dict[str, str]]


class Witness(TypedDict):
    roots: dict[str, list[str]]
    leaves: dict[str, list[str]]
    publishers: dict[str, list[str]]
    incoming: dict[str, list[str]]
    ambient: dict[str, list[str]]


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    result: list[Approval] = []
    seen: set[str] = set()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('FireBest 正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('FireBest 正文白名单列数不符')
            key, source, translation = row
            match = KEY.fullmatch(key)
            en, zh = json.loads(source), json.loads(translation)
            if (
                not match
                or key in seen
                or not all(isinstance(x, str) for x in (en, zh))
            ):
                raise ReviewRequired(f'{key}：正文键或字面值无效')
            result.append(Approval(key, match[1], en, zh))
            seen.add(key)
    if len(result) != SIZE:
        raise ReviewRequired(f'FireBest 正文白名单须恰含 {SIZE} 条')
    return result


def read_witness(path: Path = WITNESS) -> Witness:
    return json.loads(path.read_text(encoding='utf-8'))


def root_fields(entry: list[str]) -> list[str]:
    if len(entry) != 3:
        raise ReviewRequired('FireBest 入口路由字段缺失')
    gate, destination, expiry = entry
    if not all(OPTION_ID.fullmatch(x) for x in (gate, destination)) or expiry not in (
        '',
        ' 0',
    ):
        raise ReviewRequired('FireBest 入口须写无作用域前缀的字面选项')
    return [
        BORNANEW_TRIGGER,
        f'$option == {gate}',
        f'$option = {destination}{expiry}\nFireBest {BORNANEW_TRIGGER}',
        '',
    ]


def option_ids(cell: str) -> set[str]:
    found: set[str] = set()
    for line in cell.strip().split('\n'):
        if not line.lstrip().startswith('#'):
            fields = line.rstrip(':').split(':')
            if len(fields) >= 2:
                found.add(fields[0 if len(fields) == 2 else 1])
    return found


def check_routes(
    stock: Rows, base: Rows, approvals: list[Approval], w: Witness
) -> None:
    roots = w['roots']
    if len(approvals) != SIZE or {a.rule_id for a in approvals} != roots.keys():
        raise ReviewRequired('FireBest 白名单与入口证据不符')
    bucket = full_bucket(stock, base, read_bucket_witness())
    entries = {rid: root_fields(shape) for rid, shape in roots.items()}
    gates = {shape[0] for shape in roots.values()}
    targets = {shape[1] for shape in roots.values()}
    if (
        len(gates) != SIZE
        or len(targets) != 26
        or gates & targets
        or len(w['leaves']) != 33
        or len(w['publishers']) != 37
        or len(w['incoming']) != 2
        or w['ambient'].keys() != FALLBACKS | {LOAN}
    ):
        raise ReviewRequired('FireBest 入口、后继、发布者或同桶边界的计数不符')

    for witnesses in (
        entries,
        w['leaves'],
        w['publishers'],
        w['incoming'],
        w['ambient'],
    ):
        for rid, shape in witnesses.items():
            original, current = stock.get(rid, {}), base.get(rid, {})
            if (
                [original.get(k) for k in FIELDS] != shape
                or [current.get(k) for k in FIELDS[:-1]] != shape[:-1]
                or 'options' not in current
                or check_options(shape[-1], current['options'])
            ):
                raise ReviewRequired(f'{rid}：原版路由或合并层选项结构漂移')
    if any(
        not rows[rid]['text'].strip() for rows in (stock, base) for rid in FALLBACKS
    ):
        raise ReviewRequired('Siyavong 无选项兜底正文缺失')

    leaves: dict[str, list[str]] = defaultdict(list)
    for rid in w['leaves']:
        row = stock[rid]
        conditions = predicates(row)
        matches = [m[1] for c in conditions if (m := BORNANEW_OPTION_GATE.fullmatch(c))]
        original_text = bool(row['text'].strip())
        layout = fire_all_option_layout(row['options'])
        if (
            len(matches) != 1
            or row['trigger'] != BORNANEW_TRIGGER
            or row['script']
            or not all(CONDITION.fullmatch(c) for c in conditions)
            or layout is None
            or (not original_text and not layout)
            or original_text != bool(base[rid]['text'].strip())
        ):
            raise ReviewRequired(f'{rid}：后继不再只显示正文或发布选项')
        leaves[matches[0]].append(rid)
    if leaves.keys() != targets or any(
        bucket.get(entry[0]) != [rid] or bucket.get(entry[1]) != leaves[entry[1]]
        for rid, entry in roots.items()
    ):
        raise ReviewRequired('FireBest 入口竞争者或后继整桶候选变化')

    expected: dict[str, list[str]] = defaultdict(list)
    for rid, shape in w['publishers'].items():
        for gate in option_ids(shape[-1]) & gates:
            expected[gate].append(rid)
    if expected.keys() != gates:
        raise ReviewRequired('FireBest 静态选项发布证据不完整')
    # Keep both Neriene scripted callers, but reject any new references to any gate.
    for rows in (stock, base):
        publishers: dict[str, list[str]] = defaultdict(list)
        incoming: list[str] = []
        for rid, row in rows.items():
            for gate in option_ids(row['options']) & gates:
                publishers[gate].append(rid)
            if gates.intersection(WORD.findall(row['script'])):
                incoming.append(rid)
        if publishers != expected or incoming != list(w['incoming']):
            raise ReviewRequired('FireBest 静态发布者或脚本入口变化')


def apply_firebest50(
    baseline: str,
    stock: str,
    original: str,
    localized: str,
    approvals: list[Approval],
    proof: Witness,
) -> tuple[str, list[Change]]:
    vanilla, base, old, zh = map(rule_rows, (stock, baseline, original, localized))
    check_routes(vanilla, base, approvals, proof)
    for a in approvals:
        rid = a.rule_id
        before, translated = old.get(rid, {}), zh.get(rid, {})
        if (
            a.source == a.translation
            or len(rule_text_alternatives(a.source)) != 1
            or EXTRA_MARKUP.search(a.source + a.translation)
            or not set(VARIABLE.findall(a.source)) <= STABLE_TOKENS
            or check_rule_text(a.source, a.translation)
            or before.get('text') != a.source
            or translated.get('text') != a.translation
            or any(
                before.get(k) != vanilla[rid][k] or translated.get(k) != vanilla[rid][k]
                for k in FIELDS
            )
        ):
            raise ReviewRequired(f'{a.key}：原译或已批准的字面正文边界漂移')
    patched, changes, already = apply_batch(baseline, stock, approvals, column='text')
    if already or len(changes) != SIZE:
        raise ReviewRequired('FireBest 正文已有写入或变更数不符')
    return patched, changes


def files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def write_layer(
    baseline: Path,
    stock: Path,
    output: Path,
    *,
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
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in inputs)
    ):
        raise ReviewRequired('输出须在仓库及输入树外、指向尚不存在的 TEMP 目录')

    approvals = read_approvals()
    source_tree = baseline / 'overlay'
    files = files_in(source_tree)
    # This reader reuses the merged-layer schema and uniqueness checks.
    ledger = freighter_ledger(baseline, read_freighter_approval(), already=True)
    rule_keys = {entry[2] for entry in ledger if entry[1] == RULES}
    if (
        len(ledger) != BASE_SIZE
        or Counter(k.rpartition('$')[2] for k in rule_keys) != BASE_RULES
        or any(
            entry[1] not in files or entry[3] != 'verified_write' for entry in ledger
        )
        or any(a.key not in rule_keys for a in read_academy_approvals())
        or any(a.key in rule_keys for a in approvals)
    ):
        raise ReviewRequired('须使用完整的 13,315 条合并台账，且本批正文尚未写入')

    patched, changes = apply_firebest50(
        read_rules_file(source_tree / RULES),
        read_rules_file(stock),
        read_rules_file(original / RULES),
        read_rules_file(localized / RULES),
        approvals,
        read_witness(),
    )
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    ledger += delta
    output.mkdir(parents=True, exist_ok=False)
    target_tree = output / 'overlay'
    shutil.copytree(source_tree, target_tree)
    (target_tree / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    copied = files_in(target_tree)
    if files.keys() != copied.keys() or any(
        path.read_bytes() != copied[name].read_bytes()
        for name, path in files.items()
        if name != RULES
    ):
        raise ReviewRequired('输出 overlay 文件集或非目标文件字节变化')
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
        '--baseline', required=True, type=Path, help='完整 13,315 合并层'
    )
    parser.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    parser.add_argument('--output', required=True, type=Path, help='新 TEMP 隔离层')
    args = parser.parse_args()
    try:
        written, total = write_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f'仅写入 rules.csv $text：{written} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

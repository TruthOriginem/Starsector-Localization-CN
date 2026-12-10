"""Migrate 23 exact RC9 FireBest variants: eight complete shared-option buckets."""

import argparse
import csv
import json
import shutil
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from para_tranz.temporary_scripts import rule_body_firebest50 as prior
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
    read_witness as read_bucket_witness,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    BORNANEW_TRIGGER,
    CONDITION,
    OPTION_ID,
    bornanew_literal_text,
    check_options,
    fire_all_option_layout,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

MANIFEST = Path(__file__).with_name('rule_body_firebest_shared23_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_body_firebest_shared23_routes_rc9.json')
BASE_SIZE = 13_377
MIN_BASE = 13_365
BASE_RULES = {'options': 5_132, 'text': 3_018, 'script': 127}
SIZE = 23
GROUP_SIZES = [2, 2, 2, 2, 2, 3, 3, 7]
Rows = dict[str, dict[str, str]]


class Witness(TypedDict):
    entry_buckets: dict[str, list[str]]
    leaves: dict[str, list[str]]
    gates_to_destinations: dict[str, str]
    entries: dict[str, list[str]]
    leaf_rows: dict[str, list[str]]
    publishers: dict[str, list[str]]
    script_refs: dict[str, list[str]]
    upstream: dict[str, list[str]]
    ambient: dict[str, list[str]]


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    result: list[Approval] = []
    seen: set[str] = set()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('共享选项正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('共享选项正文白名单列数不符')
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
        raise ReviewRequired(f'共享选项正文白名单须恰含 {SIZE} 条')
    return result


def read_witness(path: Path = WITNESS) -> Witness:
    return json.loads(path.read_text(encoding='utf-8'))


def check_routes(
    stock: Rows, base: Rows, approvals: list[Approval], w: Witness
) -> None:
    bucket = full_bucket(stock, base, read_bucket_witness())
    gates = w['gates_to_destinations']
    destinations = set(gates.values())
    entries, leaves = w['entry_buckets'], w['leaves']
    root_ids = [rid for group in entries.values() for rid in group]
    leaf_ids = [rid for group in leaves.values() for rid in group]
    if (
        len(gates) != 8
        or len(destinations) != 8
        or gates.keys() & destinations
        or gates.keys() != entries.keys()
        or destinations != leaves.keys()
        or not all(OPTION_ID.fullmatch(g) for g in gates.keys() | destinations)
        or sorted(map(len, entries.values())) != GROUP_SIZES
        or len(root_ids) != SIZE
        or len(approvals) != SIZE
        or set(root_ids) != w['entries'].keys()
        or len(w['entries']) != SIZE
        or w['entries'].keys() != {a.rule_id for a in approvals}
        or any(len(group) != 1 for group in leaves.values())
        or len(set(leaf_ids)) != 8
        or set(leaf_ids) != w['leaf_rows'].keys()
        or set(root_ids) & set(leaf_ids)
    ):
        raise ReviewRequired('共享入口或后继的名单与完整桶不符')

    pub, refs = w['publishers'], w['script_refs']
    if (
        pub.keys() != gates.keys()
        or refs.keys() != gates.keys()
        or any(not (pub[g] or refs[g]) for g in gates)
        or sum(map(len, pub.values())) != 6
        or sum(map(len, refs.values())) != 8
        or {rid for g in gates for rid in pub[g] + refs[g]} != w['upstream'].keys()
        or len(w['upstream']) != 14
        or w['ambient'].keys() != FALLBACKS | {LOAN}
    ):
        raise ReviewRequired('原版发布者、转发或同桶兜底证据不全')
    for evidence in (w['entries'], w['leaf_rows'], w['upstream'], w['ambient']):
        for rid, shape in evidence.items():
            original, current = stock.get(rid, {}), base.get(rid, {})
            if (
                [original.get(f) for f in FIELDS] != shape
                or [current.get(f) for f in FIELDS[:-1]] != shape[:-1]
                or 'options' not in current
                or (
                    shape[-1] != current['options']
                    and check_options(shape[-1], current['options'])
                )
            ):
                raise ReviewRequired(f'{rid}：原版路由或合并层选项结构漂移')
    if any(
        not rows[rid]['text'].strip() for rows in (stock, base) for rid in FALLBACKS
    ):
        raise ReviewRequired('Siyavong 无选项兜底正文缺失')

    for gate, target in gates.items():
        group = entries[gate]
        leaf = leaves[target][0]
        if bucket.get(gate) != group or bucket.get(target) != [leaf]:
            raise ReviewRequired(f'{gate}：共享入口竞争者或完整后继桶变化')
        for rid in group:
            row = stock[rid]
            conditions = predicates(row)
            if (
                not conditions
                or conditions[0] != f'$option == {gate}'
                or not all(CONDITION.fullmatch(c) for c in conditions)
                or row['options']
                or row['script'] not in handoffs(target)
            ):
                raise ReviewRequired(f'{rid}：共享入口须按原版条件做本地字面转接')
        row = stock[leaf]
        if (
            predicates(row) != [f'$option == {target}']
            or row['script']
            or not fire_all_option_layout(row['options'])
            or bool(row['text'].strip()) != bool(base[leaf]['text'].strip())
        ):
            raise ReviewRequired(f'{leaf}：后继须无脚本且只显示正文或选项')
        if any(
            '\n'.join(stock[r]['script'].split('\n')[-2:]) not in handoffs(gate)
            for r in refs[gate]
        ):
            raise ReviewRequired(f'{gate}：指定原版脚本转发的结尾变化')

    for rows in (stock, base):
        actual_pub: dict[str, list[str]] = defaultdict(list)
        actual_refs: dict[str, list[str]] = defaultdict(list)
        for rid, row in rows.items():
            for option in prior.option_ids(row['options']) & gates.keys():
                actual_pub[option].append(rid)
            for option in gates.keys() & set(WORD.findall(row['script'])):
                actual_refs[option].append(rid)
        if any(actual_pub[g] != pub[g] or actual_refs[g] != refs[g] for g in gates):
            raise ReviewRequired('共享选项的全部静态发布者或脚本入口变化')


def handoffs(option: str) -> tuple[str, str]:
    return (
        f'$option = {option} 0\nFireBest {BORNANEW_TRIGGER}',
        f'$option = {option}\nFireBest {BORNANEW_TRIGGER}',
    )


def apply_shared23(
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
        before, translated = old.get(a.rule_id, {}), zh.get(a.rule_id, {})
        native = vanilla[a.rule_id]
        if (
            a.source == a.translation
            or not all(bornanew_literal_text(txt) for txt in (a.source, a.translation))
            or before.get('text') != a.source
            or translated.get('text') != a.translation
            or any(
                before.get(f) != native[f] or translated.get(f) != native[f]
                for f in FIELDS
            )
        ):
            raise ReviewRequired(f'{a.key}：原版、RC8 原译或字面正文边界漂移')
    patched, changes, already = apply_batch(baseline, stock, approvals, column='text')
    if already or len(changes) != SIZE:
        raise ReviewRequired('共享选项正文已有写入或变更数不符')
    return patched, changes


def checked_ledger(
    baseline: Path,
    files: dict[str, Path],
    rule_text: str,
    approvals: list[Approval],
    baseline_count: int,
) -> list[list[str]]:
    old_batch = prior.read_approvals()
    ledger = prior.freighter_ledger(
        baseline, prior.read_freighter_approval(), already=True
    )
    rules = {row[2] for row in ledger if row[1] == RULES}
    expected = BASE_RULES | {
        'options': BASE_RULES['options'] + baseline_count - MIN_BASE
    }
    base_rows = rule_rows(rule_text)
    if (
        baseline_count < MIN_BASE
        or len(ledger) != baseline_count
        or Counter(k.rpartition('$')[2] for k in rules) != expected
        or any(row[1] not in files or row[3] != 'verified_write' for row in ledger)
        or any(a.key in rules for a in approvals)
        or any(
            a.key not in rules
            or base_rows.get(a.rule_id, {}).get('text') != a.translation
            for a in old_batch
        )
    ):
        raise ReviewRequired(
            f'须使用含上一批 50 条正文的完整 {baseline_count:,} 合并层；'
            f'相对 {MIN_BASE:,} 只允许已核准的选项增量'
        )
    return ledger


def write_layer(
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
    repo = Path(prior.__file__).resolve().parents[2]
    inputs = (baseline, stock.parent, original, localized, repo)
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in inputs)
    ):
        raise ReviewRequired('输出须在仓库及输入树外、指向尚不存在的 TEMP 目录')

    approvals = read_approvals()
    tree = baseline / 'overlay'
    files = prior.files_in(tree)
    before = read_rules_file(tree / RULES)
    ledger = checked_ledger(baseline, files, before, approvals, baseline_count)
    patched, changes = apply_shared23(
        before,
        read_rules_file(stock),
        read_rules_file(original / RULES),
        read_rules_file(localized / RULES),
        approvals,
        read_witness(),
    )
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    output.mkdir(parents=True, exist_ok=False)
    target_tree = output / 'overlay'
    shutil.copytree(tree, target_tree)
    (target_tree / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = prior.files_in(target_tree)
    if files.keys() != after.keys() or any(
        f.read_bytes() != after[name].read_bytes()
        for name, f in files.items()
        if name != RULES
    ):
        raise ReviewRequired('输出 overlay 文件集或非目标文件字节变化')
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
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
    return len(delta), len(ledger) + len(delta)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整合并层，不读取指针'
    )
    cli.add_argument(
        '--baseline-count',
        type=int,
        default=BASE_SIZE,
        help='期望的上游台账数（默认 13,377）',
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新 TEMP 输出层')
    args = cli.parse_args()
    try:
        added, total = write_layer(
            args.baseline, args.stock, args.output, baseline_count=args.baseline_count
        )
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'仅写入 rules.csv $text：{added} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

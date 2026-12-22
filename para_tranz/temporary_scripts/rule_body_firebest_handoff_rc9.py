"""Replay only 30 reviewed RC9 FireBest local handoff bodies to a new TEMP layer."""

import argparse
import csv
import json
import re
import shutil
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from .rule_body_academy import (
    COLUMNS,
    FALLBACKS,
    FIELDS,
    KEY,
    LOAN,
    full_bucket,
    predicates,
)
from .rule_body_academy import read_witness as read_bucket_witness
from .rule_body_firebest50 import files_in, option_ids
from .rule_data_guards import (
    BORNANEW_OPTION_GATE,
    CONDITION,
    OPTION_ID,
    bornanew_literal_text,
    check_options,
    check_rule_text,
    fire_all_option_layout,
    rule_rows,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS = Path(__file__).with_name('rule_body_firebest_handoff_routes_rc9.json')
SIZE = 30
WORD = re.compile(r'[A-Za-z_0-9-]+')
FLAG = r'\$[A-Za-z_][A-Za-z_0-9]* = true(?: 0)?'
SET_FLAG = re.compile(FLAG)
HANDOFF = re.compile(
    rf'(?:{FLAG}\n)*\$option = ([A-Za-z_][A-Za-z_0-9]*)(?: 0)?'
    r'\nFireBest DialogOptionSelected'
)
JETHRO = '$global.jethroName'
JETHRO_LEAVES = {'BFFImeetMenesBornanew3', 'BFFIpondNoSedgeOutro2opts'}
Rows = dict[str, dict[str, str]]


class Witness(TypedDict):
    entries: dict[str, list[str]]
    destinations: dict[str, str]
    buckets: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    approvals: list[Approval] = []
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('本地转接正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('本地转接正文白名单列数不符')
            key, en, zh = row
            match = KEY.fullmatch(key)
            en, zh = json.loads(en), json.loads(zh)
            if (
                not match
                or not isinstance(en, str)
                or not isinstance(zh, str)
                or en == zh
                or not (bornanew_literal_text(en) and bornanew_literal_text(zh))
                or check_rule_text(en, zh)
            ):
                raise ReviewRequired(f'{key}：无效正文或含动态标记')
            approvals.append(Approval(key, match[1], en, zh))
    if len(approvals) != SIZE or len({a.rule_id for a in approvals}) != SIZE:
        raise ReviewRequired(f'白名单须恰含 {SIZE} 个不同的正文键')
    return approvals


def read_witness(path: Path = WITNESS) -> Witness:
    return json.loads(path.read_text(encoding='utf-8'))


def scan_bindings(
    rows: Rows, gates: set[str]
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    pubs: dict[str, list[str]] = defaultdict(list)
    refs: dict[str, list[str]] = defaultdict(list)
    for rid, row in rows.items():
        for gate in gates & option_ids(row['options']):
            pubs[gate].append(rid)
        for gate in gates.intersection(WORD.findall(row['script'])):
            refs[gate].append(rid)
    return ({g: pubs[g] for g in gates}, {g: refs[g] for g in gates})


def check_routes(
    stock: Rows, base: Rows, approvals: list[Approval], w: Witness
) -> None:
    entries, destinations, buckets = w['entries'], w['destinations'], w['buckets']
    roots = [rid for group in entries.values() for rid in group]
    targets = set(destinations.values())
    gates = entries.keys() | targets
    expected_rows = (
        FALLBACKS
        | {LOAN}
        | {
            rid
            for groups in (buckets, w['publishers'], w['refs'])
            for group in groups.values()
            for rid in group
        }
    )
    if (
        len(entries) != 23
        or len(targets) != 19
        or entries.keys() & targets
        or not all(OPTION_ID.fullmatch(gate) for gate in gates)
        or any(not group for group in entries.values())
        or len(roots) != SIZE
        or len(approvals) != SIZE
        or set(roots) != destinations.keys()
        or set(roots) != {a.rule_id for a in approvals}
        or gates != buckets.keys()
        or gates != w['publishers'].keys()
        or gates != w['refs'].keys()
        or any(not (w['publishers'][g] or w['refs'][g]) for g in entries)
        or len(expected_rows) != 126
        or expected_rows != w['fields'].keys()
    ):
        raise ReviewRequired('固定批准组、入口/终点或路由见证不全')

    # Compare all 6,546 conditions in original order, including the native pre-gate
    # loan callback and both Siyavong fallbacks, before checking the exact subgraph.
    index = full_bucket(stock, base, read_bucket_witness())
    for gate, group in buckets.items():
        if not group or index.get(gate) != group:
            raise ReviewRequired(f'{gate}：完整入口/后继桶漂移')
        for rid in group:
            conditions = predicates(stock[rid])
            if [
                m[1] for c in conditions if (m := BORNANEW_OPTION_GATE.fullmatch(c))
            ] != [gate] or not all(CONDITION.fullmatch(c) for c in conditions):
                raise ReviewRequired(f'{rid}：出现额外条件插件或选项门槛')

    for rid, shape in w['fields'].items():
        original, current = stock.get(rid, {}), base.get(rid, {})
        if [original.get(k) for k in FIELDS] != shape:
            raise ReviewRequired(f'{rid}：原版派发见证漂移')
        options = current.get('options')
        if (
            [current.get(k) for k in FIELDS[:-1]] != shape[:-1]
            or options is None
            or (options != shape[-1] and check_options(shape[-1], options))
        ):
            raise ReviewRequired(f'{rid}：合并层派发或选项 ID/优先级/标记漂移')

    for gate, group in entries.items():
        for rid in group:
            row = stock[rid]
            dest = HANDOFF.fullmatch(row['script'])
            if (
                rid not in buckets[gate]
                or predicates(row)[0] != f'$option == {gate}'
                or not dest
                or dest[1] != destinations[rid]
                or row['options']
            ):
                raise ReviewRequired(f'{rid}：非批准的本地转接脚本')

    leaves = {rid for target in targets for rid in buckets[target]}
    if leaves & destinations.keys() or not JETHRO_LEAVES <= leaves:
        raise ReviewRequired('终点进入本批入口或缺少固定选项变量边界')
    for rows in (stock, base):
        if scan_bindings(rows, gates) != (w['publishers'], w['refs']):
            raise ReviewRequired('原版或合并层的选项发布者/转发者集合漂移')
        for rid in leaves:
            row = rows[rid]
            cell = row['options']
            # Two unchanged names are permitted in option labels only.
            if rid in JETHRO_LEAVES:
                if cell.count(JETHRO) != 1:
                    raise ReviewRequired(f'{rid}：固定人物选项变量漂移')
                cell = cell.replace(JETHRO, 'Fixture')
            layout = fire_all_option_layout(cell)
            if (
                layout is None
                or not (layout or row['text'].strip())
                or not all(
                    SET_FLAG.fullmatch(line) for line in row['script'].splitlines()
                )
            ):
                raise ReviewRequired(f'{rid}：后继不再只是显示或设置固定本地标记')
    if any(
        not rows[rid]['text'].strip() for rows in (stock, base) for rid in FALLBACKS
    ):
        raise ReviewRequired('无选项门槛兜底正文缺失')


def check_sources(stock: Rows, old: Rows, zh: Rows, approvals: list[Approval]) -> None:
    for a in approvals:
        original, prior, translation = (
            rows.get(a.rule_id, {}) for rows in (stock, old, zh)
        )
        if (
            original != prior
            or original.get('text') != a.source
            or translation.get('text') != a.translation
            or translation.get('script') != original.get('script')
        ):
            raise ReviewRequired(f'{a.key}：RC8/RC9 同源正文或脚本漂移')


def read_ledger(
    baseline: Path, files: dict[str, Path], keys: set[str]
) -> list[list[str]]:
    raw = json.loads((baseline / 'verified-mapped.json').read_text(encoding='utf-8'))
    if not isinstance(raw, list) or not raw or len(files) != 674:
        raise ReviewRequired('输入须是含台账的完整 674 文件数据层')
    seen: set[tuple[str, str]] = set()
    for row in raw:
        if (
            not isinstance(row, list)
            or len(row) != 4
            or not all(isinstance(v, str) and v for v in row)
            or row[1] not in files
            or row[3] != 'verified_write'
        ):
            raise ReviewRequired('输入层台账记录无效或文件缺失')
        ref = row[1], row[2]
        if ref in seen or (ref[0] == RULES and ref[1] in keys):
            raise ReviewRequired(f'{ref[1]}：已写入或台账键重复')
        seen.add(ref)
    return raw


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, ROOT, stock.parent))
        or output in (baseline, stock.parent)
    ):
        raise ReviewRequired('输出须是仓库和输入目录之外的全新 TEMP 目录')
    approvals, witness = read_approvals(), read_witness()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, {a.key for a in approvals})
    original, current = read_rules_file(stock), read_rules_file(tree / RULES)
    stock_rows, base_rows = rule_rows(original), rule_rows(current)
    check_routes(stock_rows, base_rows, approvals, witness)
    check_sources(
        stock_rows,
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        approvals,
    )
    # Verifies the unchanged parsed cells and exact byte reversal before any write.
    patched, changes, already = apply_batch(current, original, approvals, column='text')
    if already or len(changes) != SIZE:
        raise ReviewRequired(f'本批须恰写 {SIZE} 条正文')
    delta = [['csv', RULES, change.key, 'verified_write'] for change in changes]
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    if files.keys() != after.keys() or {
        name
        for name, path in files.items()
        if path.read_bytes() != after[name].read_bytes()
    } != {RULES}:
        raise ReviewRequired('输出文件集变化，或写入溢出 rules.csv')
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
        (
            'changes.json',
            dict(
                baseline=str(baseline),
                stock=str(stock),
                writes=[asdict(change) for change in changes],
            ),
        ),
    ):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), len(ledger) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path, help='完整合并层目录')
    parser.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    parser.add_argument('--output', required=True, type=Path, help='全新 TEMP 输出目录')
    args = parser.parse_args()
    try:
        changes, total = write_layer(args.baseline, args.stock, args.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        parser.error(str(error))
    print(f'仅写入 rules.csv $text：{changes} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

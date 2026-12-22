"""Replay four approved Hesperus/Elek RC9 story bodies on the 13,409 layer."""

import argparse
import csv
import json
import shutil
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from . import rule_body_firebest_chain_rc9 as chain
from .rule_body_academy import (
    COLUMNS,
    FALLBACKS,
    FIELDS,
    KEY,
    LOAN,
    WORD,
    full_bucket,
    predicates,
)
from .rule_body_academy import read_witness as read_bucket_witness
from .rule_body_firebest50 import files_in, option_ids
from .rule_data_guards import (
    BORNANEW_TRIGGER,
    CONDITION,
    bornanew_literal_text,
    check_options,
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
from .rule_options_transaction import freighter_ledger, read_freighter_approval

MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS = Path(__file__).with_name('rule_body_firebest_story_routes_rc9.json')
SIZE = 4
BASE_SIZE = 13_409
BASE_RULES = {'text': 3050, 'options': 5144, 'script': 127}
BRIBE = 'lppHesperusExcubitorBribe'
JUDGE = 'lpp_hesperusExcubitorJudge1'


class Witness(TypedDict):
    entries: dict[str, list[str]]
    routes: dict[str, list[str]]
    forward: dict[str, str]
    fields: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    stock_bodies: dict[str, str]
    base_bodies: dict[str, str]


def read_approvals() -> list[Approval]:
    batch = []
    with MANIFEST.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('剧情正文白名单表头不符')
        for key, raw_en, raw_zh in rows:
            match = KEY.fullmatch(key)
            en, zh = json.loads(raw_en), json.loads(raw_zh)
            if (
                not match
                or not all(isinstance(v, str) for v in (en, zh))
                or en == zh
                or not all(bornanew_literal_text(v) for v in (en, zh))
            ):
                raise ReviewRequired(f'{key}：无效键或非字面正文')
            batch.append(Approval(key, match[1], en, zh))
    if len(batch) != SIZE or len({a.rule_id for a in batch}) != SIZE:
        raise ReviewRequired(f'白名单须为不同的 {SIZE} 个规则正文键')
    return batch


def read_witness() -> Witness:
    return json.loads(WITNESS.read_text(encoding='utf-8'))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def check_routes(
    stock: chain.Rows, base: chain.Rows, batch: list[Approval], w: Witness
) -> None:
    entries, routes, forward = w['entries'], w['routes'], w['forward']
    scope = set(routes)
    roots = {i for group in entries.values() for i in group}
    destinations = set(forward.values())
    require(
        len(batch) == len(roots) == SIZE
        and roots == {a.rule_id for a in batch} == forward.keys()
        and len(scope) == 7
        and scope == w['publishers'].keys() == w['refs'].keys()
        and scope == entries.keys() | destinations
        and not entries.keys() & destinations
        and BRIBE not in roots
        and BRIBE in w['refs'].get(JUDGE, []),
        '固定剧情正文入口、后继或贿赂反例证据不全',
    )
    leaves = {i for gate in destinations for i in routes[gate]}
    bound = (
        {
            i
            for groups in (routes, w['publishers'], w['refs'])
            for group in groups.values()
            for i in group
        }
        | FALLBACKS
        | {LOAN}
    )
    require(
        len(leaves) == 5
        and len(bound) == 20
        and w['fields'].keys() == bound
        and w['stock_bodies'].keys() == w['base_bodies'].keys() == leaves | FALLBACKS,
        '固定剧情正文路由行或拦截器证据不全',
    )

    bucket = full_bucket(stock, base, read_bucket_witness())
    for gate, ids in routes.items():
        require(bool(ids) and bucket.get(gate) == ids, f'{gate}：完整选项桶漂移')
    for gate, ids in entries.items():
        require(
            routes[gate] == ids and len(ids) == 1 and bool(w['publishers'][gate]),
            f'{gate}：选项入口未由已核实规则发布',
        )
        rid = ids[0]
        row = stock[rid]
        require(
            predicates(row) == [f'$option == {gate}']
            and row['script']
            == f'$option = {forward[rid]} 0\nFireBest {BORNANEW_TRIGGER}'
            and not row['options'],
            f'{rid}：不是已核实的局部转接',
        )
    for rid, shape in w['fields'].items():
        frozen = dict(zip(FIELDS, shape, strict=True))
        for rows, name in ((stock, '原版'), (base, '合并层')):
            row = rows.get(rid, {})
            require(
                all(row.get(f) == frozen[f] for f in FIELDS[:-1])
                and 'options' in row
                and (
                    row['options'] == frozen['options']
                    or (
                        name == '合并层'
                        and check_options(frozen['options'], row['options']) is None
                    )
                ),
                f'{rid}：{name}路由结构漂移',
            )
    for rid in leaves:
        row = stock[rid]
        require(
            not row['script']
            and bool(fire_all_option_layout(row['options']))
            and all(CONDITION.fullmatch(c) for c in predicates(row)),
            f'{rid}：后继不再是无脚本选项叶子',
        )
    for rows, bodies in ((stock, w['stock_bodies']), (base, w['base_bodies'])):
        require(
            all(rows[rid]['text'] == value for rid, value in bodies.items()),
            '后继或兜底正文漂移',
        )
        publishers: dict[str, list[str]] = defaultdict(list)
        refs: dict[str, list[str]] = defaultdict(list)
        for rid, row in rows.items():
            for gate in scope & option_ids(row['options']):
                publishers[gate].append(rid)
            for gate in scope.intersection(WORD.findall(row['script'])):
                refs[gate].append(rid)
        require(
            {g: publishers[g] for g in scope} == w['publishers'],
            '静态选项发布者集合漂移',
        )
        require({g: refs[g] for g in scope} == w['refs'], '脚本引用集合漂移')


def check_ledger(
    layer: Path, files: dict[str, Path], base: chain.Rows, batch: list[Approval]
) -> list[list[str]]:
    ledger = freighter_ledger(layer, read_freighter_approval(), already=True)
    keys = {r[2] for r in ledger if r[1] == RULES}
    require(
        len(ledger) == BASE_SIZE
        and len(files) == 674
        and Counter(k.rpartition('$')[2] for k in keys) == BASE_RULES
        and all(
            path in files and status == 'verified_write'
            for _, path, _, status in ledger
        )
        and not keys.intersection(a.key for a in batch),
        '输入须是完整 13,409 层且未写本批',
    )
    require(
        all(
            a.key in keys and base.get(a.rule_id, {}).get('text') == a.translation
            for a in chain.read_approvals()
        ),
        '缺少上一批九条 FireBest 正文的台账或译文',
    )
    return ledger


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    require(
        output != temp
        and not output.exists()
        and output.is_relative_to(temp)
        and not any(
            output.is_relative_to(p) for p in (baseline, chain.ROOT, stock.parent)
        ),
        '输出须在仓库及输入树外、指向尚不存在的 TEMP 目录',
    )
    batch = read_approvals()
    tree = baseline / 'overlay'
    files = files_in(tree)
    stock_text, base_text = read_rules_file(stock), read_rules_file(tree / RULES)
    stock_rows, base_rows = rule_rows(stock_text), rule_rows(base_text)
    ledger = check_ledger(baseline, files, base_rows, batch)
    check_routes(stock_rows, base_rows, batch, read_witness())
    chain.check_sources(
        stock_rows,
        base_rows,
        rule_rows(read_rules_file(chain.ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(chain.ROOT / 'localization' / RULES)),
        batch,
    )
    # The shared writer checks the full parsed table and reverses the exact CSV tokens.
    patched, changes, already = apply_batch(base_text, stock_text, batch, column='text')
    require(not already and len(changes) == SIZE, f'本批须恰写 {SIZE} 条规则正文')
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    require(
        after.keys() == files.keys()
        and {p for p in files if files[p].read_bytes() != after[p].read_bytes()}
        == {RULES},
        '输出 overlay 除 rules.csv 外出现文件或字节变化',
    )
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
    cli.add_argument('--baseline', required=True, type=Path, help='完整 13,409 合并层')
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新 TEMP 输出层')
    args = cli.parse_args()
    try:
        delta, total = write_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as error:
        cli.error(str(error))
    print(f'仅写入 rules.csv $text：{delta} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

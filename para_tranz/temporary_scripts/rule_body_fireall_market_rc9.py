"""Replay eight display-only texts with fixed Mazalot and Asharu FireAll routes."""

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

from . import rule_body_firebest_chain_rc9 as chain
from . import rule_body_firebest_story_rc9 as story
from .rule_body_academy import COLUMNS, FIELDS, KEY, WORD, full_bucket, predicates
from .rule_body_academy import read_witness as read_bucket_witness
from .rule_body_firebest50 import files_in, option_ids
from .rule_data_guards import (
    BORNANEW_OPTION_GATE,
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
ROUTES = Path(__file__).with_name('rule_body_fireall_market_routes_rc9.json')
GRAPH = Path(__file__).with_name('rule_body_fireall_market_graph_rc9.json')
BASE_SIZE = 13_413
BASE_RULES = {'text': 3054, 'options': 5144, 'script': 127}
FAMILIES = {
    'LKEvirensConvOpts': ('mazalot', 3),
    'anhCantinaAskHubOptions': ('asharu', 5),
}
MARKET_LEAF_COUNTS = {'LKEvirensConvOpts': 6, 'anhCantinaAskHubOptions': 10}
INTERCEPT = 'gaATGkantasDenHostileOverride1'
THROUGH = re.compile(r'(?m)^\s*Fire(?:Best|All) ([A-Za-z0-9_]+)\s*$')
EXPLICIT_WORD = re.compile(r'\b[A-Za-z_][A-Za-z_0-9-]*\b')
SIZE = 8


class Family(TypedDict):
    market: str
    ids: list[str]


class Witness(TypedDict):
    families: dict[str, Family]
    options: dict[str, list[str]]
    buckets: dict[str, list[str]]
    evidence: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]


class Root(TypedDict):
    market: str
    target: str
    anchors: list[str]


class MarketGraph(TypedDict):
    roots: dict[str, Root]
    parents_by_market: dict[str, dict[str, list[str]]]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    batch = []
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        require(next(rows, []) == COLUMNS, 'FireAll 正文白名单表头不符')
        for key, raw_en, raw_zh in rows:
            match = KEY.fullmatch(key)
            en, zh = json.loads(raw_en), json.loads(raw_zh)
            if (
                not match
                or not all(isinstance(v, str) for v in (en, zh))
                or en == zh
                or not all(bornanew_literal_text(v) for v in (en, zh))
            ):
                raise ReviewRequired(f'{key}：必须是不同的固定字面正文')
            batch.append(Approval(key, match[1], en, zh))
    require(
        len(batch) == len({a.key for a in batch}) == SIZE, '须批准八条不同的规则正文'
    )
    return batch


def read_witness() -> Witness:
    return json.loads(ROUTES.read_text(encoding='utf-8'))


def read_graph() -> MarketGraph:
    return json.loads(GRAPH.read_text(encoding='utf-8'))


def check_market_path(
    rows: chain.Rows,
    rid: str,
    proof: Root,
    graph: dict[str, list[str]],
    publishers: dict[str, list[str]],
    refs: dict[str, list[str]],
    calls: dict[str, list[str]],
) -> set[str]:
    market, target = proof['market'], proof['target']
    require(
        rows[rid]['script'] == f'FireAll {target}', f'{rid}：不是原 FireAll 字面调用'
    )
    pending = [rid]
    reached: dict[str, list[str]] = {}
    anchors: set[str] = set()
    for node in pending:
        if node in reached:
            continue
        row = rows.get(node)
        if row is None:
            raise ReviewRequired(f'{node}：市场路径规则缺失')
        conditions = predicates(row)
        if f'$market.id == {market}' in conditions:
            parents: list[str] = []
            anchors.add(node)
        elif gate := next(
            (m[1] for c in conditions if (m := BORNANEW_OPTION_GATE.fullmatch(c))),
            None,
        ):
            parents = sorted(set(publishers.get(gate, []) + refs.get(gate, [])))
        else:
            parents = calls.get(row['trigger'], [])
        require(parents == graph.get(node), f'{node}：市场入口或完整上游路径漂移')
        reached[node] = parents
        pending.extend(parents)
    require(bool(anchors) and anchors == set(proof['anchors']), f'{rid}：市场入口不符')
    reachable = set(anchors)
    while (
        extra := {
            node for node, parents in reached.items() if reachable.intersection(parents)
        }
        - reachable
    ):
        reachable.update(extra)
    require(reachable == reached.keys(), f'{rid}：有分支无法追溯到已核实市场')
    return set(reached)


def check_routes(
    stock: chain.Rows,
    base: chain.Rows,
    batch: list[Approval],
    w: Witness,
    graph: MarketGraph,
) -> None:
    families, scope, buckets, fields = (
        w['families'],
        set(w['options']),
        w['buckets'],
        w['evidence'],
    )
    selected = {rid for family in families.values() for rid in family['ids']}
    require(
        len(scope) == 53
        and scope == w['publishers'].keys() == w['refs'].keys()
        and len(fields) == 101
        and selected == {a.rule_id for a in batch}
        and {k: (v['market'], len(v['ids'])) for k, v in families.items()} == FAMILIES
        and {k: len(buckets.get(k, [])) for k in families} == MARKET_LEAF_COUNTS
        and buckets.get('FireAllIntercept') == [INTERCEPT]
        and {'mazalot', 'asharu'} == graph['parents_by_market'].keys()
        and selected <= graph['roots'].keys()
        and len(graph['roots']) == 10,
        '批准的市场、发布桶或回溯证据不全',
    )
    bucket_index = full_bucket(stock, base, read_bucket_witness())
    require(
        all(bucket_index.get(g, []) == ids for g, ids in w['options'].items()),
        '完整选项派发桶漂移',
    )
    for rid, shape in fields.items():
        origin, current = stock.get(rid, {}), base.get(rid, {})
        require([origin.get(f) for f in FIELDS] == shape, f'{rid}：固定原版路径漂移')
        require(
            [current.get(f) for f in FIELDS[:-1]] == shape[:-1]
            and 'options' in current
            and (
                current['options'] == shape[-1]
                or not check_options(shape[-1], current['options'])
            ),
            f'{rid}：合并路径、动作或优先级漂移',
        )
    guards = predicates(stock[INTERCEPT])
    require(
        len(guards) > 2 and guards[2] == '$market.id == kantas_den',
        'Kanta 拦截边界漂移',
    )

    for rows in (stock, base):
        complete: dict[str, list[str]] = defaultdict(list)
        pub: dict[str, list[str]] = defaultdict(list)
        refs: dict[str, list[str]] = defaultdict(list)
        calls: dict[str, list[str]] = defaultdict(list)
        for rid, row in rows.items():
            if row['trigger'] in buckets:
                complete[row['trigger']].append(rid)
            for gate in scope & option_ids(row['options']):
                pub[gate].append(rid)
            for gate in scope.intersection(
                WORD.findall(row['script']) + EXPLICIT_WORD.findall(row['script'])
            ):
                refs[gate].append(rid)
            for target in set(THROUGH.findall(row['script'])):
                calls[target].append(rid)
        require(complete == buckets, '完整 FireAll 桶漂移')
        require(
            {gate: pub[gate] for gate in scope} == w['publishers']
            and {gate: refs[gate] for gate in scope} == w['refs'],
            '选项发布者或脚本转发者漂移',
        )
        visited: dict[str, set[str]] = defaultdict(set)
        for rid, proof in graph['roots'].items():
            target, market = proof['target'], proof['market']
            require(
                target in families
                and market == families[target]['market']
                and (rid not in selected or rid in families[target]['ids']),
                f'{rid}：选项桶与市场来源不符',
            )
            visited[market].update(
                check_market_path(
                    rows,
                    rid,
                    proof,
                    graph['parents_by_market'][market],
                    pub,
                    refs,
                    calls,
                )
            )
        require(
            all(
                nodes == graph['parents_by_market'][market].keys()
                and nodes <= fields.keys()
                for market, nodes in visited.items()
            ),
            '市场路径包含未锁定或无用节点',
        )
        for target in families:
            for leaf in buckets[target]:
                row = rows[leaf]
                require(
                    not row['script']
                    and not row['text']
                    and bool(fire_all_option_layout(row['options']))
                    and all(CONDITION.fullmatch(c) for c in predicates(row)),
                    f'{leaf}：后继不再只发布选项',
                )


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
        '输出须为独立且尚不存在的 TEMP 目录',
    )
    batch = read_approvals()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = freighter_ledger(baseline, read_freighter_approval(), already=True)
    keys = {key for _, path, key, _ in ledger if path == RULES}
    require(
        len(ledger) == BASE_SIZE
        and len(files) == 674
        and Counter(k.rpartition('$')[2] for k in keys) == BASE_RULES
        and all(
            path in files and status == 'verified_write'
            for _, path, _, status in ledger
        )
        and not keys.intersection(a.key for a in batch),
        '输入须为完整且尚未写入本批的 13,413 合并层',
    )
    stock_text, base_text = read_rules_file(stock), read_rules_file(tree / RULES)
    stock_rows, base_rows = rule_rows(stock_text), rule_rows(base_text)
    require(
        all(
            a.key in keys and base_rows.get(a.rule_id, {}).get('text') == a.translation
            for a in chain.read_approvals() + story.read_approvals()
        ),
        '上游九条多级正文或四条 Hesperus／Elek 正文丢失',
    )
    check_routes(stock_rows, base_rows, batch, read_witness(), read_graph())
    chain.check_sources(
        stock_rows,
        base_rows,
        rule_rows(read_rules_file(chain.ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(chain.ROOT / 'localization' / RULES)),
        batch,
    )
    patched, changes, already = apply_batch(base_text, stock_text, batch, column='text')
    require(not already and len(changes) == SIZE, '必须恰写八个正文')
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    require(
        after.keys() == files.keys()
        and {k for k in files if files[k].read_bytes() != after[k].read_bytes()}
        == {RULES},
        '完整合并层除 rules.csv 外不得变化',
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
    cli.add_argument('--baseline', required=True, type=Path, help='完整 13,413 合并层')
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='独立的新 TEMP 合并层')
    args = cli.parse_args()
    try:
        delta, total = write_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as error:
        cli.error(str(error))
    print(f'仅写入 rules.csv $text：{delta} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

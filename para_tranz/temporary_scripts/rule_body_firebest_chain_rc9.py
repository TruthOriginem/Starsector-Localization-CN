"""Replay nine approved RC9 literal FireBest chain bodies on the 13,400 layer."""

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

from . import rule_body_firebest50 as prior
from . import rule_body_firebest_shared23 as shared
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

MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS = Path(__file__).with_name('rule_body_firebest_chain_routes_rc9.json')
ROOT = Path(__file__).resolve().parents[2]
SIZE = 9
BASE_SIZE = 13_400
BASE_RULES = {'options': 5_144, 'text': 3_041, 'script': 127}
HANDOFF = re.compile(
    r'\$option = ([A-Za-z_][A-Za-z_0-9]*)(?: 0)?\nFireBest DialogOptionSelected\Z'
)
Rows = dict[str, dict[str, str]]


class Witness(TypedDict):
    entries: dict[str, list[str]]
    routes: dict[str, list[str]]
    forward: dict[str, str]
    fields: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    stock_bodies: dict[str, str]
    base_bodies: dict[str, str]
    carried: dict[str, str]


def read_approvals() -> list[Approval]:
    batch = []
    with MANIFEST.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('转接正文白名单表头不符')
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


def check_sources(
    stock: Rows, base: Rows, old: Rows, zh: Rows, batch: list[Approval]
) -> None:
    for a in batch:
        orig, cur, previous, localized = (
            rows.get(a.rule_id, {}) for rows in (stock, base, old, zh)
        )
        if (
            orig.get('text') != a.source
            or cur.get('text') != a.source
            or previous.get('text') != a.source
            or localized.get('text') != a.translation
            or any(orig.get(k) != previous.get(k) for k in FIELDS)
            or any(orig.get(k) != localized.get(k) for k in FIELDS[:-1])
        ):
            raise ReviewRequired(f'{a.key}：RC8/RC9 同源字面或结构漂移')


def check_routes(stock: Rows, base: Rows, batch: list[Approval], w: Witness) -> None:
    entries, routes = w['entries'], w['routes']
    scope = set(w['publishers'])
    cover = {i for gate in scope for i in routes.get(gate, [])}
    bound = {
        i for refs in (w['publishers'], w['refs']) for ids in refs.values() for i in ids
    }
    ambient = FALLBACKS | {LOAN}
    if (
        len(scope) != 14
        or scope != w['refs'].keys()
        or not scope <= routes.keys()
        or len(routes) != 28
        or len(cover) != 27
        or len(w['fields']) != 51
        or w['fields'].keys() != cover | bound | ambient
        or not entries.keys() <= scope
        or any(not (w['publishers'][gate] or w['refs'][gate]) for gate in entries)
        or any(not set(ids) <= w['fields'].keys() for ids in routes.values())
        or w['stock_bodies'].keys() != cover
        or w['base_bodies'].keys() != cover | FALLBACKS
        or sorted(map(len, entries.values())) != [1, 1, 1, 1, 1, 1, 3]
        or len(batch) != SIZE
        or {i for group in entries.values() for i in group}
        != {a.rule_id for a in batch}
        or any(
            gate not in scope or routes[gate] != ids for gate, ids in entries.items()
        )
    ):
        raise ReviewRequired('固定批准组、调用者或原版兜底证据不全')

    # 6,546 native rules including Siyavong fallbacks and the loan pre-gate plugin.
    bucket = full_bucket(stock, base, read_bucket_witness())
    for gate, ids in routes.items():
        if not ids or bucket.get(gate) != ids:
            raise ReviewRequired(f'{gate}：完整入口/后继/调用者桶漂移')
    for rid, shape in w['fields'].items():
        original, current = stock.get(rid, {}), base.get(rid, {})
        if [original.get(k) for k in FIELDS] != shape:
            raise ReviewRequired(f'{rid}：原版路由漂移')
        if (
            [current.get(k) for k in FIELDS[:-1]] != shape[:-1]
            or 'options' not in current
            or (
                shape[-1] != current['options']
                and check_options(shape[-1], current['options'])
            )
        ):
            raise ReviewRequired(f'{rid}：合并路由或选项 ID/优先级/标记漂移')
    if any(
        rows[rid]['text'] != value
        for rows, expected in ((stock, w['stock_bodies']), (base, w['base_bodies']))
        for rid, value in expected.items()
    ):
        raise ReviewRequired('展示后继或同桶兜底正文漂移')

    observed: dict[str, str] = {}
    for gate in scope:
        for rid in routes[gate]:
            row = stock[rid]
            p = predicates(row)
            if (
                row['trigger'] != BORNANEW_TRIGGER
                or not p
                or p[0] != f'$option == {gate}'
                or not all(CONDITION.fullmatch(c) for c in p)
            ):
                raise ReviewRequired(f'{rid}：门槛或插件边界漂移')
            if m := HANDOFF.fullmatch(row['script']):
                if m[1] not in scope or row['options']:
                    raise ReviewRequired(f'{rid}：非本地纯转接')
                observed[rid] = m[1]
            else:
                layout = fire_all_option_layout(row['options'])
                if (
                    row['script']
                    or layout is None
                    or not (layout or row['text'].strip())
                ):
                    raise ReviewRequired(f'{rid}：终点不再只显示正文或发布选项')
    if observed != w['forward'] or not {a.rule_id for a in batch} <= observed.keys():
        raise ReviewRequired('转接或叶子证据漂移')

    for rows in (stock, base):
        publishers: dict[str, list[str]] = defaultdict(list)
        refs: dict[str, list[str]] = defaultdict(list)
        for rid, row in rows.items():
            for gate in prior.option_ids(row['options']) & scope:
                publishers[gate].append(rid)
            for gate in scope.intersection(WORD.findall(row['script'])):
                refs[gate].append(rid)
        if {g: publishers[g] for g in scope} != w['publishers']:
            raise ReviewRequired('静态选项发布者集合漂移')
        if {g: refs[g] for g in scope} != w['refs']:
            raise ReviewRequired('原版或合并层的转发者集合漂移')


def check_ledger(
    layer: Path, files: dict[str, Path], base: Rows, batch: list[Approval], w: Witness
) -> list[list[str]]:
    ledger = prior.freighter_ledger(
        layer, prior.read_freighter_approval(), already=True
    )
    keys = {r[2] for r in ledger if r[1] == RULES}
    if (
        len(ledger) != BASE_SIZE
        or len(files) != 674
        or Counter(k.rpartition('$')[2] for k in keys) != BASE_RULES
        or any(
            path not in files or status != 'verified_write'
            for _, path, _, status in ledger
        )
        or keys.intersection(a.key for a in batch)
    ):
        raise ReviewRequired('输入须是完整 13,400 层且未写本批')
    prior_batch = shared.read_approvals() + prior.read_approvals()
    if any(
        a.key not in keys or base.get(a.rule_id, {}).get('text') != a.translation
        for a in prior_batch
    ):
        raise ReviewRequired('上游 FireBest 50 或 shared23 已审批正文丢失')
    carried = {
        a.rule_id: a.translation for a in prior_batch if a.rule_id in w['stock_bodies']
    }
    if len(carried) != 11 or carried != w['carried']:
        raise ReviewRequired('未精确保留已审批的十一条后继正文')
    return ledger


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, ROOT, stock.parent))
    ):
        raise ReviewRequired('输出须在仓库及输入树外、指向尚不存在的 TEMP 目录')
    batch, w = read_approvals(), read_witness()
    tree = baseline / 'overlay'
    files = prior.files_in(tree)
    stock_text, base_text = read_rules_file(stock), read_rules_file(tree / RULES)
    stock_rows, base_rows = rule_rows(stock_text), rule_rows(base_text)
    ledger = check_ledger(baseline, files, base_rows, batch, w)
    check_routes(stock_rows, base_rows, batch, w)
    check_sources(
        stock_rows,
        base_rows,
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        batch,
    )
    # apply_batch verifies the full parsed table and reverses the exact CSV tokens.
    patched, changes, already = apply_batch(base_text, stock_text, batch, column='text')
    if already or len(changes) != SIZE:
        raise ReviewRequired(f'本批须恰写 {SIZE} 条规则正文')
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = prior.files_in(target)
    if after.keys() != files.keys() or any(
        a.read_bytes() != after[name].read_bytes()
        for name, a in files.items()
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
    cli.add_argument('--baseline', required=True, type=Path, help='完整 13,400 合并层')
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

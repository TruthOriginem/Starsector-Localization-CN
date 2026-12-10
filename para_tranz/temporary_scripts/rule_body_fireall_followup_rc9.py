"""Replay 30 approved bodies from five further RC9 option-only FireAll hubs."""

import argparse
import csv
import json
import shutil
from collections import Counter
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
from .rule_body_fireall_dialogue_hubs_rc9 import (
    BOOL,
    FLAG_AND_HUB,
    INTERCEPT,
    INTERCEPT_TRIGGER,
    ROOT,
    Entry,
    read_bucket_witness,
)
from .rule_body_fireall_dialogue_hubs_rc9 import read_witness as read_shared_witness
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import (
    Rows,
    check_sources,
    read_ledger,
    scan_bindings,
)
from .rule_data_guards import (
    BORNANEW_TRIGGER,
    bornanew_literal_text,
    check_options,
    check_rule_text,
    fire_all_option_layout,
    rule_rows,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS_PATH = Path(__file__).with_suffix('.json')
ROOT_COUNTS = {
    'PKHackStoryOptions': 12,
    'BFFImmBornDoStealHubOpts': 6,
    'BFFIulmusNotHereOpts': 5,
    'PZIntroHub1': 4,
    'GAKAGargoyleHub': 3,
}
LEAF_COUNTS = ROOT_COUNTS | {'PKHackStoryOptions': 11, 'GAKAGargoyleHub': 4}
SIZE = sum(ROOT_COUNTS.values())
SHARED = FALLBACKS | {LOAN, INTERCEPT}


class Witness(TypedDict):
    roots: dict[str, Entry]
    buckets: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


def read_witness(path: Path = WITNESS_PATH) -> Witness:
    w: Witness = json.loads(path.read_text(encoding='utf-8'))
    gates = {entry['gate'] for entry in w['roots'].values()}
    hubs = ROOT_COUNTS.keys()
    scope = w['roots'].keys() | {
        rid
        for index in (w['buckets'], w['publishers'], w['refs'])
        for rows in index.values()
        for rid in rows
    }
    if (
        len(gates) != SIZE
        or gates & hubs
        or Counter(entry['target'] for entry in w['roots'].values()) != ROOT_COUNTS
        or w['publishers'].keys() != gates
        or any(not rows for rows in w['publishers'].values())
        or w['refs'].keys() != gates | hubs
        or w['buckets'].keys() != hubs
        or any(len(w['buckets'][hub]) != size for hub, size in LEAF_COUNTS.items())
        or len(scope) != 70
        or scope & SHARED
        or w['fields'].keys() != scope
        or any(len(fields) != len(FIELDS) for fields in w['fields'].values())
    ):
        raise ReviewRequired('五组菜单的入口、后继或控制行见证不全')
    return w


def read_approvals(w: Witness, path: Path = MANIFEST) -> list[Approval]:
    approvals: list[Approval] = []
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('五组菜单正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('五组菜单正文白名单列数不符')
            key, source, translation = row
            match = KEY.fullmatch(key)
            en, zh = json.loads(source), json.loads(translation)
            if (
                not match
                or not isinstance(en, str)
                or not isinstance(zh, str)
                or en == zh
                or not (bornanew_literal_text(en) and bornanew_literal_text(zh))
                or check_rule_text(en, zh)
            ):
                raise ReviewRequired(f'{key}：须使用经批准的字面正文')
            approvals.append(Approval(key, match[1], en, zh))
    if len(approvals) != SIZE or {a.rule_id for a in approvals} != w['roots'].keys():
        raise ReviewRequired(f'白名单须恰含 {SIZE} 条已批准的正文')
    return approvals


def check_routes(stock: Rows, base: Rows, w: Witness) -> None:
    index = full_bucket(stock, base, read_bucket_witness())
    for rid, entry in w['roots'].items():
        gate, target = entry['gate'], entry['target']
        if index.get(gate) != [rid]:
            raise ReviewRequired(f'{gate}：入口候选整桶漂移')
        row = stock[rid]
        match = FLAG_AND_HUB.fullmatch(row['script'])
        if (
            row['trigger'] != BORNANEW_TRIGGER
            or predicates(row) != [f'$option == {gate}']
            or row['options'].strip()
            or not match
            or match[1] != target
        ):
            raise ReviewRequired(f'{rid}：不是已批准的单选项套用菜单路径')

    shared = read_shared_witness()
    expected_buckets = w['buckets'] | {INTERCEPT_TRIGGER: [INTERCEPT]}
    controls = w['fields'] | {rid: shared['fields'][rid] for rid in SHARED}
    for rows, original in ((stock, True), (base, False)):
        buckets: dict[str, list[str]] = {trigger: [] for trigger in expected_buckets}
        for rid, row in rows.items():
            if row['trigger'] in buckets:
                buckets[row['trigger']].append(rid)
        if buckets != expected_buckets:
            raise ReviewRequired('完整菜单后继或 FireAllIntercept 拦截桶漂移')
        pub, refs = scan_bindings(rows, set(w['refs']))
        if (
            {gate: pub[gate] for gate in w['publishers']} != w['publishers']
            or refs != w['refs']
            or any(pub[hub] for hub in ROOT_COUNTS)
        ):
            raise ReviewRequired('选项发布者或脚本调用者漂移')
        for rid, expected in controls.items():
            row = rows.get(rid, {})
            options = row.get('options')
            if (
                [row.get(f) for f in FIELDS[:-1]] != expected[:-1]
                or options is None
                or (
                    options != expected[-1]
                    and (original or check_options(expected[-1], options) is not None)
                )
            ):
                raise ReviewRequired(f'{rid}：派发、发布条件或选项控制漂移')
        for hub in ROOT_COUNTS:
            for rid in buckets[hub]:
                row = rows[rid]
                if (
                    row['text'].strip()
                    or row['script'].strip()
                    or not fire_all_option_layout(row['options'])
                    or not all(BOOL.fullmatch(term) for term in predicates(row))
                ):
                    raise ReviewRequired(f'{rid}：后继不再只按原条件发布选项')
            for rid in refs[hub]:
                match = FLAG_AND_HUB.fullmatch(rows[rid]['script'])
                if not match or match[1] != hub:
                    raise ReviewRequired(f'{rid}：不受支持的菜单调用者')


def patch_rules(
    original: str, current: str, approvals: list[Approval], w: Witness
) -> tuple[str, list[Change]]:
    stock = rule_rows(original)
    check_routes(stock, rule_rows(current), w)
    patched, changes, already = apply_batch(current, original, approvals, column='text')
    if (
        already
        or len(changes) != SIZE
        or {c.key for c in changes} != {f'rules.csv#{rid}$text' for rid in w['roots']}
    ):
        raise ReviewRequired(f'须恰好新写 {SIZE} 条已批准的正文')
    check_routes(stock, rule_rows(patched), w)
    return patched, changes


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, ROOT, stock.parent))
    ):
        raise ReviewRequired('输出须是仓库和输入树外尚不存在的 TEMP 目录')
    w = read_witness()
    approvals = read_approvals(w)
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, {a.key for a in approvals})
    original = read_rules_file(stock)
    check_sources(
        rule_rows(original),
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        approvals,
    )
    patched, changes = patch_rules(
        original, read_rules_file(tree / RULES), approvals, w
    )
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
                writes=[asdict(c) for c in changes],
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
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, type=Path, help='完整合并层目录')
    p.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    p.add_argument('--output', required=True, type=Path, help='全新 TEMP 输出目录')
    opts = p.parse_args()
    try:
        delta, total = write_layer(opts.baseline, opts.stock, opts.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        p.error(str(error))
    print(f'仅写入 rules.csv $text：{delta} 条；合并台账：{total:,} 条')
    print(opts.output.resolve())


if __name__ == '__main__':
    main()

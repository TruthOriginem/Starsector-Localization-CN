"""Replay the 31 approved RC9 fleet and contact greeting bodies."""

import argparse
import csv
import json
import re
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from para_tranz.temporary_scripts.rule_body_academy import COLUMNS, FIELDS, KEY
from para_tranz.temporary_scripts.rule_body_fireall_dialogue_hubs_rc9 import (
    INTERCEPT,
    INTERCEPT_TRIGGER,
    ROOT,
)
from para_tranz.temporary_scripts.rule_body_fireall_dialogue_hubs_rc9 import (
    read_witness as read_shared_witness,
)
from para_tranz.temporary_scripts.rule_body_firebest50 import files_in
from para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 import (
    Rows,
    check_sources,
    read_ledger,
    scan_bindings,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    check_options,
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS = Path(__file__).with_suffix('.json')
COUNTS = {'OpenCommLink': 16, 'PickGreeting': 15}
BUCKETS = {
    'PickGreeting': 231,
    'OpenCommLink': 185,
    'PopulateOptions': 371,
    INTERCEPT_TRIGGER: 1,
}
LOCALIZED_SCRIPTS = {
    'lppExcubitorResponseSevenDaysA',
    'lppExcubitorResponseSevenDaysB',
    'ZGRomkiScanOfferOptCheck',
}
SET_TOOLTIP = (
    'SetEnabled ZGR_OMKIscanOfferRedux false\nSetTooltip ZGR_OMKIscanOfferRedux '
)
LITERAL = re.compile(r'"[^"\\\n\r$]+"')


class Witness(TypedDict):
    buckets: dict[str, list[str]]
    refs: dict[str, list[str]]
    controls: dict[str, list[str]]
    preexisting_scripts: dict[str, tuple[str, str]]


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ReviewRequired(reason)


def read_witness(path: Path = WITNESS) -> Witness:
    w: Witness = json.loads(path.read_text(encoding='utf-8'))
    require(
        {name: len(ids) for name, ids in w['buckets'].items()} == BUCKETS,
        '固定后继桶大小或作用域不符',
    )
    ids = [rid for ids in w['buckets'].values() for rid in ids]
    require(
        len(ids) == len(set(ids)) and w['buckets'][INTERCEPT_TRIGGER] == [INTERCEPT],
        '固定桶有重复项或拦截规则不符',
    )
    require(
        w['refs'].keys() == COUNTS.keys()
        and all(len(ids) == 4 for ids in w['refs'].values())
        and all(len(fields) == len(FIELDS) for fields in w['controls'].values()),
        '固定调用者或控制字段不符',
    )
    require(
        w['preexisting_scripts'].keys() == LOCALIZED_SCRIPTS, '缺少经审核的既有显示脚本'
    )
    for rid, (en, zh) in w['preexisting_scripts'].items():
        prefix = SET_TOOLTIP if rid == 'ZGRomkiScanOfferOptCheck' else 'AddText '
        require(
            en != zh
            and all(
                s.startswith(prefix) and LITERAL.fullmatch(s[len(prefix) :])
                for s in (en, zh)
            ),
            f'{rid}：已审核脚本须仅变更单个显示字面量',
        )
    return w


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        require(next(rows, []) == COLUMNS, '问候白名单表头不符')
        approvals = []
        for key, orig, trans in rows:
            match = KEY.fullmatch(key)
            en, zh = json.loads(orig), json.loads(trans)
            if (
                not match
                or not isinstance(en, str)
                or not isinstance(zh, str)
                or en == zh
                or check_rule_text(en, zh)
                or [s.count('\n\n') for s in rule_text_alternatives(en)]
                != [s.count('\n\n') for s in rule_text_alternatives(zh)]
            ):
                raise ReviewRequired(f'{key}：正文变量、备选或段落边界无效')
            approvals.append(Approval(key, match[1], en, zh))
    require(
        len(approvals) == len({a.rule_id for a in approvals}) == sum(COUNTS.values()),
        '白名单须包含 31 个不同问候正文',
    )
    return approvals


def check_routes(
    stock: Rows, base: Rows, w: Witness, approvals: list[Approval], ledger: set[str]
) -> None:
    ids = {a.rule_id for a in approvals}
    callers = {rid for refs in w['refs'].values() for rid in refs}
    require(w['controls'].keys() == ids | callers, '白名单或冻结的根、调用者集合漂移')
    require(
        Counter(stock[rid]['trigger'] for rid in ids) == COUNTS,
        '问候入口类型或数量不符',
    )
    controls = w['controls'] | {INTERCEPT: read_shared_witness()['fields'][INTERCEPT]}
    for rows, is_stock in ((stock, True), (base, False)):
        buckets: dict[str, list[str]] = {trigger: [] for trigger in BUCKETS}
        for rid, row in rows.items():
            if row['trigger'] in buckets:
                buckets[row['trigger']].append(rid)
        require(buckets == w['buckets'], '四个完整有序桶或拦截作用域漂移')
        pubs, refs = scan_bindings(rows, set(COUNTS))
        require(
            not any(pubs.values()) and refs == w['refs'], '问候调用者或选项发布漂移'
        )
        for rid, fields in controls.items():
            current = [rows[rid][f] for f in FIELDS]
            require(
                current[:-1] == fields[:-1]
                and (
                    current[-1] == fields[-1]
                    or (not is_stock and check_options(fields[-1], current[-1]) is None)
                ),
                f'{rid}：根、调用者或拦截控制漂移',
            )

    for bucket, ids_in_bucket in w['buckets'].items():
        for rid in ids_in_bucket:
            before, after = stock[rid], base[rid]
            prefix = f'rules.csv#{rid}$'
            require(before['conditions'] == after['conditions'], f'{rid}：桶内条件漂移')
            if before['options'] != after['options']:
                require(
                    prefix + 'options' in ledger
                    and check_options(before['options'], after['options']) is None,
                    f'{rid}：选项缺少台账或选项控制漂移',
                )
            if before['text'] != after['text']:
                require(prefix + 'text' in ledger, f'{rid}：既有正文缺少台账')
            if rid in LOCALIZED_SCRIPTS:
                en, zh = w['preexisting_scripts'][rid]
                wanted = zh if prefix + 'script' in ledger else en
                require(
                    bucket == 'PopulateOptions'
                    and before['script'] == en
                    and after['script'] == wanted,
                    f'{rid}：已审核显示脚本漂移',
                )
            else:
                require(before['script'] == after['script'], f'{rid}：非审核脚本漂移')


def patch_rules(
    stock: str, base: str, w: Witness, approvals: list[Approval], ledger: set[str]
) -> tuple[str, list[Change]]:
    stock_rows = rule_rows(stock)
    check_routes(stock_rows, rule_rows(base), w, approvals, ledger)
    patched, changes, already = apply_batch(base, stock, approvals, column='text')
    require(
        not already and len(changes) == sum(COUNTS.values()), '须恰好新写 31 个正文'
    )
    check_routes(
        stock_rows, rule_rows(patched), w, approvals, ledger | {c.key for c in changes}
    )
    return patched, changes


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    require(
        output != temp
        and output.is_relative_to(temp)
        and not output.exists()
        and not any(output.is_relative_to(p) for p in (ROOT, baseline, stock.parent)),
        '输出须是独立且不存在的 TEMP 目录',
    )
    w, approvals = read_witness(), read_approvals()
    tree = baseline / 'overlay'
    files = files_in(tree)
    prior = read_ledger(baseline, files, {a.key for a in approvals})
    keys = {r[2] for r in prior if r[1] == RULES}
    stock_text, base_text = map(read_rules_file, (stock, tree / RULES))
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    check_sources(rule_rows(stock_text), old, donor, approvals)
    patched, changes = patch_rules(stock_text, base_text, w, approvals, keys)
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    require(
        files.keys() == after.keys()
        and {
            name
            for name, path in files.items()
            if path.read_bytes() != after[name].read_bytes()
        }
        == {RULES},
        '输出文件集变化或写入溢出 rules.csv',
    )
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    for name, rows in (
        ('result.json', delta),
        ('verified-mapped.json', prior + delta),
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
            json.dumps(rows, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), len(prior) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='完整合并层目录')
    parser.add_argument('--stock', type=Path, required=True, help='RC9 原版 rules.csv')
    parser.add_argument('--output', type=Path, required=True, help='全新 TEMP 输出目录')
    args = parser.parse_args()
    try:
        delta, total = write_layer(args.baseline, args.stock, args.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        parser.error(str(error))
    print(f'仅写入 rules.csv $text：{delta} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

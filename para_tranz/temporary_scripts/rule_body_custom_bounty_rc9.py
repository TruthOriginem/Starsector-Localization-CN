"""把两种个人悬赏的十段正文迁入隔离 RC9 数据层，不改奖励、派发或选项。"""

import argparse
import csv
import json
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from .rule_body_academy import COLUMNS
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, check_sources, read_ledger
from .rule_data_guards import VARIABLE, check_rule_text, rule_rows
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / 'rule_body_custom_bounty_rc9.tsv'
WITNESS = HERE / 'rule_body_custom_bounty_rc9.json'
APPROVED = frozenset(
    (
        'CBPirate',
        'CBPather1',
        'CBPather2LuddicChurch',
        'CBDeserter',
        'CBDeserterSoldier',
        'CBDeserterFaithful',
        'CBMerc',
        'CBRemnantPlus',
        'CBTrader',
        'CBMercUW',
    )
)
CONTROLS = frozenset(('CBPirateAristo', 'CBPather1Aristo'))
CALLERS = frozenset(
    ('MCBShowBounty', 'MCBShowBountyBar', 'ucbShowBounty', 'ucbShowBountyBar')
)


class Witness(TypedDict):
    buckets: dict[str, list[str]]
    rows: Rows
    callers: list[str]
    cases: dict[str, list[str]]
    highlighted: dict[str, list[list[str]]]


def read_batch() -> tuple[list[Approval], Witness]:
    approvals: list[Approval] = []
    with MANIFEST.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('个人悬赏正文白名单表头不符')
        for key, en_json, zh_json in rows:
            en, zh = json.loads(en_json), json.loads(zh_json)
            rid = key.removeprefix('rules.csv#').removesuffix('$text')
            if (
                key != f'rules.csv#{rid}$text'
                or rid not in APPROVED
                or not isinstance(en, str)
                or not isinstance(zh, str)
                or not en
                or not zh
                or en == zh
                or 'OR' in en.splitlines()
                or 'OR' in zh.splitlines()
                or check_rule_text(en, zh)
            ):
                raise ReviewRequired(f'{key}：正文、标记或白名单不符')
            approvals.append(Approval(key, rid, en, zh))
    witness: Witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    rule_ids = APPROVED | CONTROLS
    observed = [rid for ids in witness['buckets'].values() for rid in ids]
    if (
        len(approvals) != len(APPROVED)
        or {a.rule_id for a in approvals} != APPROVED
        or len(observed) != len(rule_ids)
        or set(observed) != rule_ids
        or set(witness['cases']) != rule_ids
        or set(witness['callers']) != CALLERS
        or set(witness['highlighted']) != APPROVED
        or set(witness['rows']) != (rule_ids | CALLERS)
    ):
        raise ReviewRequired('个人悬赏派发见证不完整')
    return approvals, witness


def check_controls(
    stock: Rows,
    current: Rows,
    approvals: list[Approval],
    witness: Witness,
    ledger: set[str],
) -> None:
    buckets = witness['buckets']
    for table in (stock, current):
        actual = {trigger: [] for trigger in buckets}
        for rid, row in table.items():
            if row['trigger'] in actual:
                actual[row['trigger']].append(rid)
        callers = {
            rid
            for rid, row in table.items()
            if 'showBountyDetail' in row['script']
            or any(trigger in row['script'] for trigger in buckets)
        }
        if actual != buckets or callers != CALLERS:
            raise ReviewRequired('个人悬赏成组派发顺序或发布者变化')
    by_id = {a.rule_id: a for a in approvals}
    for rid, row in witness['rows'].items():
        if stock.get(rid) != row:
            raise ReviewRequired(f'{rid}：原版条件、派发或正文变化')
        expected = row.copy()
        if rid in CALLERS and f'rules.csv#{rid}$options' in ledger:
            if not row['options'].endswith(':Continue'):
                raise ReviewRequired(f'{rid}：发布者原版选项变化')
            expected['options'] = row['options'].removesuffix(':Continue') + ':继续'
        if rid in by_id and by_id[rid].key in ledger:
            expected['text'] = by_id[rid].translation
        if current.get(rid) != expected:
            raise ReviewRequired(f'{rid}：合并层控制字段或批准正文跟台账不符')
    for a in approvals:
        row = stock[a.rule_id]
        spec = witness['highlighted'][a.rule_id]
        args = [arg for kind, arg in spec if kind == 'variable']
        counts = [Counter(VARIABLE.findall(text)) for text in (a.source, a.translation)]
        if (
            not args
            or len(set(args)) != len(spec)
            or row['script'] != 'Highlight ' + ' '.join(args)
            or row['options']
            or any(count[arg] != 1 for arg in args for count in counts)
        ):
            raise ReviewRequired(f'{a.key}：高亮变量或选项变化')


def patch_rules(
    stock: str,
    current: str,
    old: Rows,
    donor: Rows,
    approvals: list[Approval],
    witness: Witness,
    ledger: set[str],
) -> tuple[str, list[Change], int]:
    stock_rows = rule_rows(stock)
    check_sources(stock_rows, old, donor, approvals)
    check_controls(stock_rows, rule_rows(current), approvals, witness, ledger)
    patched, changes, already = apply_batch(current, stock, approvals, column='text')
    if set(already) != (ledger & {a.key for a in approvals}) or (already and changes):
        raise ReviewRequired('个人悬赏正文回执不一致，或只应用了部分条目')
    check_controls(
        stock_rows,
        rule_rows(patched),
        approvals,
        witness,
        ledger | {c.key for c in changes},
    )
    return patched, changes, len(already)


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, stock.parent, ROOT))
    ):
        raise ReviewRequired('输出须是仓库和输入目录之外的全新 TEMP 目录')
    approvals, witness = read_batch()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, set())
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    patched, changes, already = patch_rules(
        read_rules_file(stock),
        read_rules_file(tree / RULES),
        old,
        donor,
        approvals,
        witness,
        {row[2] for row in ledger if row[:2] == ['csv', RULES]},
    )
    output.mkdir(parents=True, exist_ok=False)
    target = output / 'overlay'
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    if files.keys() != after.keys() or {
        name
        for name, path in files.items()
        if path.read_bytes() != after[name].read_bytes()
    } != ({RULES} if changes else set()):
        raise ReviewRequired('输出文件集变化或写入溢出 rules.csv')
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    for filename, data in (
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
        (output / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), already, len(ledger) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    args = parser.parse_args()
    try:
        written, already, total = replay(args.baseline, args.stock, args.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        parser.error(str(error))
    print(
        f'仅写入 rules.csv $text：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )


if __name__ == '__main__':
    main()

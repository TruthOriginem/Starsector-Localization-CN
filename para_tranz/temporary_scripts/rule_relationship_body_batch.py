"""Merge the reviewed RC9 faction-relationship bodies into the isolated data layer."""

import argparse
import csv
import json
import re
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import (
    CONDITION,
    check_options,
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_context31 import read_context_manifest
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    Change,
    apply_batch,
    read_rules_file,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    read_manifest as read_first_manifest,
)
from para_tranz.temporary_scripts.rule_options_state import (
    read_proof as read_state_proof,
)
from para_tranz.temporary_scripts.rule_options_state import (
    read_state_manifest,
)

MANIFEST = Path(__file__).with_name('rule_relationship_body_rc9.tsv')
WITNESSES = Path(__file__).with_name('rule_relationship_routes_rc9.json')
COLUMNS = ['old_key', 'rc9_original_json', 'rc8_translation_json']
KEY = re.compile(r'rules\.csv#([A-Za-z0-9_]+)\$text\Z')
ENTRY, LEAF, INTERCEPT = (
    'RelationshipLevelDesc',
    'RelLevelMoreDescription',
    'FireAllIntercept',
)
ROUTE = f'FireAll {LEAF}'
HOOK = 'gaATGkantasDenHostileOverride1'
SHAPE = {ENTRY: 94, LEAF: 16, INTERCEPT: 1}
ROUTE_COLUMNS = ('id', 'conditions', 'script', 'options')
BASE_COUNT = 13_160
BASE_RULE_COUNTS = {'options': 5_101, 'text': 2_861, 'script': 127}


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    result = []
    seen: set[str] = set()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.DictReader(stream, delimiter='\t', strict=True)
        if rows.fieldnames != COLUMNS:
            raise ReviewRequired('势力关系正文白名单表头不符')
        for row in rows:
            key = row['old_key']
            m = KEY.fullmatch(key)
            if (
                not m
                or key in seen
                or row.keys() != set(COLUMNS)
                or None in row.values()
            ):
                raise ReviewRequired(f'{key}：白名单键无效、重复或列数不符')
            en, zh = (json.loads(row[name]) for name in COLUMNS[1:])
            if not isinstance(en, str) or not isinstance(zh, str):
                raise ReviewRequired(f'{key}：白名单内容必须为 JSON 字符串')
            result.append(Approval(key, m[1], en, zh))
            seen.add(key)
    if len(result) != 74:
        raise ReviewRequired('势力关系正文白名单须恰含 74 条')
    return result


def route_layout(rows: dict[str, dict[str, str]]) -> dict[str, list[list[str]]]:
    result: dict[str, list[list[str]]] = {trigger: [] for trigger in SHAPE}
    for row in rows.values():
        if row['trigger'] in result:
            result[row['trigger']].append([row[k] for k in ROUTE_COLUMNS])
    return result


def verify_routes(
    stock: dict[str, dict[str, str]],
    baseline: dict[str, dict[str, str]],
    proof: dict[str, list[list[str]]],
) -> None:
    vanilla = route_layout(stock)
    merged = route_layout(baseline)
    if vanilla != proof or {t: len(rows) for t, rows in vanilla.items()} != SHAPE:
        raise ReviewRequired('RC9 原版势力关系入口、完整派发桶或拦截器漂移')
    for trigger, scripts in ((ENTRY, ('', ROUTE)), (LEAF, ('',))):
        if vanilla[trigger] != merged[trigger]:
            raise ReviewRequired(f'合并层 {trigger} 的规则或可执行结构漂移')
        for rid, conditions, script, options in vanilla[trigger]:
            if (
                options
                or script not in scripts
                or not stock[rid]['text'].strip()
                or not baseline[rid]['text'].strip()
                or any(
                    not CONDITION.fullmatch(line)
                    for line in conditions.split('\n')
                    if line
                )
            ):
                raise ReviewRequired(f'{rid}：仅接受已核查的显示与只读条件')
    ((rid, conditions, _, options),) = vanilla[INTERCEPT]
    # The faction-panel fake dialog has local and no entity override. FireAll sets
    # local.$fireAllTrigger to LEAF, which cannot pass the first Kanta condition.
    # Its existing localized labels are allowed; selectors and dispatch are not.
    if (
        rid != HOOK
        or not conditions.startswith('$fireAllTrigger == PopulateOptions\n')
        or len(merged[INTERCEPT]) != 1
        or merged[INTERCEPT][0][:-1] != vanilla[INTERCEPT][0][:-1]
        or check_options(options, merged[INTERCEPT][0][-1])
        or stock[HOOK]['text']
        or baseline[HOOK]['text']
    ):
        raise ReviewRequired('Kanta 原版拦截器的门槛、脚本或选项结构漂移')
    callers = {row[0] for row in vanilla[ENTRY] if row[2] == ROUTE}
    for rows in (stock, baseline):
        if {r['id'] for r in rows.values() if LEAF in r['script']} != callers:
            raise ReviewRequired('发现未审查的追加正文入口')


def apply_relationship_bodies(
    baseline: str,
    stock: str,
    original: str,
    localized: str,
    approvals: list[Approval],
    proof: dict[str, list[list[str]]],
) -> tuple[str, list[Change]]:
    base, vanilla, old, zh = map(rule_rows, (baseline, stock, original, localized))
    verify_routes(vanilla, base, proof)
    for a in approvals:
        if (
            a.source == a.translation
            or len(rule_text_alternatives(a.source)) != 1
            or len(rule_text_alternatives(a.translation)) != 1
            or check_rule_text(a.source, a.translation)
        ):
            raise ReviewRequired(f'{a.key}：须为单个正文且保持变量及标记')
        target = vanilla.get(a.rule_id, {})
        before = old.get(a.rule_id, {})
        translation = zh.get(a.rule_id, {})
        if (
            target.get('trigger') != ENTRY
            or target.get('script') != ROUTE
            or a.source != before.get('text')
            or a.translation != translation.get('text')
            or any(
                target[k] != before.get(k) or target[k] != translation.get(k)
                for k in ('trigger', *ROUTE_COLUMNS)
            )
        ):
            raise ReviewRequired(f'{a.key}：旧原文、旧译、入口或脚本不符')
    patched, changes, already = apply_batch(baseline, stock, approvals, column='text')
    if already or len(changes) != len(approvals):
        raise ReviewRequired('合并基线已有本批正文，拒绝重复计账')
    return patched, changes


def merge_ledger(
    previous: list[list[str]],
    approvals: list[Approval],
    base_rows: dict[str, dict[str, str]],
) -> tuple[list[list[str]], list[list[str]]]:
    if len(previous) != BASE_COUNT or any(
        len(row) != 4 or row[3] != 'verified_write' for row in previous
    ):
        raise ReviewRequired('须使用已有 13,160 条已写入记录的完整合并台账')
    keys = {(row[1], row[2]) for row in previous}
    counts = Counter(row[2].rpartition('$')[2] for row in previous if row[1] == RULES)
    if len(keys) != BASE_COUNT or counts != BASE_RULE_COUNTS:
        raise ReviewRequired('已有台账键重复或规则字段计数不符')
    context = read_context_manifest()
    if {a.rule_id for a in approvals} & {a.rule_id for a in context}:
        raise ReviewRequired('本批不可写入上批 31 条的所属规则')
    state = read_state_manifest(proof=read_state_proof())
    for a in (*read_first_manifest(), *context, *state):
        if (RULES, a.key) not in keys or base_rows.get(a.rule_id, {}).get(
            'options'
        ) != a.translation:
            raise ReviewRequired(f'{a.key}：已有选项层的台账或译文缺失')
    if any((RULES, a.key) in keys for a in approvals):
        raise ReviewRequired('本批台账与已合并条目有交叠')
    delta = [['csv', RULES, a.key, 'verified_write'] for a in approvals]
    return delta, previous + delta


def write_relationship_batch(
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
    if (
        output == temp
        or not output.is_relative_to(temp)
        or output.exists()
        or any(
            output.is_relative_to(p)
            for p in (baseline, stock.parent, original, localized)
        )
    ):
        raise ReviewRequired('输出须指向输入树外、TEMP 下尚不存在的目录')
    approvals = read_approvals()
    proof = json.loads(WITNESSES.read_text(encoding='utf-8'))
    previous = json.loads(
        (baseline / 'verified-mapped.json').read_text(encoding='utf-8')
    )
    raw = read_rules_file(baseline / 'overlay' / RULES)
    delta, ledger = merge_ledger(previous, approvals, rule_rows(raw))
    patched, changes = apply_relationship_bodies(
        raw,
        read_rules_file(stock),
        read_rules_file(original / RULES),
        read_rules_file(localized / RULES),
        approvals,
        proof,
    )
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(baseline / 'overlay', output / 'overlay')
    (output / 'overlay' / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger),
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
    return len(delta), len(ledger)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='13,160 条的合并数据层'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 合并目录')
    args = cli.parse_args()
    try:
        writes, total = write_relationship_batch(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'仅写入 rules.csv $text：{writes} 条；合并台账：{total:,} 条')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

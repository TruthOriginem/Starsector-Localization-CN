"""Replay the 20 reviewed RC9 option labels over the complete #63 data layer."""

import argparse
import csv
import json
import re
import shutil
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from tempfile import gettempdir

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import check_options, rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_option_manifest,
    read_rules_file,
    write_batch,
)
from para_tranz.temporary_scripts.rule_options_transaction import (
    Witness,
    freighter_ledger,
    option_selectors,
    read_freighter_approval,
)

MANIFEST = Path(__file__).with_name('rule_options_same_source_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_options_same_source_rc9.json')
BASE_SIZE = 13_295
BASE_RULES = {'options': 5112, 'script': 127, 'text': 2968}
# Also catch new literal comparisons outside DialogOptionSelected.
DIRECT = re.compile(r'^\s*\$option\s*(?:==|!=)\s*([A-Za-z0-9_]+)(?:\s|$)')


@dataclass(frozen=True)
class Batch:
    approvals: list[Approval]
    controls: dict[str, Witness]
    routes: dict[str, list[str]]
    held: dict[str, str]


def read_batch(manifest: Path = MANIFEST, witness: Path = WITNESS) -> Batch:
    approvals = read_option_manifest(manifest)
    data = json.loads(witness.read_text(encoding='utf-8'))
    publishers = {rid: Witness(*row) for rid, row in data['publishers'].items()}
    receivers = {rid: Witness(*row) for rid, row in data['receivers'].items()}
    routes, held = data['routes'], data['held']
    if (
        len(approvals) != 20
        or {a.rule_id for a in approvals} != publishers.keys()
        or publishers.keys() & receivers.keys()
        or {rid for ids in routes.values() for rid in ids} != receivers.keys()
        or len(routes) != 17
        or len(receivers) != 20
        or held.keys() != {'lptOfferTextBarRich'}
    ):
        raise ReviewRequired('同源选项清单与固定的发布者、接收者或暂挂项不符')
    actions = set()
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        if (
            a.source.splitlines() != [a.source]
            or a.translation.splitlines() != [a.translation]
            or option_selectors(a.source) != publishers[a.rule_id].selectors
            or a.source == a.translation
        ):
            raise ReviewRequired(f'{a.key}：只允许已核准的单标签及原动作优先级')
        old, new = (cell.rsplit(':', 1)[1] for cell in (a.source, a.translation))
        if old != old.strip() or new != new.strip() or old.count('"') != new.count('"'):
            raise ReviewRequired(f'{a.key}：标签边缘空白或引号布局不符')
        actions.add(a.source.split(':')[-2])
    if actions != routes.keys():
        raise ReviewRequired('同源选项清单的动作与固定派发证据不符')
    return Batch(approvals, publishers | receivers, routes, held)


def verify_controls(
    rows: dict[str, dict[str, str]], batch: Batch, *, stock: bool
) -> None:
    routes: dict[str, list[str]] = {action: [] for action in batch.routes}
    for rid, row in rows.items():
        for action in {
            m[1]
            for line in row['conditions'].split('\n')
            if (m := DIRECT.match(line)) and m[1] in routes
        }:
            routes[action].append(rid)
    for action, expected in batch.routes.items():
        if routes[action] != expected:
            raise ReviewRequired(f'{action}：派发候选或顺序变化')
    for rid, w in batch.controls.items():
        row = rows.get(rid)
        if row is None or (row['trigger'], row['conditions'], row['script']) != (
            w.trigger,
            w.conditions,
            w.script,
        ):
            raise ReviewRequired(f'{rid}：触发、条件或脚本变化')
        cell = row['options']
        if option_selectors(cell) != w.selectors or (
            cell and len(cell.split('\n')) != len(w.selectors)
        ):
            raise ReviewRequired(f'{rid}：选项动作、优先级或顺序变化')
    for rid, expected in batch.held.items():
        if rows.get(rid, {}).get('options') != expected:
            raise ReviewRequired(f'{rid}：#66 暂挂选项变化')
    for a in batch.approvals:
        allowed = (a.source,) if stock else (a.source, a.translation)
        if rows[a.rule_id]['options'] not in allowed:
            raise ReviewRequired(f'{a.key}：不符原版或精确批准译文')


def files_in(tree: Path) -> set[str]:
    return {p.relative_to(tree).as_posix() for p in tree.rglob('*') if p.is_file()}


def write_layer(
    baseline: Path,
    stock: Path,
    output: Path,
    batch: Batch,
    *,
    base_size: int = BASE_SIZE,
    base_rules: Mapping[str, int] = BASE_RULES,
) -> tuple[int, int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        not baseline.is_dir()
        or output == temp
        or not output.is_relative_to(temp)
        or output.exists()
        or any(
            output.is_relative_to(p)
            for p in (baseline, stock.parent, Path(__file__).resolve().parents[2])
        )
    ):
        raise ReviewRequired('须指定完整输入层、独立且尚不存在的 TEMP 输出目录')
    old_tree, new_tree = baseline / 'overlay', output / 'overlay'
    base_raw, stock_raw = (read_rules_file(p) for p in (old_tree / RULES, stock))
    base_rows, stock_rows = map(rule_rows, (base_raw, stock_raw))
    verify_controls(stock_rows, batch, stock=True)
    verify_controls(base_rows, batch, stock=False)
    freighter = read_freighter_approval()
    if base_rows.get(freighter.rule_id, {}).get('options') != freighter.translation:
        raise ReviewRequired('输入层缺少 #63 已核准的货船选项')
    # Reuse the transaction layer's schema/uniqueness and #63 receipt checks.
    ledger = freighter_ledger(baseline, freighter, already=True)
    files = files_in(old_tree)
    keys = {(row[1], row[2]): row for row in ledger}
    receipts = [['csv', RULES, a.key, 'verified_write'] for a in batch.approvals]
    applied = [
        base_rows[a.rule_id]['options'] == a.translation for a in batch.approvals
    ]
    if any(applied) != all(applied) or any(
        keys.get((RULES, row[2])) != (row if present else None)
        for row, present in zip(receipts, applied, strict=True)
    ):
        raise ReviewRequired('本批台账与实际选项不符，或输入只包含部分写入')
    if any((RULES, f'rules.csv#{rid}$options') in keys for rid in batch.held):
        raise ReviewRequired('#66 暂挂项不可写入台账')
    already = len(receipts) if all(applied) else 0
    expected_rules = Counter(base_rules)
    expected_rules['options'] += already
    if (
        len(ledger) != base_size + already
        or Counter(row[2].rpartition('$')[2] for row in ledger if row[1] == RULES)
        != expected_rules
        or any(row[3] != 'verified_write' or row[1] not in files for row in ledger)
    ):
        raise ReviewRequired('输入层台账不完整，或与 overlay 和规则字段计数不符')

    # Shared writer calls apply_batch: reverse-splice checks exact rules.csv bytes
    # outside the options allowlist, including comments and newline layout.
    delta = [] if already else receipts
    written, skipped = write_batch(
        old_tree / RULES, stock, output, approvals=batch.approvals
    )
    if (written, skipped) != (len(delta), already) or json.loads(
        (output / 'result.json').read_text(encoding='utf-8')
    ) != delta:
        raise ReviewRequired('写入回执与批准的增量不一致')

    def ignore_patched(directory: str, _names: list[str]) -> list[str]:
        return (
            [Path(RULES).name] if Path(directory) == (old_tree / RULES).parent else []
        )

    shutil.copytree(old_tree, new_tree, dirs_exist_ok=True, ignore=ignore_patched)
    if files_in(new_tree) != files or any(
        (old_tree / path).read_bytes() != (new_tree / path).read_bytes()
        for path in files
        if path != RULES or already
    ):
        raise ReviewRequired('输出 overlay 的文件集或非白名单字节变化')
    after = rule_rows(read_rules_file(new_tree / RULES))
    verify_controls(after, batch, stock=False)
    if any(after[a.rule_id]['options'] != a.translation for a in batch.approvals):
        raise ReviewRequired('回读未包含全部核准选项译文')
    merged = ledger + delta
    (output / 'verified-mapped.json').write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )
    return written, skipped, len(merged)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整 13,295 层或本批产物'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = cli.parse_args()
    try:
        written, already, total = write_layer(
            args.baseline, args.stock, args.output, read_batch()
        )
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )
    print(args.output.resolve())


if __name__ == '__main__':
    main()

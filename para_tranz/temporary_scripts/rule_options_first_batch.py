"""Replay only the 63 reviewed RC9 rules.csv option cells in an isolated overlay."""

import argparse
import csv
import json
import re
import tempfile
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from para_tranz.temporary_scripts.migrate_data_batch import (
    NEWLINE,
    RULES,
    ReviewRequired,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    OPTION_ID,
    check_options,
    rule_rows,
)
from para_tranz.utils.mapping import CsvMapItem

MANIFEST = Path(__file__).with_name('rule_options_first_batch_rc9.tsv')
COLUMNS = ['old_key', 'expected_options_json', 'approved_options_json']
KEY = re.compile(r'rules\.csv#([A-Za-z0-9_]+)\$options\Z')
OPTION_MAP = CsvMapItem('csv', RULES, 'id', ['options'])
NEUTRAL = {
    'Continue': ('继续', 53),
    '"Go on..."': ('"继续..."', 2),
    'Leave': ('离开', 7),
    'Cut the comm link': ('切断通讯链接', 1),
}


@dataclass(frozen=True)
class Approval:
    key: str
    rule_id: str
    source: str
    translation: str


@dataclass(frozen=True)
class Change:
    key: str
    before: str
    after: str


def read_option_manifest(path: Path) -> list[Approval]:
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.DictReader(stream, delimiter='\t', strict=True)
        if rows.fieldnames != COLUMNS:
            raise ReviewRequired('选项清单列名不符')
        approvals = []
        seen = set()
        for row in rows:
            key = row['old_key']
            match = KEY.fullmatch(key)
            if not match or key in seen or row.keys() != set(COLUMNS):
                raise ReviewRequired(f'{key}：清单键无效、重复或列数不符')
            if any(row[field] is None for field in COLUMNS[1:]):
                raise ReviewRequired(f'{key}：缺少批准值')
            source = json.loads(row['expected_options_json'])
            translation = json.loads(row['approved_options_json'])
            if not isinstance(source, str) or not isinstance(translation, str):
                raise ReviewRequired(f'{key}：批准值必须为 JSON 字符串')
            approvals.append(Approval(key, match[1], source, translation))
            seen.add(key)
    return approvals


def read_manifest(path: Path = MANIFEST) -> list[Approval]:
    approvals = read_option_manifest(path)
    labels: Counter[str] = Counter()
    for approval in approvals:
        key, source, translation = approval.key, approval.source, approval.translation
        if not all(len(s.splitlines()) == 1 for s in (source, translation)):
            raise ReviewRequired(f'{key}：首批仅支持单行选项')
        action, _, label = source.partition(':')
        neutral = NEUTRAL.get(label)
        if (
            not OPTION_ID.fullmatch(action)
            or neutral is None
            or translation != f'{action}:{neutral[0]}'
            or check_options(source, translation)
        ):
            raise ReviewRequired(f'{key}：不是已批准的中性选项结构')
        labels[label] += 1
    if labels != {label: count for label, (_, count) in NEUTRAL.items()}:
        raise ReviewRequired(f'首批清单应恰含 63 条，分类数量不符：{labels}')
    return approvals


def rule_csv_token(token: str, current: str, translation: str) -> str:
    # rule_rows normalizes CRLF; csv_sites retains each physical separator.
    separators = NEWLINE.findall(current)
    lines = translation.split('\n')
    if len(lines) != len(separators) + 1:
        raise ReviewRequired('写入将改变规则单元格的实际行数')
    value = lines[0] + ''.join(
        ending + line for ending, line in zip(separators, lines[1:], strict=True)
    )
    if token.startswith('"') or any(c in value for c in ',"\r\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def apply_batch(
    baseline: str,
    stock: str,
    approvals: list[Approval],
    *,
    column: Literal['options', 'text', 'script'] = 'options',
) -> tuple[str, list[Change], list[str]]:
    base_rows, stock_rows = rule_rows(baseline), rule_rows(stock)
    item = (
        OPTION_MAP if column == 'options' else CsvMapItem('csv', RULES, 'id', [column])
    )
    field = {'options': '选项', 'text': '正文', 'script': '脚本'}[column]
    base_sites = csv_sites(baseline, RULES, item)
    edits = []
    changes = []
    already_applied = []
    changed_values = {}
    for approval in approvals:
        key, rid = approval.key, approval.rule_id
        if key != f'rules.csv#{rid}${column}':
            raise ReviewRequired(f'{key}：不是指定规则的 ${column} 字段')
        base = base_rows.get(rid)
        original = stock_rows.get(rid)
        site = base_sites.get(key)
        if base is None or original is None or site is None:
            raise ReviewRequired(f'{key}：指定基底或 RC9 原版缺少{field}')
        if original[column] != approval.source:
            raise ReviewRequired(f'{key}：RC9 原版{field}与批准原文不符')
        if any(base[f] != original[f] for f in ('trigger', 'conditions')):
            raise ReviewRequired(f'{key}：基底触发或条件与 RC9 原版不符')
        current = normalize(site.value)
        if current != base[column]:
            raise ReviewRequired(f'{key}：CSV 字段定位结果不一致')
        if current == approval.translation:
            already_applied.append(key)
            continue
        if current != approval.source:
            raise ReviewRequired(f'{key}：基底已有其他内容，拒绝覆盖')
        token = baseline[site.start : site.end]
        value = rule_csv_token(token, site.value, approval.translation)
        edits.append((site, value))
        changes.append(Change(key, token, value))
        changed_values[rid] = approval.translation

    patched = splice(baseline, edits)
    patched_rows = rule_rows(patched)
    if list(base_rows) != list(patched_rows):
        raise ReviewRequired('写入后规则 ID 或顺序发生变化')
    for rid, row in base_rows.items():
        expected = (
            {**row, column: changed_values[rid]} if rid in changed_values else row
        )
        if patched_rows[rid] != expected:
            raise ReviewRequired(f'{rid}：写入偏离批准的 ${column} 字段')
    patched_sites = csv_sites(patched, RULES, item)
    reverse = [(patched_sites[entry.key], entry.before) for entry in changes]
    if splice(patched, reverse) != baseline:
        raise ReviewRequired('还原批准字段后，文件与基底不一致')
    return patched, changes, already_applied


def rules_file(path: Path) -> Path:
    return path / 'overlay' / RULES if path.is_dir() else path


def read_rules_file(path: Path) -> str:
    return path.read_bytes().decode('utf-8', errors='surrogateescape')


def write_batch(
    baseline: Path,
    stock: Path,
    output: Path,
    *,
    approvals: list[Approval] | None = None,
) -> tuple[int, int]:
    output = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    if output == temp or not output.is_relative_to(temp) or output.exists():
        raise ReviewRequired('输出须指向 TEMP 下尚不存在的隔离目录')
    base_file, stock_file = rules_file(baseline).resolve(), stock.resolve()
    if approvals is None:
        approvals = read_manifest()
    patched, changes, already_applied = apply_batch(
        read_rules_file(base_file), read_rules_file(stock_file), approvals
    )
    output.mkdir(parents=True, exist_ok=False)
    result = output / 'overlay' / RULES
    result.parent.mkdir(parents=True, exist_ok=False)
    result.write_bytes(patched.encode('utf-8', errors='surrogateescape'))
    receipts = {
        'result.json': [['csv', RULES, e.key, 'verified_write'] for e in changes],
        'changes.json': {
            'baseline': str(base_file),
            'stock': str(stock_file),
            'approved_count': len(approvals),
            'writes': [asdict(e) for e in changes],
            'already_applied': already_applied,
        },
    }
    for name, value in receipts.items():
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
    return len(changes), len(already_applied)


def run_cli(
    description: str | None, load_approvals: Callable[[], list[Approval]]
) -> None:
    cli = argparse.ArgumentParser(description=description)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='基底层根目录或基底 rules.csv'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = cli.parse_args()
    try:
        written, already = write_batch(
            args.baseline, args.stock, args.output, approvals=load_approvals()
        )
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条')
    print(args.output.resolve() / 'overlay' / RULES)


def main() -> None:
    run_cli(__doc__, read_manifest)


if __name__ == '__main__':
    main()

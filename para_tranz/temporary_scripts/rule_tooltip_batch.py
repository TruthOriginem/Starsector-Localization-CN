"""Replay the reviewed literal SetTooltip batch on a verified RC9 rules overlay."""

import argparse
import base64
import json
import re
import tempfile
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    ReviewRequired,
    Site,
    index,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_display_markup,
    rule_rows,
)
from para_tranz.utils.mapping import PARA_TRANZ_MAP, CsvMapItem

APPROVED_KEYS = Path(__file__).with_name('rule_tooltip_rc9_keys.txt')
KEY_PREFIX = 'rules.csv#'
KEY_SUFFIX = '$script'
ID = r'[A-Za-z_][A-Za-z_0-9]*'
TOOLTIP = re.compile(
    rf'(?P<pre>[ \t]*SetTooltip[ \t]+(?P<id>{ID})[ \t]+)'
    r'"(?P<label>[^"\\\r\n]+)"(?P<post>[ \t]*)'
)
DISABLED = re.compile(rf'[ \t]*SetEnabled[ \t]+({ID})[ \t]+false[ \t]*')
HIGHLIGHTS = re.compile(r'^[ \t]*!?SetTooltipHighlights(?=\s|$)')
SELECTOR = re.compile(r'[ \t]+(?:"([^"\\$]+)"|([^\s"\\$]+))(?=\s|$)')


@dataclass(frozen=True)
class Command:
    before: str
    after: str
    option: str
    source: str = ''
    translation: str = ''


def highlight_targets(scripts: Iterable[str]) -> set[str]:
    targets = set()
    for script in scripts:
        for line in script.split('\n'):
            if match := HIGHLIGHTS.match(line):
                selector = SELECTOR.match(line, match.end())
                if not selector:
                    raise ReviewRequired(
                        f'无法确定 SetTooltipHighlights 的选项 ID：{line}'
                    )
                targets.add(selector[1] or selector[2])
    return targets


def check_script(before: str, after: str, highlights: set[str]) -> list[Command] | None:
    left, right = before.split('\n'), after.split('\n')
    if len(left) != len(right):
        return None
    commands = []
    translated, disabled = set(), set()
    for old, new in zip(left, right, strict=True):
        if old == new:
            if not old.strip() or old.lstrip().startswith('#'):
                continue
            match = DISABLED.fullmatch(old)
            if not match:
                return None
            disabled.add(match[1])
            commands.append(Command(old, new, match[1]))
            continue
        src, dst = TOOLTIP.fullmatch(old), TOOLTIP.fullmatch(new)
        if not src or not dst or (src['pre'], src['post']) != (dst['pre'], dst['post']):
            return None
        option, label, translation = src['id'], src['label'], dst['label']
        if (
            option in highlights
            or not label.strip()
            or not translation.strip()
            or VARIABLE.search(label)
            or VARIABLE.search(translation)
            or check_display_markup(label, translation)
        ):
            return None
        translated.add(option)
        commands.append(Command(old, new, option, label, translation))
    return commands if translated and disabled <= translated else None


def quote_csv(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def replace_field(raw: str, site: Site, commands: list[Command]) -> str:
    if raw[site.start : site.end] != quote_csv(site.value):
        raise ReviewRequired('脚本字段的 CSV 引号与定位结果不符')
    physical = re.split(r'(\r\n?|\n)', site.value)
    instructions = iter(commands)
    for i in range(0, len(physical), 2):
        line = physical[i]
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        command = next(instructions, None)
        if not command or line != command.before:
            raise ReviewRequired('脚本行与显示参数见证不符')
        physical[i] = command.after
    if next(instructions, None) is not None:
        raise ReviewRequired('显示参数见证含多余脚本行')
    return quote_csv(''.join(physical))


def verify_overlay(
    before: str, edits: list[tuple[Site, str]], expected: dict[str, str]
) -> str:
    after = splice(before, edits)
    old_rows, new_rows = rule_rows(before), rule_rows(after)
    if list(old_rows) != list(new_rows) or not expected.keys() <= old_rows.keys():
        raise ReviewRequired('规则行的 ID 或顺序发生变化')
    for rid, row in old_rows.items():
        target = {**row, 'script': expected[rid]} if rid in expected else row
        if target != new_rows[rid]:
            raise ReviewRequired(f'{rid}：正文、选项或未批准字段发生变化')
    inverse = []
    shift = 0
    for site, replacement in sorted(edits, key=lambda edit: edit[0].start):
        start = site.start + shift
        inverse.append(
            (Site(start, start + len(replacement), ''), before[site.start : site.end])
        )
        shift += len(replacement) - (site.end - site.start)
    if splice(after, inverse) != before:
        raise ReviewRequired('存在批准脚本字段之外的字节变化')
    return after


def read_rules(root: Path) -> str:
    return (root / RULES).read_bytes().decode('utf-8', errors='surrogateescape')


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'localization', 'core', 'baseline', 'output'):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    output = args.output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    if output == temp or not output.is_relative_to(temp) or output.exists():
        cli.error('输出须指向临时目录下尚不存在的隔离路径')

    approved = APPROVED_KEYS.read_text(encoding='utf-8').splitlines()
    keys = set(approved)
    if (
        len(keys) != len(approved)
        or len(keys) != 65
        or not all(
            key.startswith(KEY_PREFIX) and key.endswith(KEY_SUFFIX) for key in keys
        )
    ):
        raise ReviewRequired('SetTooltip 试写白名单不完整')
    ledger = json.loads((args.baseline / 'result.json').read_text(encoding='utf-8'))
    seen = set()
    for row in ledger:
        if row[1] == RULES and row[2] in keys:
            if row[0] != 'csv' or row[2] in seen or row[3] == 'verified_write':
                raise ReviewRequired(f'{row[2]}：规则台账状态不符')
            seen.add(row[2])
            row[3] = 'verified_write'
    if seen != keys:
        raise ReviewRequired('上批台账缺少批准词条')

    raw_original, raw_local, raw_stock, raw_base = map(
        read_rules,
        (args.original, args.localization, args.core, args.baseline / 'overlay'),
    )
    original, local, stock, base = map(
        rule_rows, (raw_original, raw_local, raw_stock, raw_base)
    )
    highlights = highlight_targets(
        row[field] for row in stock.values() for field in ('conditions', 'script')
    )
    (item,) = (
        i for i in PARA_TRANZ_MAP if isinstance(i, CsvMapItem) and i.path == RULES
    )
    base_sites, stock_sites = (
        index(text, RULES, item) for text in (raw_base, raw_stock)
    )
    edits = []
    expected = {}
    witnesses = []
    for key in approved:
        rid = key.removeprefix(KEY_PREFIX).removesuffix(KEY_SUFFIX)
        if not all(rid in table for table in (original, local, stock, base)):
            raise ReviewRequired(f'{key}：缺少旧版或新版规则')
        old, zh, new = (table[rid] for table in (original, local, stock))
        if old != new or any(
            old[f] != zh[f] or new[f] != base[rid][f] for f in ('trigger', 'conditions')
        ):
            raise ReviewRequired(f'{key}：原版规则或旧译的执行条件发生变化')
        if not (commands := check_script(new['script'], zh['script'], highlights)):
            raise ReviewRequired(f'{key}：脚本差异不能限定在普通提示的显示参数')
        site, stock_site = base_sites[key], stock_sites[key]
        if (
            normalize(site.value) != new['script']
            or site.value != stock_site.value
            or raw_base[site.start : site.end]
            != raw_stock[stock_site.start : stock_site.end]
        ):
            raise ReviewRequired(f'{key}：基底脚本与 RC9 原版不符')
        edits.append((site, replace_field(raw_base, site, commands)))
        expected[rid] = zh['script']
        witnesses.extend(
            (rid, c.before, c.after, c.option, c.source, c.translation)
            for c in commands
        )

    patched = verify_overlay(raw_base, edits, expected)
    counts = Counter('SetTooltip' if w[4] else 'SetEnabled' for w in witnesses)
    if counts != {'SetTooltip': 67, 'SetEnabled': 52}:
        raise ReviewRequired(f'脚本命令数量与复核结果不符：{counts}')
    result = output / 'overlay' / RULES
    result.parent.mkdir(parents=True, exist_ok=False)
    result.write_bytes(patched.encode('utf-8', errors='surrogateescape'))
    (output / 'result.json').write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    (output / 'tooltip-commands.b64.tsv').write_text(
        ''.join(
            '\t'.join(base64.b64encode(s.encode('utf-8')).decode('ascii') for s in row)
            + '\n'
            for row in witnesses
        ),
        encoding='utf-8',
    )
    print(
        f'已试写 {len(expected)} 条脚本，仅改 {counts["SetTooltip"]} 个提示；'
        f'保留 {counts["SetEnabled"]} 个禁用命令'
    )


if __name__ == '__main__':
    main()

"""Replay labels and tooltips for the six legacy starts in RC9's standard mode."""

import argparse
import csv
import json
import re
import shutil
from pathlib import Path
from tempfile import gettempdir
from typing import NamedTuple

from para_tranz.utils.mapping import CsvMapItem

from .migrate_data_batch import csv_sites, normalize, splice
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, read_ledger
from .rule_data_guards import check_display_markup, check_options, rule_rows
from .rule_options_display_rc9 import indexes
from .rule_options_first_batch import (
    RULES,
    ReviewRequired,
    read_rules_file,
    rule_csv_token,
)
from .rule_tooltip_batch import highlight_targets

MANIFEST = Path(__file__).with_suffix('.tsv')
STARTS = {
    'ngcWolfStart': 'ngcWolf',
    'ngcWayfarerStart': 'ngcWayfarer',
    'ngcExplorerStart': 'ngcExplorer',
    'ngcMercStart': 'ngcMerc',
    'ngcRandomStart': 'ngcRandom',
    'ngcSpacerStart': 'ngcSpacer',
}
SPACER = 'ngcSpacerStart'
EXT_SPACER = 'ngcSpacerStartExt'
TRIGGER = 'AddNewGameChoices'
FIELDS = ('options', 'script')
COLUMNS = (
    'rule_id',
    'option_id',
    'label_en_json',
    'label_zh_json',
    'tooltip_en_json',
    'tooltip_zh_json',
)
TOOLTIP = re.compile(r'SetTooltip (\w+) "((?:[^"\\\x00-\x1f]|\\["n])+)"')
ESCAPES = re.compile(r'\\["n]')
OPTION = re.compile(r'(\d+):(\w+):(.+)')


class Start(NamedTuple):
    rule: str
    action: str
    options: tuple[str, str]
    script: tuple[str, str]


def check(condition: bool, description: str) -> None:
    if not condition:
        raise ReviewRequired(description)


def validate(start: Start) -> None:
    old, new = start.options
    a, b = OPTION.fullmatch(old), OPTION.fullmatch(new)
    check(
        bool(
            a
            and b
            and a.groups()[:2] == b.groups()[:2]
            and a[2] == start.action
            and old != new
            and not check_options(old, new)
        ),
        f'{start.rule}：需要同序号、同 ID 的一个选项',
    )
    en, zh = start.script
    t, u = TOOLTIP.fullmatch(en), TOOLTIP.fullmatch(zh)
    check(
        bool(
            t
            and u
            and t[1] == u[1] == start.action
            and en != zh
            and ESCAPES.findall(t[2]) == ESCAPES.findall(u[2])
            and not check_display_markup(ESCAPES.sub('', t[2]), ESCAPES.sub('', u[2]))
        ),
        f'{start.rule}：悬停目标、控制标记或转义漂移',
    )


def read_batch(path: Path = MANIFEST) -> list[Start]:
    result = []
    with path.open(encoding='utf-8', newline='') as f:
        rows = csv.reader(f, delimiter='\t', strict=True)
        check(tuple(next(rows, [])) == COLUMNS, '职业开局白名单表头不符')
        for row in rows:
            check(len(row) == 6, '职业开局白名单列数不符')
            rid, action, *cells = row
            values = [json.loads(s) for s in cells]
            check(
                all(isinstance(s, str) for s in values),
                f'{rid}：白名单内容必须是字符串',
            )
            start = Start(rid, action, tuple(values[:2]), tuple(values[2:]))
            validate(start)
            result.append(start)
    check(
        len(result) == len(STARTS)
        and {row.rule: row.action for row in result} == STARTS,
        '职业开局的六个成对候选不完整',
    )
    return result


def controls(rows: Rows, batch: list[Start], *, rc9: bool) -> None:
    graph = indexes(rows)
    check(
        not set(STARTS.values()).intersection(
            highlight_targets(row['script'] for row in rows.values())
        ),
        '职业悬停新增独立高亮，需重新核对',
    )
    init = rows['initNewGameChoices']
    check(
        init['trigger'] == 'InitNewGameChoices'
        and init['script'] == f'FireAll {TRIGGER}',
        '职业入口转发变化',
    )
    if rc9:
        ext = rows[EXT_SPACER]
        check(
            ext['trigger'] == TRIGGER
            and ext['conditions'] == '$extendedMode'
            and ext['options'].startswith('5:ngcSpacer:')
            and ext['script'].startswith('SetTooltip ngcSpacer "'),
            '扩展模式共享太空佬 ID 的原版分支变化',
        )
    for start in batch:
        row = rows[start.rule]
        gate = ['CheckSetting enableSpacerStart'] if start.rule == SPACER else []
        if rc9:
            gate.append('!$extendedMode')
        check(
            row['trigger'] == TRIGGER and row['conditions'] == '\n'.join(gate),
            f'{start.rule}：开局模式分流漂移',
        )
        publishers = (
            [start.rule, EXT_SPACER] if rc9 and start.rule == SPACER else [start.rule]
        )
        receiver = f'{start.action}Picked'
        check(
            graph['publishers'].get(start.action) == publishers
            and all(
                graph[key].get(start.action) == [receiver]
                for key in ('routes', 'prefix_routes')
            )
            and rows[receiver]['trigger'] == 'NewGameOptionSelected'
            and rows[receiver]['conditions'] == f'$option == {start.action}',
            f'{start.rule}：开局发布者或接收者变化',
        )


def patch_layer(
    stock: str,
    current: str,
    old: Rows,
    donor: Rows,
    batch: list[Start],
    receipts: set[str],
) -> tuple[str, set[str]]:
    original, overlay = rule_rows(stock), rule_rows(current)
    controls(old, batch, rc9=False)
    controls(original, batch, rc9=True)
    controls(overlay, batch, rc9=True)
    sites = csv_sites(current, RULES, CsvMapItem('csv', RULES, 'id', list(FIELDS)))
    edits, seen, expected = [], set(), {}
    for start in batch:
        rid = start.rule
        base = overlay[rid]
        expected[rid] = base.copy()
        check(
            original[rid]['text']
            == old[rid]['text']
            == donor[rid]['text']
            == base['text']
            == '',
            f'{rid}：职业选项出现额外正文',
        )
        check(original[rid]['conditions'] == base['conditions'], f'{rid}：条件漂移')
        for column in FIELDS:
            key = f'rules.csv#{rid}${column}'
            before, after = getattr(start, column)
            check(
                original[rid][column] == old[rid][column] == before
                and donor[rid][column] == after,
                f'{key}：RC8/RC9 原文或旧译漂移',
            )
            site = sites[key]
            value = normalize(site.value)
            check(
                base[column] == value and value in (before, after),
                f'{key}：占用或不再匹配原文',
            )
            expected[rid][column] = after
            if value == after:
                seen.add(key)
            else:
                token = current[site.start : site.end]
                edits.append(
                    (key, site, token, rule_csv_token(token, site.value, after))
                )
    keys = {key for key, *_ in edits}
    check(
        seen == receipts.intersection(seen | keys) and not (seen and keys),
        '职业标签和悬停必须同时迁移，且与回执一致',
    )
    patched = splice(current, [(site, new) for _, site, _, new in edits])
    final = rule_rows(patched)
    check(
        list(overlay) == list(final)
        and all(final[rid] == expected.get(rid, row) for rid, row in overlay.items()),
        '职业标签／悬停之外有变化',
    )
    shifted = csv_sites(patched, RULES, CsvMapItem('csv', RULES, 'id', list(FIELDS)))
    check(
        splice(patched, [(shifted[key], before) for key, _, before, _ in edits])
        == current,
        '逆向回写未恢复原字节',
    )
    return patched, keys


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    check(
        output != temp
        and not output.exists()
        and output.is_relative_to(temp)
        and not any(output.is_relative_to(p) for p in (baseline, stock.parent, ROOT)),
        '输出须是仓库和输入目录之外的全新 TEMP 目录',
    )
    batch = read_batch()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, set())
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    patched, keys = patch_layer(
        read_rules_file(stock),
        read_rules_file(tree / RULES),
        old,
        donor,
        batch,
        {key for loader, path, key, _ in ledger if (loader, path) == ('csv', RULES)},
    )
    output.mkdir(parents=True, exist_ok=False)
    target = output / 'overlay'
    shutil.copytree(tree, target)
    if keys:
        (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    out_files = files_in(target)
    check(
        out_files.keys() == files.keys()
        and {
            name
            for name in files
            if files[name].read_bytes() != out_files[name].read_bytes()
        }
        == ({RULES} if keys else set()),
        '有 rules.csv 之外的文件变化',
    )
    delta = [['csv', RULES, key, 'verified_write'] for key in sorted(keys)]
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
    ):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), len(ledger) + len(delta)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output'):
        cli.add_argument(f'--{name}', type=Path, required=True)
    args = cli.parse_args()
    try:
        count, total = replay(args.baseline, args.stock, args.output)
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'职业开局选项及悬停新增 {count} 个字段；合并回执 {total:,} 个。')


if __name__ == '__main__':
    main()

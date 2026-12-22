"""Rehome three RC8 option labels and check seven obsolete/merged rule anchors."""

import argparse
import csv
import io
import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import gettempdir
from zipfile import ZipFile

from .migrate_nonrule_followup import read_base, require
from .rule_body_display_overlay_rc9 import write_json
from .rule_body_firebest50 import files_in
from .rule_data_guards import check_options, rule_rows
from .rule_options_display_rc9 import indexes
from .rule_options_first_batch import RULES, Approval, apply_batch, read_rules_file

HERE = Path(__file__).resolve().parent
MOVED = {
    'GAFCSiyavongStonewallGreetOption1': 'gaFCsiyavongStonewallOpt',
    'ttDevMenuOption': 'DEVttMenuOption',
    'ttDevMenuOptionClose': 'DEVttOptionsBack',
}
NOT_LOADED = {
    'DevBarOOCtest': 'options',
    'DevBarHREtest': 'options',
    'DevBarLREtest': 'options',
    'DevBarSetMetEveryone': 'options',
    'DevBarReturn': 'options',
    'DevBarSetMetEveryone2': 'text',
}
ALIAS_OLD = 'ome_wontHireMerc'
ALIAS_CURRENT = 'ome_wontHire'
ALIAS_OPTION = '2:ome_convEnd:结束谈话'
ALIAS_RECEIVERS = ['ome_hireNoSel', 'ome_hireNoSelJerk']
DEV_IDS = (
    'DevBarEventTests',
    'DevBarEventTests2',
    'dev_barTests',
    'dev_barTestsReturn',
    'dev_barOOCfreeDrink',
    'dev_barHighRepEventTest',
    'dev_barLREtest',
    'dev_barPAAtest',
    'dev_barSetMetEveryone',
)
DEV_ROUTE = re.compile(r'\b(?:' + '|'.join(DEV_IDS) + r')\b', re.IGNORECASE)
ACTIONS = (
    'gaFC_siyavongStonewallScylla',
    'ttDev_optionsMenu',
    'ttDev_optionsMenuClose',
    'DEV_ttOptions',
    'defaultBack',
)
BUCKETS = (
    'GAFCSiyavongStonewallGreetOptions',
    'GAFCSiyavongStonewall',
    'TTDEVTestMenuOptions',
    'DEVttOptions',
)
CONTROLS = ('trigger', 'conditions', 'script')
EXTRA_RULES = (
    'GAFCSiyavongStonewallGreeting',
    'gaFCsiyavongGreeting',
    *MOVED,
    *MOVED.values(),
)

type Rows = dict[str, dict[str, str]]


@dataclass(frozen=True)
class Move:
    old: str
    new: str
    rc8: str
    rc9: str
    donor: str
    translation: str


def option_key(rule: str) -> str:
    return f'rules.csv#{rule}$options'


def snapshot(rows: Rows) -> dict[str, object]:
    index = indexes(rows)
    routes = {
        group: {action: index[group].get(action, []) for action in ACTIONS}
        for group in ('routes', 'prefix_routes', 'publishers')
    }
    buckets = {trigger: index['buckets'].get(trigger, []) for trigger in BUCKETS}
    patterns = {
        name: re.compile(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])')
        for name in (*ACTIONS, *BUCKETS)
    }
    refs = {name: [] for name in patterns}
    for rid, row in rows.items():
        active = '\n'.join(
            line
            for line in row['script'].splitlines()
            if not line.lstrip().startswith('#')
        )
        for name, pattern in patterns.items():
            if pattern.search(active):
                refs[name].append(rid)
    ids = {
        rid
        for group in (*routes.values(), buckets, refs)
        for members in group.values()
        for rid in members
    } | (rows.keys() & set(EXTRA_RULES))
    return {
        'routes': routes,
        'buckets': buckets,
        'script_refs': refs,
        'fields': {rid: [rows[rid][f] for f in CONTROLS] for rid in sorted(ids)},
    }


def check_devbar(rc8: Rows, donor: Rows, stock: Rows, layer: Rows, raw: str) -> None:
    comments: Rows = {}
    for row in csv.DictReader(io.StringIO(raw, newline=None)):
        if row['id'].startswith('#DevBar'):
            rid = row['id'][1:]
            require(rid not in comments, f'重复的 DevBar 注释 ID：{rid}')
            comments[rid] = row
    require(
        comments['DevBarEventTests']['options'].startswith('200:dev_barTests:')
        and comments['DevBarEventTests2']['script'] == 'FireAll DevBarEventTests',
        'DevBar 注释入口偏离原链路',
    )
    for version, rows in (('RC9', stock), ('overlay', layer)):
        require(
            not (comments.keys() & rows.keys()), f'{version}：DevBar 注释规则仍加载'
        )
        for rid, row in rows.items():
            active = '\n'.join(row[field] for field in (*CONTROLS, 'options'))
            require(
                not DEV_ROUTE.search(active), f'{version}/{rid}：发现旧 DevBar 路由'
            )
    for rid, field in NOT_LOADED.items():
        require(
            all(rc8[rid][f] == comments[rid][f] for f in (*CONTROLS, 'options', 'text'))
            and donor[rid][field] != rc8[rid][field],
            f'{rid}：RC9 注释内容或 RC8 译文来源已变',
        )


def scan_devbar_references(core: Path) -> dict[str, int]:
    signatures = tuple(name.lower().encode('ascii') for name in DEV_IDS)
    jars = sorted(core.glob('*.jar'))
    require(bool(jars), '缺少 RC9 原版核心 Jar，无法检查 DevBar 引用')
    entries = 0
    for jar in jars:
        with ZipFile(jar) as archive:
            for entry in archive.infolist():
                if entry.is_dir():
                    continue
                entries += 1
                body = archive.read(entry).lower()
                require(
                    not any(sig in body for sig in signatures),
                    f'发现旧标识：{jar.name}:{entry.filename}',
                )
    resources = [
        file
        for file in (core / 'data').rglob('*')
        if file.is_file()
        and file.suffix.lower()
        in {'.csv', '.json', '.txt', '.java', '.properties', '.xml'}
        and file != core / RULES
    ]
    for file in resources:
        data = file.read_bytes().lower()
        require(
            not any(sig in data for sig in signatures),
            f'发现旧 DevBar 资源标识：{file}',
        )
    return {'jars': len(jars), 'jar_entries': entries, 'text_resources': len(resources)}


def check_alias(
    rc8: Rows, donor: Rows, stock: Rows, layer: Rows, keys: set[tuple[str, str]]
) -> None:
    old, new, translated = rc8[ALIAS_OLD], stock[ALIAS_CURRENT], layer[ALIAS_CURRENT]
    require(
        ALIAS_OLD not in stock
        and ALIAS_OLD not in layer
        and old['options'] == new['options']
        and donor[ALIAS_OLD]['options']
        == donor[ALIAS_CURRENT]['options']
        == translated['options']
        == ALIAS_OPTION
        and (RULES, option_key(ALIAS_CURRENT)) in keys
        and not check_options(new['options'], translated['options']),
        '佣兵选项不是已试写的同一译文',
    )
    require(
        old['conditions']
        == '$ome_hireable score:100\nCallEvent $ome_eventRef atLimit $id\n$isMercenary'
        and new['conditions']
        == translated['conditions']
        == '$ome_hireable score:100\n#!CallEvent $ome_eventRef atLimit $id'
        and old['script']
        == new['script']
        == translated['script']
        == 'SetShortcut ome_convEnd "ESCAPE"'
        and old['trigger']
        == new['trigger']
        == translated['trigger']
        == 'PopulateOptionsHire'
        and all(
            indexes(rows)['routes'].get('ome_convEnd') == ALIAS_RECEIVERS
            for rows in (rc8, stock, layer)
        ),
        '佣兵选项的资格、快捷键或接收者变化',
    )


def replay(
    baseline: Path, stock: Path, rc8: Path, donor: Path, output: Path
) -> tuple[int, int, int]:
    baseline, stock, rc8, donor, output = (
        p.resolve() for p in (baseline, stock, rc8, donor, output)
    )
    temp, core = Path(gettempdir()).resolve(), stock.parents[2]
    require(stock == core / RULES, '须提供原版核心目录内的 rules.csv')
    require(
        output != temp
        and output.is_relative_to(temp)
        and not output.exists()
        and not any(
            output.is_relative_to(p) for p in (baseline, core, HERE.parents[1])
        ),
        '输出须为仓库及输入之外的全新 TEMP 目录',
    )
    tree, new_tree = baseline / 'overlay', output / 'overlay'
    files = files_in(tree)
    prior, keys = read_base(baseline, expected_counts=None)
    require(len(files) == 674, '须提供完整的 674 文件隔离层')
    raw_stock, raw_layer, raw_rc8, raw_donor = map(
        read_rules_file, (stock, tree / RULES, rc8, donor)
    )
    stock_rows, layer_rows, old_rows, donor_rows = map(
        rule_rows, (raw_stock, raw_layer, raw_rc8, raw_donor)
    )
    witness = json.loads(
        (HERE / 'rule_options_relocated_rc9_routes.json').read_text(encoding='utf-8')
    )
    for rows, expected in ((old_rows, 'rc8'), (stock_rows, 'rc9'), (layer_rows, 'rc9')):
        require(
            snapshot(rows) == witness[expected],
            f'{expected}：派发、有序桶或脚本见证不符',
        )
    exclusions = {(RULES, option_key(rid)) for rid in (*MOVED, ALIAS_OLD)} | {
        (RULES, f'rules.csv#{rid}${field}') for rid, field in NOT_LOADED.items()
    }
    require(not (exclusions & keys), '旧锚或核销键已存在写入回执')
    check_devbar(old_rows, donor_rows, stock_rows, layer_rows, raw_stock)
    check_alias(old_rows, donor_rows, stock_rows, layer_rows, keys)
    scanned = scan_devbar_references(core)

    moves = [
        Move(**entry)
        for entry in json.loads(
            (HERE / 'rule_options_relocated_rc9.json').read_text(encoding='utf-8')
        )
    ]
    require(
        [(e.old, e.new) for e in moves] == list(MOVED.items()), '迁位清单超出批准范围'
    )
    approvals = []
    for e in moves:
        require(
            e.old not in stock_rows
            and e.old not in layer_rows
            and e.new not in old_rows
            and old_rows[e.old]['options'] == e.rc8
            and donor_rows[e.old]['options'] == e.donor
            and not check_options(e.rc9, e.translation),
            f'{e.old}：旧锚、RC8 译文或 RC9 控制标记不符',
        )
        approvals.append(Approval(option_key(e.new), e.new, e.rc9, e.translation))
    patched, changes, already = apply_batch(raw_layer, raw_stock, approvals)
    require(not (changes and already), '输入只含部分迁位字段')
    for a in approvals:
        require(
            ((RULES, a.key) in keys) == (a.key in already), f'{a.key}：回执与译文不一致'
        )
    require(snapshot(rule_rows(patched)) == witness['rc9'], '写入后派发或接收者改变')
    rerun, second, seen = apply_batch(patched, raw_stock, approvals)
    require(
        rerun == patched and not second and len(seen) == len(approvals),
        '迁位不可重复回放',
    )

    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, new_tree)
    (new_tree / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(new_tree)
    expected = {RULES} if changes else set()
    require(
        files.keys() == after.keys()
        and {
            key for key, p in files.items() if p.read_bytes() != after[key].read_bytes()
        }
        == expected,
        '输出文件集改变，或发现批准字段之外的文件差异',
    )
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    write_json(output / 'result.json', delta)
    write_json(output / 'verified-mapped.json', prior + delta)
    write_json(
        output / 'changes.json',
        {'writes': [asdict(c) for c in changes], 'devbar_resource_scan': scanned},
    )
    return len(delta), len(already), len(prior) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'rc8', 'donor', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        written, seen, receipts = replay(
            args.baseline, args.stock, args.rc8, args.donor, args.output
        )
    except (OSError, csv.Error, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(f'迁位写入 {written}，已应用 {seen}，合并回执 {receipts:,}：{args.output}')


if __name__ == '__main__':
    main()

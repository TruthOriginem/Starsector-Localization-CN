"""Isolated RC9 candidate replay & native dispatch verification for
rules.csv sdtuRamSafehouse*."""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import (
    rule_key,
    verify_rule_receipts,
)
from .rule_body_display_overlay_rc9 import (
    HERE as SHARED_HERE,
)
from .rule_body_display_overlay_rc9 import (
    verify_readback,
    write_json,
)
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import (
    ROOT,
    Rows,
    read_ledger,
)
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS, options_shape
from .rule_data_guards import (
    check_display_markup,
    check_rule_text,
    rule_text_alternatives,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    apply_batch,
    read_rules_file,
    rule_rows,
)

LOCAL_HERE = Path(__file__).resolve().parent
MANIFEST = LOCAL_HERE / 'rule_sdtu_ram_safehouse_rc9.tsv'
PROBE = LOCAL_HERE / 'VerifySdtuRamSafehouse.java'

BUCKETS = {
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'SDTURamPrepOptions': 5,
    'SDTURamMarineCheck': 1,
    'SDTURamSafehouseFlavor': 2,
    'SDTURamSafehouseReactions': 8,
    'SDTURamWeaponCheck': 6,
    'SDTURamMacarioResponse': 2,
    'SDTURamMacarioWeaponCheck': 8,
    'SDTURamMacarioWeaponSword': 2,
    'SDTURamMacarioWeaponSword2': 1,
    'SDTURamMacarioWepDropOpt': 4,
    'SDTURamSafehouse11': 1,
    'SDTUMacarioIntroHub': 16,
}

NEIGHBOR_BODY_IDS = (
    'sdtuRamPrepareHub',
    'sdtuRamSafehouse0',
    'sdtuRamSafehouse1',
    'sdtuRamSafehouse2marines',
    'sdtuRamSafehouse3',
    'sdtuRamSafehouseReactionB',
    'sdtuRamSafehouseReactionC',
    'sdtuRamSafehouseReactionE',
    'sdtuRamSafehouse6',
    'sdtuRamMacarioMarineTry',
)
HELD_IDS = ('sdtuRamSafehouse5',)

HYPHEN_OPTION_LINE = re.compile(r'^([A-Za-z_][A-Za-z_0-9-]*):(.+)\Z')
MIN_BASELINE_RECEIPTS = 14055

# Expected external publishers across the entire rules.csv for every option ID in scope.
EXPECTED_PUBLISHERS = {
    'sdtu_ramPrepareHub': ['sdtuVolturnMeetRamOption'],
    'sdtu_ramSafehouse0': ['sdtuRamPrepDone'],
    'sdtu_ramSafehouse1': ['sdtuRamSafehouse0'],
    'sdtu_ramSafehouse2': ['sdtuRamSafehouse1'],
    'sdtu_ramSafehouse3': ['sdtuRamSafehouse2'],
    'sdtu_ramSafehouse4': ['sdtuRamSafehouse3'],
    'sdtu_ramSafehouse4prepWeapon': ['sdtuRamSafehouseReaction1'],
    'sdtu_ramSafehouse4holorecCheck': ['sdtuRamSafehouseReaction2'],
    'sdtu_ramSafehouse4prepWeaponRevenge': ['sdtuRamSafehouseReaction3'],
    'sdtu_ramSafehouse4makeshift': ['sdtuRamMakeshift0', 'sdtuRamMakeshift1'],
    'sdtu_ramMarines': ['sdtuRamSafehouseReaction4'],
    'sdtu_ramSafehouseReactionDnext': [],
    'sdtu_ramSafehouseHolorecOn': ['sdtuRamSafehouseReactionC'],
    'sdtu_ramSafehouseHolorecOff': ['sdtuRamSafehouseReactionC'],
    'sdtu_ramMarinesA': ['sdtuRamSafehouseReactionE'],
    'sdtu_ramSafehouse5': ['sdtuRamSafehouseReaction0', 'sdtuRamSafehouseReactionDto5'],
    'sdtu_ramSafehouse6': [
        'sdtuRamSafehouseReaction0b',
        'sdtuRamSafehouseReactionDto6',
    ],
    'sdtu_ramSafehouse7': ['sdtuRamSafehouse6'],
    'sdtu_ramSafehouse8': ['sdtuRamSafehouse7'],
    'sdtu_ramSafehouse9': ['sdtuRamSafehouse8'],
    'sdtu_ramSafehouseRevenge1': ['sdtuRamMacarioResponseA'],
    'sdtu_ramSafehouseRevenge2': ['sdtuRamMacarioResponseA'],
    'sdtu_ramSafehouseRevenge3': ['sdtuRamMacarioResponseA'],
    'sdtu_ramSafehouse9wepCheck': [
        'sdtuRamMacarioResponseA',
        'sdtuRamMacarioResponseB',
    ],
    'sdtu_ramSafehouse10wepCheck2': [],
    'sdtu_ramMacarioMarineTry': ['sdtuRamMacarioWeaponDropOpt1'],
    'sdtu_ramSafehouse10a': ['sdtuRamMacarioWeaponDropOpt2s'],
    'sdtu_ramSafehouse10b': ['sdtuRamMacarioWeaponDropOpt2'],
    'sdtu_ramSafehouse10c': ['sdtuRamMacarioWeaponDropOpt3'],
    'sdtu_ramSafehouse10': [],
    'sdtu_ramSafehouse10-2': ['sdtuRamSafehouse10'],
    'sdtu_ramSafehouse10-3': ['sdtuRamSafehouse10'],
}


@dataclass(frozen=True)
class ManifestItem:
    action: str
    group: str
    key: str
    rule_id: str
    field: str
    inventory_status: str
    rc8_source: str
    rc9_source: str
    rc8_translation: str
    candidate_zh: str | None
    stock_row: dict[str, str]
    reason: str


def read_manifest(path: Path = MANIFEST) -> list[ManifestItem]:
    lines = path.read_text(encoding='utf-8').splitlines()
    require(len(lines) >= 2, '清单文件为空')
    cols = lines[0].split('\t')
    expected_cols = [
        'action',
        'group',
        'key',
        'rule_id',
        'field',
        'inventory_status',
        'rc8_source_json',
        'rc9_source_json',
        'rc8_translation_json',
        'candidate_zh_json',
        'stock_row_json',
        'reason',
    ]
    require(cols == expected_cols, f'清单表头不符: {cols}')
    items: list[ManifestItem] = []
    seen: set[str] = set()
    for line in lines[1:]:
        parts = line.split('\t')
        require(len(parts) == len(expected_cols), f'清单列数不符: {line}')
        (
            action,
            group,
            key,
            rid,
            field,
            inv_status,
            rc8_src_j,
            rc9_src_j,
            rc8_zh_j,
            cand_zh_j,
            stock_row_j,
            reason,
        ) = parts
        require(
            key not in seen
            and action in ('migrate', 'hold')
            and field in ('text', 'options')
            and key == f'rules.csv#{rid}${field}',
            f'无效清单行: {key}',
        )
        seen.add(key)
        rc8_src, rc9_src, rc8_zh, cand_zh, stock_row = map(
            json.loads, (rc8_src_j, rc9_src_j, rc8_zh_j, cand_zh_j, stock_row_j)
        )
        items.append(
            ManifestItem(
                action=action,
                group=group,
                key=key,
                rule_id=rid,
                field=field,
                inventory_status=inv_status,
                rc8_source=rc8_src,
                rc9_source=rc9_src,
                rc8_translation=rc8_zh,
                candidate_zh=cand_zh,
                stock_row=stock_row,
                reason=reason,
            )
        )
    require(len(items) == 32, f'预期 32 条 pending 台账项，实际 {len(items)}')
    return items


def check_hyphen_options(before: str, after: str) -> None:
    old_lines, new_lines = before.split('\n'), after.split('\n')
    require(len(old_lines) == len(new_lines) == 2, 'sdtuRamSafehouse10 选项行数不为 2')
    for old_line, new_line in zip(old_lines, new_lines, strict=True):
        m_old = HYPHEN_OPTION_LINE.fullmatch(old_line)
        m_new = HYPHEN_OPTION_LINE.fullmatch(new_line)
        require(
            m_old is not None
            and m_new is not None
            and m_old[1] == m_new[1]
            and m_old[1] in ('sdtu_ramSafehouse10-2', 'sdtu_ramSafehouse10-3')
            and bool(m_new[2].strip())
            and m_old[2] != m_new[2]
            and check_display_markup(m_old[2], m_new[2]) is None,
            f'连字符选项格式或 ID 不一致: {old_line!r} -> {new_line!r}',
        )


def guard(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    keys: set[str],
    items: list[ManifestItem],
) -> tuple[list[tuple[str, Approval]], list[ManifestItem]]:
    require(len(stock) == 10627 and list(stock) == list(base), '全表规则 ID 或顺序漂移')

    # Verify full buckets & option structures
    for trigger, count in BUCKETS.items():
        ordered = [k for k, r in stock.items() if r['trigger'] == trigger]
        require(
            len(ordered) == count
            and ordered == [k for k, r in base.items() if r['trigger'] == trigger],
            f'{trigger}: 桶成员或顺序漂移',
        )
        for rid in ordered:
            a, b = stock[rid], base[rid]
            require(
                a['conditions'] == b['conditions']
                and options_shape(a['options']) == options_shape(b['options']),
                f'{rid}: 匹配分数、谓词或菜单结构漂移',
            )

    # Verify all option publishers across the ENTIRE 10,627-row rules.csv
    for oid, expected_pubs in EXPECTED_PUBLISHERS.items():
        actual_pubs = []
        for rid, row in stock.items():
            for line in row['options'].splitlines():
                if not line.strip() or line.lstrip().startswith('#'):
                    continue
                parts = line.split(':')
                if (len(parts) == 2 and parts[0] == oid) or (
                    len(parts) == 3 and parts[1] == oid
                ):
                    actual_pubs.append(rid)
        require(
            actual_pubs == expected_pubs,
            f'选项 {oid} 外部发布者漂移: {actual_pubs} != {expected_pubs}',
        )

    # Verify every manifest item against RC8, RC9, donor, and baseline
    approvals: list[tuple[str, Approval]] = []
    holds: list[ManifestItem] = []
    for item in items:
        rid, field = item.rule_id, item.field
        require(
            item.key not in keys
            and stock.get(rid) == item.stock_row
            and base.get(rid, {}).get(field) == item.rc9_source
            and all(
                base[rid][other] == stock[rid][other] or rule_key(rid, other)[2] in keys
                for other in stock[rid]
                if other != field
            )
            and old.get(rid, {}).get(field) == item.rc8_source
            and stock[rid][field] == item.rc9_source
            and donor.get(rid, {}).get(field) == item.rc8_translation,
            f'{item.key}: RC8/RC9/基底/旧译门槛不符',
        )
        if item.action == 'hold':
            require(
                rid == 'sdtuRamSafehouse5'
                and item.candidate_zh is None
                and check_rule_text(item.rc9_source, item.rc8_translation) is not None,
                f'{item.key}: 暂挂项条件异常',
            )
            holds.append(item)
            continue

        zh = item.candidate_zh
        require(
            isinstance(zh, str) and bool(zh.strip()) and zh != item.rc9_source,
            f'{item.key}: 译文无效',
        )
        assert isinstance(zh, str)
        if field == 'options':
            check_hyphen_options(item.rc9_source, zh)
        else:
            require(
                check_rule_text(item.rc9_source, zh) is None
                and len(rule_text_alternatives(item.rc9_source))
                == len(rule_text_alternatives(zh))
                == 1
                and item.rc9_source.count('\n') == zh.count('\n'),
                f'{item.key}: 正文标记或段落数校验失败',
            )
            if rid == 'sdtuRamSafehouse9':
                require(
                    item.rc9_source.count('$playerName') == zh.count('$playerName') == 1
                    and '$' not in item.rc9_source.replace('$playerName', '')
                    and '$' not in zh.replace('$playerName', ''),
                    f'{item.key}: $playerName 变量校验失败',
                )
            else:
                require(
                    '$' not in item.rc9_source and '$' not in zh,
                    f'{item.key}: 出现未预期 $ 变量',
                )
            if rid == 'sdtuRamSafehouse4':
                require(
                    stock[rid]['script'].startswith('SetTextHighlights "Oxana Hyder"')
                    and item.rc9_source.count('Oxana Hyder')
                    == zh.count('Oxana Hyder')
                    == 1,
                    f'{item.key}: Oxana Hyder 高亮目标校验失败',
                )
        approvals.append((field, Approval(item.key, rid, item.rc9_source, zh)))
    require(len(approvals) == 31 and len(holds) == 1, '迁移/暂挂数量校验失败')
    return approvals, holds


def apply_expected_tokens(text: str) -> str:
    return text.replace('$playerName', 'Alex Fixture')


def dispatch(
    stock: Path,
    before: Path,
    after: Path,
    structured: Path,
    out: Path,
    tables: tuple[Rows, Rows, Rows],
    migrated_text_ids: list[str],
) -> None:
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), 'RC9 随附 JRE 缺失')
    classes = out / 'classes'
    classes.mkdir()
    logging = out / 'log4j.properties'
    logging.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-d',
            str(classes),
            '-cp',
            str(core / '*'),
            str(SHARED_HERE / 'VerifyAddTextSmall.java'),
            str(PROBE),
        ],
        cwd=out,
        check=True,
    )

    traces: list[bytes] = []
    cargos: list[bytes] = []
    menus_by_label: dict[str, dict[str, list[str]]] = {}
    bodies_by_label: dict[str, dict[str, str]] = {}

    for label, path, rows in zip(
        ('stock', 'baseline', 'overlay'),
        (stock, before, after),
        tables,
        strict=True,
    ):
        root = out / f'input-{label}'
        target = root / RULES
        target.parent.mkdir(parents=True)
        shutil.copyfile(path, target)
        oracle = out / f'expected-{label}.json'
        trace = out / f'trace-{label}.json'
        bodies = out / f'bodies-{label}.json'
        menus = out / f'menus-{label}.json'
        cargo = out / f'cargo-{label}.json'
        write_json(
            oracle,
            {
                'rows': {
                    rid: row['text']
                    for rid, row in rows.items()
                    if rid.startswith('sdtu')
                },
                'targets': migrated_text_ids,
                'neighbors': list(NEIGHBOR_BODY_IDS),
                'held': list(HELD_IDS),
                'buckets': BUCKETS,
            },
        )
        jars = [] if label == 'stock' else [structured / j for j in JARS]
        log_path = out / f'dispatch-{label}.log'
        with log_path.open('wb') as log:
            result = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={logging.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    os.pathsep.join(map(str, [classes, *jars, core / '*'])),
                    PROBE.stem,
                    str(root),
                    str(oracle),
                    str(trace),
                    str(bodies),
                    str(menus),
                    str(cargo),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-25:]))
        traces.append(trace.read_bytes())
        cargos.append(cargo.read_bytes())
        bodies_by_label[label] = json.loads(bodies.read_bytes())
        menus_by_label[label] = json.loads(menus.read_bytes())

    require(
        traces[0] == traces[1] == traces[2],
        '实际菜单、获胜规则、高亮、音频或内存轨迹不一致',
    )
    parsed_cargos = [json.loads(c) for c in cargos]
    require(
        parsed_cargos[1] == parsed_cargos[2]
        and all(
            c.get('grenade_rev1_marines_sit') == 16
            and c.get('spray_norev_marines_stand') == 10
            for c in parsed_cargos
        ),
        f'RemoveCommodity marines 扣除结果不一致或未实际扣除: {parsed_cargos}',
    )
    require(
        menus_by_label['baseline'] != menus_by_label['overlay'],
        '候选菜单相对基底未更新',
    )
    for m_key, items in menus_by_label['overlay'].items():
        if 'sdtu_ramSafehouse10-2' in [x.split(':', 1)[0] for x in items]:
            require(
                items == ['sdtu_ramSafehouse10-2:坐下', 'sdtu_ramSafehouse10-3:站起'],
                f'候选 Sit/Stand 菜单文案异常: {m_key} -> {items}',
            )

    for label, rows in zip(('stock', 'baseline', 'overlay'), tables, strict=True):
        actual = bodies_by_label[label]
        for body_key, rendered in actual.items():
            rid = body_key.split('@', 1)[0]
            expected = apply_expected_tokens(rows[rid]['text'].strip())
            require(
                rendered.strip() == expected,
                f'{label}: {body_key} 实际渲染正文不符',
            )
    for body_key, val in bodies_by_label['baseline'].items():
        rid = body_key.split('@', 1)[0]
        if rid in NEIGHBOR_BODY_IDS or rid in HELD_IDS:
            require(
                bodies_by_label['overlay'].get(body_key) == val,
                f'邻项或暂挂项正文发生意外变化: {body_key}',
            )


def write_evidence_tsv(
    out: Path,
    items: list[ManifestItem],
    bodies_stock: dict[str, str],
    bodies_base: dict[str, str],
    bodies_overlay: dict[str, str],
    menus_overlay: dict[str, list[str]],
) -> None:
    cols = [
        'key',
        'action',
        'group',
        'inventory_status',
        'external_publishers',
        'native_evidence_keys',
        'rc8_source',
        'rc9_source',
        'candidate_zh',
        'reason',
    ]
    rows_out = ['\t'.join(cols)]
    for item in items:
        rid = item.rule_id
        ev_keys = sorted(k for k in bodies_overlay if k.startswith(rid + '@'))
        if item.field == 'options':
            ev_keys = sorted(
                k
                for k, v in menus_overlay.items()
                if any(x.startswith('sdtu_ramSafehouse10-2:') for x in v)
            )
        else:
            for k in ev_keys:
                assert k in bodies_stock and k in bodies_base and k in bodies_overlay
        cond_tokens = set(
            re.findall(r'[A-Za-z_][A-Za-z_0-9-]*', item.stock_row['conditions'])
        )
        opt_tokens = (
            {
                line.split(':')[1] if line.count(':') == 2 else line.split(':')[0]
                for line in item.rc9_source.splitlines()
                if ':' in line and not line.lstrip().startswith('#')
            }
            if item.field == 'options'
            else set()
        )
        pubs = []
        for oid, p_list in EXPECTED_PUBLISHERS.items():
            if oid in cond_tokens or oid in opt_tokens:
                pubs.append(f'{oid}<-{p_list}')
        row = [
            item.key,
            item.action,
            item.group,
            item.inventory_status,
            ';'.join(pubs) if pubs else '(internal/trigger)',
            ';'.join(ev_keys[:3])
            + (f' (+{len(ev_keys) - 3})' if len(ev_keys) > 3 else ''),
            json.dumps(item.rc8_source, ensure_ascii=False),
            json.dumps(item.rc9_source, ensure_ascii=False),
            json.dumps(item.candidate_zh, ensure_ascii=False),
            item.reason,
        ]
        rows_out.append(
            '\t'.join(x.replace('\t', ' ').replace('\n', '\\n') for x in row)
        )
    (out / 'per_key_evidence.tsv').write_text(
        '\n'.join(rows_out) + '\n', encoding='utf-8', newline='\n'
    )


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, structured)),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES
        and stock.is_file()
        and PROBE.is_file()
        and all((structured / j).is_file() for j in JARS),
        '缺少原版或四 Jar 输入',
    )
    items = read_manifest()
    tree = baseline / 'overlay'
    before = tree / RULES
    files = files_in(tree)
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(ROOT / p / RULES))
        for p in ('original', 'localization')
    )

    pending_keys = {i.key for i in items}
    prior = read_ledger(baseline, files, pending_keys)
    receipts = {(kind, path, key) for kind, path, key, _ in prior}
    csv_keys = {key for kind, path, key in receipts if kind == 'csv' and path == RULES}
    require(
        len(prior) >= MIN_BASELINE_RECEIPTS, f'基底回执数不足 {MIN_BASELINE_RECEIPTS}'
    )
    verify_rule_receipts(stock_rows, base_rows, receipts)

    approvals, holds = guard(stock_rows, base_rows, old, donor, csv_keys, items)
    patched = raw_base
    changes: list[Change] = []
    fields = {a.key: (a.rule_id, f) for f, a in approvals}
    for f in ('text', 'options'):
        group = [a for field, a in approvals if field == f]
        patched, delta, already = apply_batch(patched, raw_stock, group, column=f)
        require(len(delta) == len(group) and not already, f'{f}: 并非全新精确写入')
        repeat, repeated, seen = apply_batch(patched, raw_stock, group, column=f)
        require(
            repeat == patched and not repeated and len(seen) == len(group),
            f'{f}: 二次拼接非幂等',
        )
        changes.extend(delta)

    merged = rule_rows(patched)
    expected_targets = {(rid, f) for rid, f in fields.values()}
    verify_rule_receipts(
        stock_rows, merged, receipts | {rule_key(rid, f) for rid, f in expected_targets}
    )
    require(
        {
            (rid, f)
            for rid in base_rows
            for f in base_rows[rid]
            if base_rows[rid][f] != merged[rid][f]
        }
        == expected_targets,
        '实际字段差分与清单不符',
    )

    with TemporaryDirectory(prefix='sdtu-safehouse-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        stage.mkdir()
        target_overlay = stage / 'overlay'
        shutil.copytree(tree, target_overlay)
        after = target_overlay / RULES
        after.write_bytes(patched.encode('utf-8', 'surrogateescape'))
        after_files = files_in(target_overlay)
        require(
            files.keys() == after_files.keys()
            and {
                k for k in files if files[k].read_bytes() != after_files[k].read_bytes()
            }
            == {RULES},
            '非 rules.csv 数据文件发生意外变化',
        )

        # 1. Native full-table 4-Jar CSV merger + contiguous UTF-8 readback
        readback_manifest = stage / 'readback-manifest.tsv'
        readback_manifest.write_text(
            ''.join(f'{rid}\t{f}\n' for rid, f in fields.values()),
            encoding='utf-8',
            newline='\n',
        )
        native_log = verify_readback(core, before, after, readback_manifest, structured)
        (stage / 'native-readback.log').write_text(native_log, encoding='utf-8')
        print(native_log.strip())

        # 2. Native full-table multi-branch dispatch & commodity/highlight/option check
        migrated_text_ids = [rid for rid, f in fields.values() if f == 'text']
        dispatch(
            stock,
            before,
            after,
            structured,
            stage,
            (stock_rows, base_rows, merged),
            migrated_text_ids,
        )

        # 3. Receipts & evidence
        delta_receipts = [['csv', RULES, c.key, 'verified_write'] for c in changes]
        write_json(stage / 'result.json', delta_receipts)
        write_json(
            stage / 'changes.json',
            {
                'baseline': str(baseline),
                'stock': str(stock),
                'held': [h.key for h in holds],
                'writes': [asdict(c) for c in changes],
            },
        )
        write_json(stage / 'verified-mapped.json', prior + delta_receipts)
        write_evidence_tsv(
            stage,
            items,
            json.loads((stage / 'bodies-stock.json').read_bytes()),
            json.loads((stage / 'bodies-baseline.json').read_bytes()),
            json.loads((stage / 'bodies-overlay.json').read_bytes()),
            json.loads((stage / 'menus-overlay.json').read_bytes()),
        )
        stage.rename(out)
    return len(changes), len(prior) + len(changes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(
        f'PASS {total - count} + {count} = {total}; '
        'held 1 (sdtuRamSafehouse5$text); 673 unchanged data files'
    )


if __name__ == '__main__':
    main()

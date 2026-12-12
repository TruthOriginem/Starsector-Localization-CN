"""Verify and export RC9 Imoinu cluster new visible terms as stage:0 drafts."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import tempfile
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts import export_rc9_new_rule_terms as base_export
from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.rc9_imoinu_new_terms.manifest import (
    ALREADY_COVERED_KEYS,
    CLUSTER_FIRST_RULE_ID,
    CLUSTER_LAST_RULE_ID,
    COMMENTED_CLUSTER_RULES,
    DEV_DISPLAY_KEYS,
    DEV_RULE_IDS,
    DISPATCH_CONTROLS,
    NEW_VISIBLE_SPECS,
    NON_DISPLAY_CONTROL_KEYS,
    OLD_CONTROL_SOURCES,
    OUT_OF_CLUSTER_CLUES,
    REUSABLE_LEGACY_SPECS,
    SHADOWED_GREETING_SPECS,
    SUBTRIGGER_BUCKETS,
    TargetSpec,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.utils.util import String, contains_chinese, contains_english

REPO = Path(__file__).resolve().parents[3]
VERSION_CONTEXT = '版本：0.98.5a-RC9'

HIGHLIGHT_CMD = re.compile(
    r'^[ \t]*(?:Highlight|SetTextHighlights)[ \t]+"((?:\\.|[^"\\\r\n])+)"[ \t]*$',
    re.M,
)
ADD_TEXT_SMALL_CMD = re.compile(
    r'^[ \t]*AddTextSmall[ \t]+"((?:\\.|[^"\\\r\n])+)"'
    r'(?:[ \t]+(?:highlight|positive|negative|good|bad))?[ \t]*$',
    re.M,
)
SET_TOOLTIP_CMD = re.compile(
    r'^[ \t]*SetTooltip[ \t]+([A-Za-z0-9_]+)[ \t]+"((?:\\.|[^"\\\r\n])+)"[ \t]*$',
    re.M,
)
SDR_UNREST_CMD = re.compile(
    r'^[ \t]*SDR_CMD[ \t]+addSDInsurgentActivity[ \t]+1[ \t]+'
    r'"((?:\\.|[^"\\\r\n])+)"[ \t]*$',
    re.M,
)
OPTION_COND = re.compile(r'^[ \t]*\$option[ \t]*==[ \t]*([A-Za-z0-9_]+)[ \t]*$', re.M)
ANY_DISPLAY_CMD = re.compile(
    r'^[ \t]*(?:SetTooltip|AddTextSmall|AddText|Highlight|SetTextHighlights|'
    r'SDR_CMD[ \t]+addSDInsurgentActivity)\b',
    re.M,
)


class ExportRejected(ValueError):
    """Raised when RC9 stock, RC8 donor, baseline, or audit checks fail."""


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ExportRejected(message)


def _display_identity(value: str) -> str:
    return ' '.join(value.strip().strip('"').casefold().split())


def _legacy_display(old: dict[str, dict[str, str]]) -> set[str]:
    result: set[str] = set()
    for row in old.values():
        for col in ('text', 'options', 'script'):
            for value in base_export._display_parts(col, row[col]):
                for part in (value, *value.split('\nOR\n')):
                    ident = _display_identity(part)
                    if ident:
                        result.add(ident)
    return result


def _collect_publishers_and_consumers(
    rows: dict[str, dict[str, str]],
) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, list[str]]]:
    publishers: dict[str, list[str]] = defaultdict(list)
    consumers: dict[str, list[str]] = defaultdict(list)
    callers: dict[str, list[str]] = defaultdict(list)
    for rid, row in rows.items():
        for opt_id, _ in base_export.OPTION_LINE.findall(row['options']):
            publishers[opt_id.split(':')[-1]].append(rid)
        for m in OPTION_COND.finditer(row['conditions']):
            consumers[m.group(1)].append(rid)
        for line in row['script'].splitlines():
            stripped = line.strip()
            m_opt = re.match(r'\$option\s*=\s*([A-Za-z0-9_]+)\b', stripped)
            if m_opt:
                publishers[m_opt.group(1)].append(f'{rid}(script)')
            m_fire = re.match(r'(?:FireBest|FireAll)\s+([A-Za-z0-9_]+)\b', stripped)
            if m_fire:
                callers[m_fire.group(1)].append(rid)
    return publishers, consumers, callers


def _existing_base_export_keys() -> set[str]:
    keys = {
        f'rules.csv#{rid}${field}'
        for rid, fields in base_export.FIELDS.items()
        for field in fields
    }
    keys.update(f'rules.csv#{rid}$text' for rid in base_export.BACK_REPLIES)
    keys.update(
        f'rules.csv#{trigger}_tritachyon$text'
        for trigger in base_export.COMMISSION_BODIES
    )
    keys.add(f'rules.csv#{base_export.BOOK}$script')
    keys.add(f'rules.csv#{base_export.book.TARGET_RULE_ID}$script')
    first = base_export.reynard.OLD_NO_RULE
    keys.update(f'rules.csv#{first}${field}' for field in ('text', 'options'))
    for choice in base_export.reynard.approvals():
        keys.update(
            f'rules.csv#{choice.rule_id}${field}' for field in ('text', 'script')
        )
    return keys


def _verify_cluster_structure(
    stock_raw: str,
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
) -> list[str]:
    raw_rows = list(csv.DictReader(io.StringIO(stock_raw)))
    active_ids = [
        r['id'] for r in raw_rows if r.get('id') and not r['id'].startswith('#')
    ]
    _require(
        CLUSTER_FIRST_RULE_ID in active_ids and CLUSTER_LAST_RULE_ID in active_ids,
        'RC9 原版缺少 Imoinu 对话簇首尾锚点',
    )
    start = active_ids.index(CLUSTER_FIRST_RULE_ID)
    end = active_ids.index(CLUSTER_LAST_RULE_ID)
    _require(start < end, 'Imoinu 对话簇起止顺序异常')
    cluster_ids = active_ids[start : end + 1]

    commented = {r.get('id', '') for r in raw_rows if r.get('id', '').startswith('#')}
    for cid in COMMENTED_CLUSTER_RULES:
        _require(
            cid in commented and cid.lstrip('#') not in stock,
            f'{cid}: 注释未加载规则状态变化',
        )

    for trigger, expected_ids in SUBTRIGGER_BUCKETS.items():
        for name, table in (('RC9 原版', stock), ('基线', current)):
            actual = tuple(
                rid for rid, row in table.items() if row['trigger'] == trigger
            )
            _require(
                actual == expected_ids,
                f'{name} 子触发器桶 {trigger} 成员或顺序漂移',
            )

    for rid, (trigger, conds, req_script) in DISPATCH_CONTROLS.items():
        for name, table in (('RC9 原版', stock), ('基线', current)):
            row = table.get(rid, {})
            script_lines = row.get('script', '').splitlines()
            _require(
                row.get('trigger') == trigger
                and tuple(row.get('conditions', '').splitlines()) == conds
                and all(line in script_lines for line in req_script)
                and (rid != CLUSTER_FIRST_RULE_ID or tuple(script_lines) == req_script),
                f'{name} 控制派发 {rid} 漂移',
            )
    return cluster_ids


def _verify_script_spec(
    spec: TargetSpec,
    row: dict[str, str],
    publishers: dict[str, list[str]],
    old_display: set[str],
    callers: dict[str, list[str]],
) -> None:
    script = row['script']
    if spec.script_kind == 'tooltip':
        matches = SET_TOOLTIP_CMD.findall(script)
        _require(len(matches) == 1, f'{spec.key}: 期望恰好 1 条 SetTooltip')
        opt_id, tip = matches[0]
        _require(
            opt_id in publishers and contains_english(tip),
            f'{spec.key}: SetTooltip 目标选项无发布者或非英文',
        )
        _require(
            _display_identity(tip) not in old_display,
            f'{spec.key}: SetTooltip 文案与 RC8 同源',
        )
        _require(
            f'SetEnabled {opt_id} false' in script.splitlines(),
            f'{spec.key}: 缺少对应的 SetEnabled false 控制',
        )
    elif spec.script_kind == 'add_text_small':
        matches = ADD_TEXT_SMALL_CMD.findall(script)
        _require(len(matches) == 1, f'{spec.key}: 期望恰好 1 条 AddTextSmall')
        small = matches[0]
        _require(
            contains_english(small) and _display_identity(small) not in old_display,
            f'{spec.key}: AddTextSmall 非英文或与 RC8 同源',
        )
    elif spec.script_kind == 'highlight':
        matches = HIGHLIGHT_CMD.findall(script)
        _require(len(matches) == 1, f'{spec.key}: 期望恰好 1 条 Highlight')
        target = matches[0]
        _require(
            contains_english(target)
            and target.casefold() in row['text'].casefold()
            and _display_identity(target) not in old_display,
            f'{spec.key}: Highlight 目标与同规则正文脱节、非英文或与 RC8 同源',
        )
    elif spec.script_kind == 'sdr_unrest':
        matches = SDR_UNREST_CMD.findall(script)
        _require(
            len(matches) == 1 and contains_english(matches[0]),
            f'{spec.key}: 期望恰好 1 条带英文原因的 SDR_CMD addSDInsurgentActivity',
        )
        _require(
            _display_identity(matches[0]) not in old_display,
            f'{spec.key}: SDR_CMD 动荡原因与 RC8 同源',
        )
        _require(
            {
                'imoinuUmbraOfferHelpFuel',
                'imoinuUmbraOfferHelpSupplies',
                'imoinuUmbraOfferHelpWeapons',
            }
            <= set(callers.get('ARCduringStandoffUnrest', ())),
            f'{spec.key}: ARCduringStandoffUnrest 派发来源缺失',
        )
    else:
        raise ExportRejected(f'{spec.key}: 未知 script_kind={spec.script_kind}')


def _verify_target_specs(
    old: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    prior_pt: dict[str, dict[str, object]],
    vm_keys: set[str],
    audited_keys: set[str],
    base_keys: set[str],
) -> set[str]:
    old_display = _legacy_display(old)
    publishers, consumers, callers = _collect_publishers_and_consumers(stock)
    selected_keys: set[str] = set()

    for spec in NEW_VISIBLE_SPECS:
        key = spec.key
        _require(key not in selected_keys, f'{key}: 清单键重复')
        _require(key not in base_keys, f'{key}: 与 export_rc9_new_rule_terms 重复')
        _require(key not in vm_keys, f'{key}: 已在 verified-mapped 中收录')
        _require(
            spec.rule_id in stock and spec.rule_id in current,
            f'{spec.rule_id}: RC9 或基线缺少规则',
        )

        if spec.from_rc8_control:
            _require(
                spec.rule_id in old
                and old[spec.rule_id]['script']
                == OLD_CONTROL_SOURCES.get(spec.rule_id),
                f'{key}: RC8 原控制脚本不匹配',
            )
            pt_row = prior_pt.get(key)
            _require(
                pt_row is not None
                and pt_row.get('stage') == 5
                and pt_row.get('original')
                == pt_row.get('translation')
                == OLD_CONTROL_SOURCES[spec.rule_id]
                and key not in audited_keys,
                f'{key}: 既定 ParaTranz 项不是未改译的 stage:5 纯控制脚本',
            )
        else:
            _require(spec.rule_id not in old, f'{key}: RC8 已存在旧规则 ID')
            _require(key not in prior_pt, f'{key}: 已存在于 para_tranz/output')
            _require(key not in audited_keys, f'{key}: 已存在于审计台账')

        s_row = stock[spec.rule_id]
        c_row = current[spec.rule_id]
        _require(
            s_row['trigger'] == c_row['trigger'] == spec.trigger
            and tuple(s_row['conditions'].splitlines())
            == tuple(c_row['conditions'].splitlines())
            == spec.required_conditions
            and s_row[spec.field] == c_row[spec.field],
            f'{key}: 基线与 RC9 原版触发器、条件或目标格不一致',
        )
        if spec.trigger not in (
            'PickGreeting',
            'PopulateOptions',
            'DialogOptionSelected',
        ):
            _require(
                bool(callers.get(spec.trigger)),
                f'{key}: 子触发器 {spec.trigger} 无调用方',
            )
        if spec.trigger == 'DialogOptionSelected':
            m_opt = OPTION_COND.search(s_row['conditions'])
            _require(
                m_opt is not None and bool(publishers.get(m_opt.group(1))),
                f'{key}: 选项条件无发布者',
            )

        value = s_row[spec.field]
        _require(bool(value.strip()), f'{key}: 目标显示字段为空')

        if spec.field == 'text':
            parts = value.split('\nOR\n')
            _require(
                len(parts) == spec.expected_or_parts
                and len(set(parts)) == len(parts)
                and all(p.strip() and contains_english(p) for p in parts),
                f'{key}: 正文 OR 分段或英文原文校验失败',
            )
            _require(
                _display_identity(value) not in old_display
                and all(_display_identity(p) not in old_display for p in parts),
                f'{key}: 正文或 OR 分段命中 RC8 同源文本（含混合行冲突）',
            )
        elif spec.field == 'options':
            lines = value.splitlines()
            parsed = base_export.OPTION_LINE.findall(value)
            _require(
                len(parsed) == len(lines)
                and tuple(oid.split(':')[-1] for oid, _ in parsed)
                == spec.expected_option_ids,
                f'{key}: 选项 ID 或行数与规范不符',
            )
            for oid, label in parsed:
                bare = oid.split(':')[-1]
                _require(
                    bool(consumers.get(bare)),
                    f'{key}: 选项 {bare} 在 RC9 中无消费者',
                )
                _require(
                    contains_english(label)
                    and _display_identity(label) not in old_display,
                    f'{key}: 选项 {bare} 非英文或命中 RC8 同源标签',
                )
        else:
            _verify_script_spec(spec, s_row, publishers, old_display, callers)

        selected_keys.add(key)

    return selected_keys


def _verify_exclusions_and_reusable(
    old: dict[str, dict[str, str]],
    loc: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    prior_pt: dict[str, dict[str, object]],
    vm_keys: set[str],
    cluster_ids: list[str],
    selected_keys: set[str],
) -> list[dict[str, str]]:
    _, _, callers = _collect_publishers_and_consumers(stock)

    for rid in SUBTRIGGER_BUCKETS['ImoinuGreeting']:
        _require(
            current[rid]['conditions'] == stock[rid]['conditions'],
            f'{rid}: 问候派发条件漂移',
        )
    # 1. Verify the 4 shadowed ImoinuGreeting entries cannot outscore Again/PostSDR.
    _require(
        callers.get('ImoinuGreeting') == ['ImoinuUmbraGreeting'],
        'ImoinuGreeting 出现额外调用方',
    )
    _require(
        '$contact_printedFirstReturnGreeting score:2'
        in stock['ImoinuGreetDefaultAgain']['conditions'].splitlines()
        and '$global.askoniaStandoffCompleted score:10'
        in stock['ImoinuGreetPostSDR']['conditions'].splitlines(),
        'ImoinuGreet 基准高分规则条件漂移',
    )
    for sh in SHADOWED_GREETING_SPECS:
        row = stock.get(sh.rule_id, {})
        _require(
            row.get('trigger') == 'ImoinuGreeting'
            and row.get('conditions') == sh.conditions
            and 'score:' not in row.get('conditions', '')
            and len(row.get('conditions', '').splitlines()) == 1,
            f'{sh.key}: 遮蔽规则条件或评分变化',
        )
        if sh.same_as_rc8_id is not None:
            _require(
                row.get('text') == old.get(sh.same_as_rc8_id, {}).get('text'),
                f'{sh.key}: 与 RC8 旧文本不再一致',
            )

    # 2. Verify DEV-only rules are gated by $global.isDevMode.
    publishers, _, _ = _collect_publishers_and_consumers(stock)
    for dev_id in DEV_RULE_IDS:
        row = stock.get(dev_id, {})
        conds = row.get('conditions', '').splitlines()
        if row.get('trigger') == 'PopulateOptions':
            _require('$global.isDevMode' in conds, f'{dev_id}: 失去 isDevMode 门槛')
        else:
            m_opt = OPTION_COND.search(row.get('conditions', ''))
            _require(
                m_opt is not None
                and set(publishers.get(m_opt.group(1), ())) <= set(DEV_RULE_IDS),
                f'{dev_id}: DEV 选项出现非 DEV 发布者',
            )

    # 3. Verify 2 already-covered new greetings in candidate/successor baseline.
    for cov_key in ALREADY_COVERED_KEYS:
        rid = cov_key.split('#', 1)[1].split('$', 1)[0]
        _require(
            cov_key in vm_keys
            and current[rid]['text'] != stock[rid]['text']
            and contains_chinese(current[rid]['text']),
            f'{cov_key}: 已收录迁移问候缺失或退回英文',
        )

    # 4. Verify non-display control scripts contain no display commands.
    for ctrl_key in NON_DISPLAY_CONTROL_KEYS:
        rid, col = ctrl_key.split('#', 1)[1].split('$', 1)
        _require(col == 'script', f'{ctrl_key}: 非 script 字段不应在控制清单')
        _require(
            not ANY_DISPLAY_CMD.search(stock[rid]['script']),
            f'{ctrl_key}: 控制脚本中出现显示命令',
        )

    # 5. Verify reusable legacy fields against RC8 original + localization.
    reusable_list: list[dict[str, str]] = []
    reusable_keys: set[str] = set()
    for rspec in REUSABLE_LEGACY_SPECS:
        key = rspec.key
        reusable_keys.add(key)
        _require(
            key not in selected_keys
            and stock[rspec.rule_id]['trigger'] == rspec.trigger,
            f'{key}: 可复用项冲突或已在基线变动',
        )
        rc8_row = old.get(rspec.rc8_source_rule_id, {})
        loc_row = loc.get(rspec.rc8_source_rule_id, {})
        if rspec.field == 'text':
            rc8_en = rc8_row.get('text', '')
            rc8_zh = loc_row.get('text', '')
            _require(
                stock[rspec.rule_id]['text'] == rc8_en and contains_chinese(rc8_zh),
                f'{key}: RC8 正文复用源或旧译缺失',
            )
            orig_val = stock[rspec.rule_id]['text']
            rc8_src_key = f'rules.csv#{rspec.rc8_source_rule_id}$text'
        else:
            src_opts = dict(
                (oid.split(':')[-1], lbl)
                for oid, lbl in base_export.OPTION_LINE.findall(
                    rc8_row.get('options', '')
                )
            )
            loc_opts = dict(
                (oid.split(':')[-1], lbl)
                for oid, lbl in base_export.OPTION_LINE.findall(
                    loc_row.get('options', '')
                )
            )
            cur_opts = base_export.OPTION_LINE.findall(stock[rspec.rule_id]['options'])
            if rspec.option_id:
                _require(len(cur_opts) == 1, f'{key}: 复用单选项行数不符')
                label = cur_opts[0][1]
                _require(
                    src_opts.get(rspec.option_id) == label
                    and contains_chinese(loc_opts.get(rspec.option_id, '')),
                    f'{key}: RC8 选项标签复用源或旧译缺失',
                )
                rc8_zh = loc_opts[rspec.option_id]
                rc8_src_key = (
                    f'rules.csv#{rspec.rc8_source_rule_id}$options#{rspec.option_id}'
                )
            else:
                _require(
                    stock[rspec.rule_id]['options'] == rc8_row.get('options', '')
                    and contains_chinese(loc_row.get('options', '')),
                    f'{key}: RC8 多行选项复用源或旧译缺失',
                )
                rc8_zh = loc_row['options']
                rc8_src_key = f'rules.csv#{rspec.rc8_source_rule_id}$options'
            orig_val = stock[rspec.rule_id]['options']

        if key in vm_keys:
            expected = rc8_zh
            if rspec.option_id:
                expected = orig_val.partition(':')[0] + ':' + rc8_zh
            _require(
                current[rspec.rule_id][rspec.field] == expected,
                f'{key}: 复用回执与译文不符',
            )
            continue
        _require(
            current[rspec.rule_id][rspec.field] == orig_val,
            f'{key}: 无回执的复用项发生变化',
        )
        reusable_list.append(
            {
                'key': key,
                'trigger': rspec.trigger,
                'original': orig_val,
                'rc8_source_key': rc8_src_key,
                'rc8_source_translation': rc8_zh,
                'note': rspec.note,
            }
        )

    # 6. Verify complete disjoint partition of all candidate fields in the cluster.
    discovered: set[str] = set()
    for rid in cluster_ids:
        for col in ('text', 'options', 'script'):
            if not stock[rid][col].strip():
                continue
            k = f'rules.csv#{rid}${col}'
            pt = prior_pt.get(k)
            if pt is not None:
                is_ctrl = pt.get('stage') == 5 and pt.get('original') == pt.get(
                    'translation'
                )
                if not is_ctrl or old.get(rid, {}).get(col) == stock[rid][col]:
                    continue
            discovered.add(k)

    buckets = (
        selected_keys,
        reusable_keys,
        {s.key for s in SHADOWED_GREETING_SPECS},
        set(DEV_DISPLAY_KEYS),
        set(ALREADY_COVERED_KEYS),
        set(NON_DISPLAY_CONTROL_KEYS),
    )
    accounted = set().union(*buckets)
    _require(
        sum(len(b) for b in buckets) == len(accounted) and discovered == accounted,
        f'簇内候选字段未完全互斥：遗漏={discovered - accounted}，'
        f'多余={accounted - discovered}',
    )
    return reusable_list


def _build_draft_entries(
    stock_path: Path,
    stock_rows: dict[str, dict[str, str]],
    selected_keys: set[str],
    output: Path,
) -> tuple[CsvFile, list[String]]:
    selected_ids = {k.split('#', 1)[1].split('$', 1)[0] for k in selected_keys}
    spec_by_key = {s.key: s for s in NEW_VISIBLE_SPECS}
    loader = CsvFile(
        Path(RULES),
        'id',
        {'text', 'script', 'options'},
        original_path=stock_path.resolve(strict=True),
        translation_path=output / 'no-translation.csv',
    )
    loader.original_id_data = {
        key: row
        for key, row in loader.original_id_data.items()
        if key[0] in selected_ids
    }
    entries = [entry for entry in loader.get_strings() if entry.key in selected_keys]
    _require(
        len(entries) == len(selected_keys)
        and {entry.key for entry in entries} == selected_keys,
        'CsvFile 导出键集与核定目标不符',
    )
    for entry in entries:
        _require(
            bool(entry.original) and not entry.translation and entry.stage == 0,
            f'{entry.key}: 仅接受非空原文的 stage:0 空译词条',
        )
        entry.context, subs = re.subn(
            r'^版本：\S+', VERSION_CONTEXT, entry.context, count=1
        )
        _require(subs == 1, f'{entry.key}: 导出版本上下文前缀缺失')
        spec = spec_by_key[entry.key]
        if spec.field == 'script':
            _require(
                entry.original.replace('^n', '\\n')
                == stock_rows[spec.rule_id]['script'],
                f'{entry.key}: 脚本导出后无法还原原文',
            )
        if spec.context_note:
            entry.context += f'\n{spec.context_note}'
    return loader, entries


def export_imoinu_terms(
    core: Path,
    candidate: Path,
    audit: Path,
    output: Path,
    *,
    repo_root: Path = REPO,
    expected_total_rules: int | None = 10627,
) -> dict[str, object]:
    """Verify across RC9/RC8/PT/candidate/audit and write stage:0 draft."""
    core, candidate, audit, output, repo_root = (
        p.resolve() for p in (core, candidate, audit, output, repo_root)
    )
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    _require(
        output != temp
        and output.is_relative_to(temp)
        and not output.exists()
        and output.parent.is_dir()
        and not any(
            output.is_relative_to(p) for p in (repo_root, core, candidate, audit)
        ),
        '输出目录必须位于系统 TEMP 下、尚不存在且在仓库与输入之外',
    )

    stock_path = core / RULES
    old_path = repo_root / 'original' / RULES
    loc_path = repo_root / 'localization' / RULES
    pt_path = repo_root / 'para_tranz/output' / Path(RULES).with_suffix('.json')
    cand_rules_path = candidate / 'overlay' / RULES
    vm_path = candidate / 'verified-mapped.json'
    disp_path = audit / 'mapped-dispositions.json'
    summary_path = audit / 'summary.json'

    for req_file in (
        stock_path,
        old_path,
        loc_path,
        pt_path,
        cand_rules_path,
        vm_path,
        disp_path,
        summary_path,
    ):
        _require(req_file.is_file(), f'缺少必需输入文件：{req_file}')

    stock_raw = read_rules_file(stock_path)
    stock_rows = rule_rows(stock_raw)
    current_rows = rule_rows(read_rules_file(cand_rules_path))
    old_rows = rule_rows(read_rules_file(old_path))
    loc_rows = rule_rows(read_rules_file(loc_path))

    _require(
        len(stock_rows) == len(current_rows)
        and (expected_total_rules is None or len(stock_rows) == expected_total_rules),
        f'RC9 原版与基线规则总数不匹配：{len(stock_rows)} vs {len(current_rows)}',
    )

    pt_items = json.loads(pt_path.read_text(encoding='utf-8'))
    prior_pt = {str(item['key']): item for item in pt_items}
    _require(len(prior_pt) == len(pt_items), '旧规则项目有重复键')

    vm_items = json.loads(vm_path.read_text(encoding='utf-8'))
    vm_keys = {
        key
        for kind, path, key, state in vm_items
        if (kind, path, state) == ('csv', RULES, 'verified_write')
    }

    audit_summary = json.loads(summary_path.read_text(encoding='utf-8'))
    _require(
        isinstance(audit_summary, dict) and 'dispositions' in audit_summary,
        'audit/summary.json 结构无效',
    )
    disp_items = json.loads(disp_path.read_text(encoding='utf-8'))
    audited_keys = {str(item['key']) for item in disp_items}

    cluster_ids = _verify_cluster_structure(stock_raw, stock_rows, current_rows)
    base_keys = _existing_base_export_keys()
    selected_keys = _verify_target_specs(
        old_rows,
        stock_rows,
        current_rows,
        prior_pt,
        vm_keys,
        audited_keys,
        base_keys,
    )
    reusable_list = _verify_exclusions_and_reusable(
        old_rows,
        loc_rows,
        stock_rows,
        current_rows,
        prior_pt,
        vm_keys,
        cluster_ids,
        selected_keys,
    )

    loader, entries = _build_draft_entries(
        stock_path, stock_rows, selected_keys, output
    )

    with tempfile.TemporaryDirectory(prefix='imoinu-export-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'out'
        stage.mkdir()
        draft = stage / Path(RULES).with_suffix('.json')
        loader.write_json_strings(draft, entries)
        _require(
            loader.read_json_strings(draft) == sorted(entries, key=lambda e: e.key),
            '导出 JSON 回读不一致',
        )

        report = {
            'cluster': f'{CLUSTER_FIRST_RULE_ID}..{CLUSTER_LAST_RULE_ID}',
            'counts': {
                'exported_stage0': len(entries),
                'exported_by_field': {
                    'text': sum(k.endswith('$text') for k in selected_keys),
                    'options': sum(k.endswith('$options') for k in selected_keys),
                    'script': sum(k.endswith('$script') for k in selected_keys),
                    'from_rc8_stage5_control': sum(
                        1 for s in NEW_VISIBLE_SPECS if s.from_rc8_control
                    ),
                },
                'reusable_legacy': len(reusable_list),
                'reused_legacy': len(REUSABLE_LEGACY_SPECS) - len(reusable_list),
                'shadowed_greetings': len(SHADOWED_GREETING_SPECS),
                'dev_display': len(DEV_DISPLAY_KEYS),
                'non_display_control': len(NON_DISPLAY_CONTROL_KEYS),
                'already_covered_vm': len(ALREADY_COVERED_KEYS),
                'out_of_cluster_clues': len(OUT_OF_CLUSTER_CLUES),
            },
            'shadowed_greetings': [asdict(s) for s in SHADOWED_GREETING_SPECS],
            'dev_display_keys': sorted(DEV_DISPLAY_KEYS),
            'already_covered_keys': sorted(ALREADY_COVERED_KEYS),
            'out_of_cluster_clues': OUT_OF_CLUSTER_CLUES,
        }
        (stage / 'reusable_legacy_terms.json').write_text(
            json.dumps(reusable_list, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        (stage / 'classification_report.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        stage.rename(output)

    return {
        'draft': str(output / Path(RULES).with_suffix('.json')),
        'reusable': str(output / 'reusable_legacy_terms.json'),
        'report': str(output / 'classification_report.json'),
        'exported': len(entries),
        'reusable_count': len(reusable_list),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--core', type=Path, required=True, help='RC9 原版 starsector-core 目录'
    )
    parser.add_argument(
        '--candidate',
        type=Path,
        required=True,
        help='现行或后继 DATA 基线目录（含 overlay 与 verified-mapped.json）',
    )
    parser.add_argument(
        '--audit',
        type=Path,
        required=True,
        help='审计目录（含 mapped-dispositions.json 与 summary.json）',
    )
    parser.add_argument(
        '--output', type=Path, required=True, help='系统 TEMP 下尚不存在的新目录'
    )
    args = parser.parse_args()
    result = export_imoinu_terms(args.core, args.candidate, args.audit, args.output)
    print(
        f'已导出 {result["exported"]} 条 Imoinu 簇新增待译词条：{result["draft"]}；'
        f'另输出 {result["reusable_count"]} 条可复用旧译清单：{result["reusable"]}'
    )


if __name__ == '__main__':
    main()

"""Audit RC9 askoniaCrisis2.csv 109 Tier 1 exact & 8 homologous script candidates."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.csv_loader.csv_util import (
    rules_csv_extract_option_ids,
)
from para_tranz.utils.util import contains_chinese, contains_english

from ..rc9_askonia_new_terms.classifier import (
    ASKONIA_REL,
    DISPLAY_COMMANDS,
    HARD_DISPLAY_COMMANDS,
    HIGHLIGHT_COMMANDS,
    PURE_CODE_ID_RE,
    RULE_FIELDS,
    RULES_REL,
    SAFE_NAV_OPTION_LABELS,
    RuleField,
    extract_highlight_targets,
    extract_quoted_strings,
    identify_dev_rules,
    parse_csv_rules,
    parse_script_line,
    require,
    split_option_line,
)
from ..rc9_askonia_new_terms.export import (
    DEFAULT_RC8_JSON,
    DEFAULT_RC8_LOC,
    DEFAULT_RC8_ORIG,
)

REVIEWED_STAGES = frozenset({5})


def _is_dev_donor(rule_id: str, conditions: str) -> bool:
    return (
        '$global.isDevMode' in conditions
        or rule_id.endswith('Dev')
        or rule_id.startswith(('DEV', 'dev'))
    )


@dataclass(frozen=True)
class Rc8TextDonor:
    rule_id: str
    key: str
    original: str
    translation: str
    stage: int | None
    trigger: str
    conditions: str
    script: str
    is_dev: bool


@dataclass(frozen=True)
class Rc8OptionLineDonor:
    rule_id: str
    key: str
    original_line: str
    translated_line: str
    translated_label: str
    exact_cell_match: bool
    stage: int | None
    trigger: str
    conditions: str
    is_dev: bool


@dataclass(frozen=True)
class Rc8ScriptLineDonor:
    rule_id: str
    key: str
    original_line: str
    translated_line: str
    stage: int | None
    trigger: str
    conditions: str
    is_dev: bool


@dataclass(frozen=True)
class Rc8BarEventDonor:
    rule_id: str
    key: str
    original_line: str
    translated_line: str
    bar_id: str
    translated_title: str
    translated_blurb: str
    stage: int | None
    trigger: str
    conditions: str
    is_dev: bool


@dataclass(frozen=True)
class Rc8FullDonorIndex:
    text_donors: dict[str, tuple[Rc8TextDonor, ...]]
    option_line_donors: dict[str, tuple[Rc8OptionLineDonor, ...]]
    script_line_donors: dict[str, tuple[Rc8ScriptLineDonor, ...]]
    bar_event_donors: dict[tuple[str, str], tuple[Rc8BarEventDonor, ...]]
    json_entry_count: int


@dataclass(frozen=True)
class MergeableItem:
    target_key: str
    rule_id: str
    field: RuleField
    category: str
    original: str
    source_key: str
    candidate_translation: str
    source_stage: int
    stage5_donor_count: int
    stage5_donor_keys: tuple[str, ...]
    context_and_controls: str


@dataclass(frozen=True)
class HoldItem:
    target_key: str
    rule_id: str
    field: RuleField
    category: str
    original: str
    source_keys: tuple[str, ...]
    candidate_translations: tuple[dict[str, Any], ...]
    hold_reason: str
    details: str
    rc9_trigger: str
    rc9_context_summary: str


@dataclass(frozen=True)
class ExactAuditReport:
    audited_total: int
    tier1_total: int
    tier1_options_count: int
    tier1_text_count: int
    homologous_script_count: int
    excluded_tier2_nav_count: int
    excluded_partial_count: int
    mergeable_items: tuple[MergeableItem, ...]
    hold_items: tuple[HoldItem, ...]

    @property
    def mergeable_by_key(self) -> dict[str, MergeableItem]:
        return {item.target_key: item for item in self.mergeable_items}

    @property
    def hold_by_key(self) -> dict[str, HoldItem]:
        return {item.target_key: item for item in self.hold_items}


def build_full_rc8_donor_index(
    rc8_orig_path: Path,
    rc8_loc_path: Path,
    rc8_rules_json_path: Path,
) -> Rc8FullDonorIndex:
    """Index ALL RC8 donors across original, localization, and ParaTranz JSON."""
    rc8_loader = CsvFile(
        Path(RULES_REL),
        'id',
        set(RULE_FIELDS),
        original_path=rc8_orig_path.resolve(strict=True),
        translation_path=rc8_loc_path.resolve(strict=True),
    )
    orig_rows = {rid: row for (rid,), row in rc8_loader.original_id_data.items()}
    loc_rows = {rid: row for (rid,), row in rc8_loader.translation_id_data.items()}

    json_entries = json.loads(
        rc8_rules_json_path.resolve(strict=True).read_text(encoding='utf-8')
    )
    json_by_key: dict[str, dict[str, Any]] = {
        str(entry['key']): entry for entry in json_entries
    }
    require(len(json_by_key) == len(json_entries), 'RC8 主表词条存在重复键')
    for key, entry in json_by_key.items():
        rid, field = key.removeprefix('rules.csv#').split('$', 1)
        require(
            rid in orig_rows,
            f'RC8 ParaTranz JSON 存在孤立规则键 {key}',
        )
        require(
            entry['original'] == orig_rows[rid][field],
            f'RC8 ParaTranz JSON 原文与 original/rules.csv 不一致: {key}',
        )
        require(
            entry['translation'] == loc_rows.get(rid, {}).get(field, ''),
            f'RC8 ParaTranz JSON 译文与 localization/rules.csv 不一致: {key}',
        )

    text_donors: dict[str, list[Rc8TextDonor]] = defaultdict(list)
    option_line_donors: dict[str, list[Rc8OptionLineDonor]] = defaultdict(list)
    script_line_donors: dict[str, list[Rc8ScriptLineDonor]] = defaultdict(list)
    bar_event_donors: dict[tuple[str, str], list[Rc8BarEventDonor]] = defaultdict(list)

    for rid, orig_row in orig_rows.items():
        loc_row = loc_rows.get(rid, {})
        trig = orig_row.get('trigger', '')
        cond = orig_row.get('conditions', '')
        is_dev = _is_dev_donor(rid, cond)

        t_orig = orig_row['text']
        t_loc = loc_row.get('text', '')
        t_key = f'rules.csv#{rid}$text'
        t_entry = json_by_key.get(t_key)
        t_stage = int(t_entry['stage']) if t_entry is not None else None
        if t_orig.strip() and contains_chinese(t_loc):
            text_donors[t_orig].append(
                Rc8TextDonor(
                    rule_id=rid,
                    key=t_key,
                    original=t_orig,
                    translation=t_loc,
                    stage=t_stage,
                    trigger=trig,
                    conditions=cond,
                    script=orig_row.get('script', ''),
                    is_dev=is_dev,
                )
            )

        orig_opts = [
            line.strip()
            for line in orig_row['options'].splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        loc_opts = [
            line.strip()
            for line in loc_row.get('options', '').splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        o_key = f'rules.csv#{rid}$options'
        o_entry = json_by_key.get(o_key)
        o_stage = int(o_entry['stage']) if o_entry is not None else None
        if len(orig_opts) == len(loc_opts):
            for ol, ll in zip(orig_opts, loc_opts, strict=True):
                parsed_o = split_option_line(ol)
                parsed_l = split_option_line(ll)
                if parsed_o and parsed_l and parsed_o[1] == parsed_l[1]:
                    if contains_chinese(parsed_l[2]) or not contains_english(
                        parsed_o[2]
                    ):
                        option_line_donors[ol].append(
                            Rc8OptionLineDonor(
                                rule_id=rid,
                                key=o_key,
                                original_line=ol,
                                translated_line=ll,
                                translated_label=parsed_l[2],
                                exact_cell_match=(
                                    orig_row['options'].strip() == ol
                                    and loc_row.get('options', '').strip() == ll
                                ),
                                stage=o_stage,
                                trigger=trig,
                                conditions=cond,
                                is_dev=is_dev,
                            )
                        )

        orig_script_lines = [
            line.strip()
            for line in orig_row['script'].splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        loc_script_lines = [
            line.strip()
            for line in loc_row.get('script', '').splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        s_key = f'rules.csv#{rid}$script'
        s_entry = json_by_key.get(s_key)
        s_stage = int(s_entry['stage']) if s_entry is not None else None
        if len(orig_script_lines) == len(loc_script_lines):
            for osl, lsl in zip(orig_script_lines, loc_script_lines, strict=True):
                if '"' in osl and contains_chinese(lsl):
                    script_line_donors[osl].append(
                        Rc8ScriptLineDonor(
                            rule_id=rid,
                            key=s_key,
                            original_line=osl,
                            translated_line=lsl,
                            stage=s_stage,
                            trigger=trig,
                            conditions=cond,
                            is_dev=is_dev,
                        )
                    )
                    if osl.startswith('AddBarEvent ') and lsl.startswith(
                        'AddBarEvent '
                    ):
                        o_parts = osl.split()
                        o_qs = extract_quoted_strings(osl)
                        l_qs = extract_quoted_strings(lsl)
                        if len(o_parts) >= 2 and len(o_qs) == 2 and len(l_qs) == 2:
                            bar_event_donors[(o_qs[0], o_qs[1])].append(
                                Rc8BarEventDonor(
                                    rule_id=rid,
                                    key=s_key,
                                    original_line=osl,
                                    translated_line=lsl,
                                    bar_id=o_parts[1],
                                    translated_title=l_qs[0],
                                    translated_blurb=l_qs[1],
                                    stage=s_stage,
                                    trigger=trig,
                                    conditions=cond,
                                    is_dev=is_dev,
                                )
                            )

    return Rc8FullDonorIndex(
        text_donors={k: tuple(v) for k, v in text_donors.items()},
        option_line_donors={k: tuple(v) for k, v in option_line_donors.items()},
        script_line_donors={k: tuple(v) for k, v in script_line_donors.items()},
        bar_event_donors={k: tuple(v) for k, v in bar_event_donors.items()},
        json_entry_count=len(json_by_key),
    )


def _collect_rc9_handlers(
    askonia_rows: Mapping[str, Mapping[str, str]],
    main_rows: Mapping[str, Mapping[str, str]] | None,
) -> dict[str, list[str]]:
    """Index option IDs handled by `$option == <id>` across RC9 rules."""
    handlers: dict[str, list[str]] = defaultdict(list)
    for prefix, rows in (
        ('askonia', askonia_rows),
        ('main', main_rows or {}),
    ):
        for rid, row in rows.items():
            cond = row.get('conditions', '')
            for m in re.finditer(r'\$option\s*==\s*([A-Za-z0-9_-]+)', cond):
                handlers[m.group(1)].append(f'{prefix}:{rid}')
    return handlers


def _build_option_cell_translation(
    raw_original: str, line_map: Mapping[str, str]
) -> str:
    """Replace active option lines while preserving blank/comment lines & newlines."""
    pieces = raw_original.splitlines(keepends=True)
    out: list[str] = []
    for piece in pieces:
        line_ending = ''
        if piece.endswith('\r\n'):
            body, line_ending = piece[:-2], '\r\n'
        elif piece.endswith('\n'):
            body, line_ending = piece[:-1], '\n'
        else:
            body = piece
        stripped = body.strip()
        if not stripped or stripped.startswith('#'):
            out.append(piece)
            continue
        require(
            stripped in line_map,
            f'选项行缺少对应译文映射: {stripped!r}',
        )
        leading_ws = body[: len(body) - len(body.lstrip())]
        trailing_ws = body[len(body.rstrip()) :]
        out.append(f'{leading_ws}{line_map[stripped]}{trailing_ws}{line_ending}')
    return ''.join(out)


def _summarize_rc8_candidates(
    donors: tuple[
        Rc8TextDonor | Rc8OptionLineDonor | Rc8ScriptLineDonor | Rc8BarEventDonor, ...
    ],
    value_getter: Any,
) -> tuple[dict[str, Any], ...]:
    grouped: dict[tuple[str, int | None], list[str]] = defaultdict(list)
    for d in donors:
        grouped[(value_getter(d), d.stage)].append(d.key)
    summary = []
    for (val, st), keys in sorted(
        grouped.items(), key=lambda item: (-(item[0][1] or -1), item[0][0])
    ):
        sorted_keys = sorted(keys)
        summary.append(
            {
                'translation': val,
                'stage': st,
                'donor_count': len(sorted_keys),
                'sample_keys': sorted_keys[:5],
            }
        )
    return tuple(summary)


def _audit_option_cell(
    *,
    rid: str,
    row: Mapping[str, str],
    donors_index: Rc8FullDonorIndex,
    rc9_handlers: Mapping[str, list[str]],
    has_main_handlers: bool,
) -> tuple[MergeableItem | None, HoldItem | None]:
    o_key = f'askoniaCrisis2.csv#{rid}$options'
    o_val = row['options']
    raw_lines = o_val.splitlines()
    active_lines = [
        ln.strip() for ln in raw_lines if ln.strip() and not ln.strip().startswith('#')
    ]
    comment_lines = [ln.strip() for ln in raw_lines if ln.strip().startswith('#')]

    if comment_lines or len(active_lines) != 1:
        return None, HoldItem(
            target_key=o_key,
            rule_id=rid,
            field='options',
            category='options_exact_id_label_rc8',
            original=o_val,
            source_keys=(),
            candidate_translations=(),
            hold_reason='options_multiline_or_comment',
            details=(
                f'非单行纯选项（active={len(active_lines)}, '
                f'comments={len(comment_lines)}），需人工复核'
            ),
            rc9_trigger=row['trigger'],
            rc9_context_summary=f'script={row["script"]!r}',
        )

    line = active_lines[0]
    parsed = split_option_line(line)
    require(parsed is not None, f'{o_key}: 无法解析选项行 {line!r}')
    assert parsed is not None
    _, opt_id, _ = parsed
    donors = donors_index.option_line_donors[line]
    all_keys = tuple(sorted({d.key for d in donors}))
    cand_summary = _summarize_rc8_candidates(donors, lambda d: d.translated_line)

    stage5_donors = [d for d in donors if d.stage in REVIEWED_STAGES]
    if not stage5_donors:
        note = 'RC8 仅存在 stage=1 未审核词条，尚无 ParaTranz 已审（stage=5）来源'
        if '"Burn bright."' in line:
            note += '；且 RC8 另有 "祝航行无阻"/"航行无阻" 等译法差异'
        return None, HoldItem(
            target_key=o_key,
            rule_id=rid,
            field='options',
            category='options_exact_id_label_rc8',
            original=o_val,
            source_keys=all_keys,
            candidate_translations=cand_summary,
            hold_reason='rc8_unreviewed_stage1_only',
            details=note,
            rc9_trigger=row['trigger'],
            rc9_context_summary=(
                f'trigger={row["trigger"]}; script={row["script"]!r}; '
                f'text_head={row["text"][:80]!r}'
            ),
        )

    distinct_stage5_trans = {d.translated_line for d in stage5_donors}
    if len(distinct_stage5_trans) > 1:
        return None, HoldItem(
            target_key=o_key,
            rule_id=rid,
            field='options',
            category='options_exact_id_label_rc8',
            original=o_val,
            source_keys=tuple(sorted({d.key for d in stage5_donors})),
            candidate_translations=cand_summary,
            hold_reason='stage5_translation_conflict',
            details=(
                f'RC8 ParaTranz 已审（stage=5）存在 {len(distinct_stage5_trans)} 种'
                f'冲突旧译: {sorted(distinct_stage5_trans)}'
            ),
            rc9_trigger=row['trigger'],
            rc9_context_summary=(
                f'trigger={row["trigger"]}; handler={rc9_handlers.get(opt_id, [])}'
            ),
        )

    handler_refs = rc9_handlers.get(opt_id, [])
    if has_main_handlers:
        require(
            bool(handler_refs),
            f'{o_key}: RC9 联合规则表中未找到选项 ID {opt_id!r} 的处理规则',
        )

    sorted_stage5 = sorted(
        stage5_donors,
        key=lambda d: (not d.exact_cell_match, d.is_dev, d.rule_id),
    )
    canonical = sorted_stage5[0]
    candidate_cell = _build_option_cell_translation(
        o_val, {line: canonical.translated_line}
    )
    require(
        rules_csv_extract_option_ids(o_val)
        == rules_csv_extract_option_ids(candidate_cell),
        f'{o_key}: 译文选项 ID 与原文不一致',
    )
    require(
        o_val.count('\n') == candidate_cell.count('\n'),
        f'{o_key}: 前导/尾随换行数不一致',
    )

    leading_note = (
        '保留前导换行(\\n)以匹配行数校验' if o_val.startswith('\n') else '单行选项'
    )
    handler_note = (
        f'RC9 处理器={handler_refs[:2]}' if handler_refs else '本地无 main rules 校验'
    )
    return (
        MergeableItem(
            target_key=o_key,
            rule_id=rid,
            field='options',
            category='options_exact_id_label_rc8',
            original=o_val,
            source_key=canonical.key,
            candidate_translation=candidate_cell,
            source_stage=int(canonical.stage or 5),
            stage5_donor_count=len(stage5_donors),
            stage5_donor_keys=tuple(sorted(d.key for d in sorted_stage5)),
            context_and_controls=(
                f'trigger={row["trigger"]}; opt_id={opt_id}; '
                f'{leading_note}; {handler_note}'
            ),
        ),
        None,
    )


def _audit_text_cell(
    *,
    rid: str,
    row: Mapping[str, str],
    donors_index: Rc8FullDonorIndex,
) -> tuple[MergeableItem | None, HoldItem | None]:
    t_key = f'askoniaCrisis2.csv#{rid}$text'
    t_val = row['text']
    donors = donors_index.text_donors[t_val]
    all_keys = tuple(sorted({d.key for d in donors}))
    cand_summary = _summarize_rc8_candidates(donors, lambda d: d.translation)
    stage5_donors = [d for d in donors if d.stage in REVIEWED_STAGES]

    if not stage5_donors:
        if t_val == '"No."' and rid == 'SDRrao2BriefingHyderDeal4b':
            reason = 'rc8_unreviewed_stage1_context_ambiguity'
            details = (
                'RC8 唯一来源 LKEvirensRaidToBusiness$text 为 stage=1 未审（"不。"），'
                "且 RC9 上文为否定猜测 \"I'm guessing it isn't as easy as sending the "
                'High Hegemon a request."，直译 "不。" 存在语境歧义（宜为 "确实不是。" '
                '/ "没那么简单。"），必须留审'
            )
        elif 'Highlight "message for you"' in row['script']:
            reason = 'rc8_unreviewed_stage1_paired_highlight'
            details = (
                'RC8 来源 gaDHOhookStart$text / gaDHOhookStartDev$text 均为 '
                'stage=1 未审；且译文含高亮定界符 "{一条给您的讯息}"，须与同规则 '
                '$script 的 Highlight "一条给您的讯息" 同步核审'
            )
        else:
            reason = 'rc8_unreviewed_stage1_only'
            details = (
                'RC8 全部同源词条均为 stage=1 未审核，'
                '尚无 ParaTranz 已审（stage=5）旧译'
            )
        return None, HoldItem(
            target_key=t_key,
            rule_id=rid,
            field='text',
            category='text_exact_rc8',
            original=t_val,
            source_keys=all_keys,
            candidate_translations=cand_summary,
            hold_reason=reason,
            details=details,
            rc9_trigger=row['trigger'],
            rc9_context_summary=(
                f'cond={row["conditions"]!r}; script={row["script"]!r}'
            ),
        )

    distinct = {d.translation for d in stage5_donors}
    if len(distinct) > 1:
        return None, HoldItem(
            target_key=t_key,
            rule_id=rid,
            field='text',
            category='text_exact_rc8',
            original=t_val,
            source_keys=tuple(sorted(d.key for d in stage5_donors)),
            candidate_translations=cand_summary,
            hold_reason='stage5_translation_conflict',
            details=f'RC8 已审（stage=5）存在冲突旧译: {sorted(distinct)}',
            rc9_trigger=row['trigger'],
            rc9_context_summary=f'cond={row["conditions"]!r}',
        )
    non_dev_s5 = sorted(stage5_donors, key=lambda d: (d.is_dev, d.rule_id))[0]
    return (
        MergeableItem(
            target_key=t_key,
            rule_id=rid,
            field='text',
            category='text_exact_rc8',
            original=t_val,
            source_key=non_dev_s5.key,
            candidate_translation=non_dev_s5.translation,
            source_stage=int(non_dev_s5.stage or 5),
            stage5_donor_count=len(stage5_donors),
            stage5_donor_keys=tuple(sorted(d.key for d in stage5_donors)),
            context_and_controls=(
                f'trigger={row["trigger"]}; cond={row["conditions"]!r}'
            ),
        ),
        None,
    )


def _audit_script_cell(
    *,
    rid: str,
    row: Mapping[str, str],
    category: str,
    donors_index: Rc8FullDonorIndex,
    rc9_handlers: Mapping[str, list[str]],
    has_main_handlers: bool,
) -> tuple[MergeableItem | None, HoldItem | None]:
    s_key = f'askoniaCrisis2.csv#{rid}$script'
    s_val = row['script']
    active_s = [
        ln.strip()
        for ln in s_val.splitlines()
        if ln.strip() and not ln.strip().startswith('#')
    ]
    parsed_cmds = [parse_script_line(ln) for ln in active_s]

    if category == 'script_bar_event_exact_rc8':
        bar_line = active_s[0]
        bar_parts = bar_line.split()
        bar_id = bar_parts[1]
        o_qs = extract_quoted_strings(bar_line)
        require(len(o_qs) == 2, f'{s_key}: AddBarEvent 引号参数异常: {bar_line!r}')
        donors = donors_index.bar_event_donors[(o_qs[0], o_qs[1])]
        all_keys = tuple(sorted({d.key for d in donors}))
        cand_summary = _summarize_rc8_candidates(
            donors, lambda d: f'{d.translated_title} | {d.translated_blurb}'
        )
        stage5_donors = [d for d in donors if d.stage in REVIEWED_STAGES]
        if not stage5_donors:
            return None, HoldItem(
                target_key=s_key,
                rule_id=rid,
                field='script',
                category=category,
                original=s_val,
                source_keys=all_keys,
                candidate_translations=cand_summary,
                hold_reason='rc8_unreviewed_stage1_only',
                details='AddBarEvent 来源词条仅 stage=1 未审核',
                rc9_trigger=row['trigger'],
                rc9_context_summary=f'bar_id={bar_id}',
            )
        distinct_pairs = {
            (d.translated_title, d.translated_blurb) for d in stage5_donors
        }
        if len(distinct_pairs) > 1:
            return None, HoldItem(
                target_key=s_key,
                rule_id=rid,
                field='script',
                category=category,
                original=s_val,
                source_keys=tuple(sorted(d.key for d in stage5_donors)),
                candidate_translations=cand_summary,
                hold_reason='stage5_translation_conflict',
                details=f'AddBarEvent 已审译文存在冲突: {sorted(distinct_pairs)}',
                rc9_trigger=row['trigger'],
                rc9_context_summary=f'bar_id={bar_id}',
            )
        canonical = sorted(stage5_donors, key=lambda d: (d.is_dev, d.rule_id))[0]
        trailing_flags = ' highlight' if bar_line.endswith(' highlight') else ''
        candidate_script = (
            f'AddBarEvent {bar_id} "{canonical.translated_title}" '
            f'"{canonical.translated_blurb}"{trailing_flags}'
        )
        if has_main_handlers:
            require(
                bool(rc9_handlers.get(bar_id)),
                f'{s_key}: RC9 未找到酒吧事件 ID {bar_id!r} 的处理规则',
            )
        return (
            MergeableItem(
                target_key=s_key,
                rule_id=rid,
                field='script',
                category=category,
                original=s_val,
                source_key=canonical.key,
                candidate_translation=candidate_script,
                source_stage=int(canonical.stage or 5),
                stage5_donor_count=len(stage5_donors),
                stage5_donor_keys=tuple(sorted(d.key for d in stage5_donors)),
                context_and_controls=(
                    f'trigger={row["trigger"]}; 保留 RC9 事件 ID {bar_id!r}'
                    f'（RC8 来源为 {canonical.bar_id!r}）及末尾 highlight；'
                    '仅替换两处可见文本，'
                    '人物为 Galatia 学院未识面院士 Iscare（无代词冲突）'
                ),
            ),
            None,
        )

    if category == 'script_highlight_paired_rc8':
        hl_line = 'Highlight "message for you"'
        donors = donors_index.script_line_donors[hl_line]
        all_keys = tuple(sorted({d.key for d in donors}))
        cand_summary = _summarize_rc8_candidates(donors, lambda d: d.translated_line)
        return None, HoldItem(
            target_key=s_key,
            rule_id=rid,
            field='script',
            category=category,
            original=s_val,
            source_keys=all_keys,
            candidate_translations=cand_summary,
            hold_reason='rc8_unreviewed_stage1_paired_highlight',
            details=(
                'RC8 来源 gaDHOhookStart$script / gaDHOhookStartDev$script 均为 '
                'stage=1 未审；且高亮目标 "一条给您的讯息" 强依赖同规则 $text 译文'
                '（当前同为 stage=1 未审），不可单独合并'
            ),
            rc9_trigger=row['trigger'],
            rc9_context_summary=f'paired_text_key=askoniaCrisis2.csv#{rid}$text',
        )

    # script_display_exact_rc8
    disp_lines = [ln for cmd, ln in parsed_cmds if cmd in DISPLAY_COMMANDS]
    donors_all = [d for ln in disp_lines for d in donors_index.script_line_donors[ln]]
    all_keys = tuple(sorted({d.key for d in donors_all}))
    cand_summary = _summarize_rc8_candidates(
        tuple(donors_all), lambda d: d.translated_line
    )
    stage5_disp = [d for d in donors_all if d.stage in REVIEWED_STAGES]
    require(
        not stage5_disp,
        f'{s_key}: 预期仅 stage=1 来源，意外发现 stage=5 来源 {stage5_disp}',
    )
    control_cmds = [ln for cmd, ln in parsed_cmds if cmd not in DISPLAY_COMMANDS]
    return None, HoldItem(
        target_key=s_key,
        rule_id=rid,
        field='script',
        category=category,
        original=s_val,
        source_keys=all_keys,
        candidate_translations=cand_summary,
        hold_reason='rc8_unreviewed_stage1_only',
        details=(
            f'RC8 全部同源脚本（gaFCFikenhild*）均为 stage=1 未审核；'
            f'且 RC9 原格含 {len(control_cmds)} 条控制指令（{control_cmds}）须原样保留'
        ),
        rc9_trigger=row['trigger'],
        rc9_context_summary=f'controls={control_cmds}',
    )


def audit_askonia_exact(
    *,
    stock: Path,
    main_rules: Path | None = None,
    settings: Path | None = None,
    rc8_orig: Path = DEFAULT_RC8_ORIG,
    rc8_loc: Path = DEFAULT_RC8_LOC,
    rc8_json: Path = DEFAULT_RC8_JSON,
    reusable_json: Path | None = None,
) -> ExactAuditReport:
    """Audit the 109 Tier-1 exact & 8 homologous script candidates in askoniaCrisis2."""
    stock = stock.resolve(strict=True)
    if settings is not None:
        raw_settings = settings.resolve(strict=True).read_text(encoding='utf-8')
        stripped = '\n'.join(
            ln for ln in raw_settings.splitlines() if not ln.lstrip().startswith('#')
        )
        require(
            f'"{ASKONIA_REL}"' in stripped,
            f'{settings} 未注册 {ASKONIA_REL}',
        )

    askonia_loader = parse_csv_rules(stock, ASKONIA_REL)
    rows = {rid: row for (rid,), row in askonia_loader.original_id_data.items()}

    main_rows: dict[str, dict[str, str]] | None = None
    if main_rules is not None:
        main_loader = parse_csv_rules(main_rules.resolve(strict=True), RULES_REL)
        main_rows = {rid: row for (rid,), row in main_loader.original_id_data.items()}
        overlap = set(rows) & set(main_rows)
        require(not overlap, f'askoniaCrisis2.csv 与 rules.csv 存在重名: {overlap}')

    donors_index = build_full_rc8_donor_index(rc8_orig, rc8_loc, rc8_json)
    rc9_handlers = _collect_rc9_handlers(rows, main_rows)

    _, dev_all = identify_dev_rules(rows)
    non_dev = {rid: row for rid, row in rows.items() if rid not in dev_all}

    tier1_options_count = 0
    tier1_text_count = 0
    homologous_script_count = 0
    excluded_tier2_nav_count = 0
    excluded_partial_count = 0

    audited_keys: dict[str, str] = {}
    excluded_nav_keys: set[str] = set()
    partial_keys: set[str] = set()

    mergeable_items: list[MergeableItem] = []
    hold_items: list[HoldItem] = []

    for rid, row in non_dev.items():
        # --- 1. $text ---
        t_val = row['text']
        t_key = f'askoniaCrisis2.csv#{rid}$text'
        if (
            t_val.strip()
            and contains_english(t_val)
            and t_val in donors_index.text_donors
        ):
            tier1_text_count += 1
            audited_keys[t_key] = 'text_exact_rc8'
            m, h = _audit_text_cell(rid=rid, row=row, donors_index=donors_index)
            if m is not None:
                mergeable_items.append(m)
            if h is not None:
                hold_items.append(h)

        # --- 2. $options ---
        o_val = row['options']
        o_key = f'askoniaCrisis2.csv#{rid}$options'
        active_o = [
            ln.strip()
            for ln in o_val.splitlines()
            if ln.strip() and not ln.strip().startswith('#')
        ]
        comment_o = [
            ln.strip() for ln in o_val.splitlines() if ln.strip().startswith('#')
        ]
        if active_o:
            if all(ln in donors_index.option_line_donors for ln in active_o):
                tier1_options_count += 1
                audited_keys[o_key] = 'options_exact_id_label_rc8'
                m, h = _audit_option_cell(
                    rid=rid,
                    row=row,
                    donors_index=donors_index,
                    rc9_handlers=rc9_handlers,
                    has_main_handlers=(main_rows is not None),
                )
                if m is not None:
                    mergeable_items.append(m)
                if h is not None:
                    hold_items.append(h)
            elif (
                len(active_o) == 1
                and not comment_o
                and (parsed_single := split_option_line(active_o[0])) is not None
                and parsed_single[2] in SAFE_NAV_OPTION_LABELS
            ):
                excluded_tier2_nav_count += 1
                excluded_nav_keys.add(o_key)
            else:
                hits = [ln for ln in active_o if ln in donors_index.option_line_donors]
                if hits:
                    excluded_partial_count += len(hits)
                    partial_keys.add(o_key)

        # --- 3. $script ---
        s_val = row['script']
        s_key = f'askoniaCrisis2.csv#{rid}$script'
        active_s = [
            ln.strip()
            for ln in s_val.splitlines()
            if ln.strip() and not ln.strip().startswith('#')
        ]
        if not active_s:
            continue
        parsed_cmds = [parse_script_line(ln) for ln in active_s]
        disp_lines = [(cmd, ln) for cmd, ln in parsed_cmds if cmd in DISPLAY_COMMANDS]
        hard_lines = [
            (cmd, ln)
            for cmd, ln in parsed_cmds
            if cmd in HARD_DISPLAY_COMMANDS and (cmd != 'SDR_CMD' or '"' in ln)
        ]
        hl_lines = [(cmd, ln) for cmd, ln in parsed_cmds if cmd in HIGHLIGHT_COMMANDS]

        if not disp_lines and not hard_lines and not hl_lines:
            continue
        if disp_lines and not hard_lines and not hl_lines:
            all_qs = [q for _, dl in disp_lines for q in extract_quoted_strings(dl)]
            if all_qs and all(PURE_CODE_ID_RE.fullmatch(q) for q in all_qs):
                continue

        if hl_lines and not disp_lines and not hard_lines:
            hl_targets = [
                t for _, hl in hl_lines for t in extract_highlight_targets(hl)
            ]
            if not any(contains_english(t) for t in hl_targets):
                continue
            if (
                hl_lines == [('Highlight', 'Highlight "message for you"')]
                and row['text'] in donors_index.text_donors
            ):
                homologous_script_count += 1
                audited_keys[s_key] = 'script_highlight_paired_rc8'
                m, h = _audit_script_cell(
                    rid=rid,
                    row=row,
                    category='script_highlight_paired_rc8',
                    donors_index=donors_index,
                    rc9_handlers=rc9_handlers,
                    has_main_handlers=(main_rows is not None),
                )
                if m is not None:
                    mergeable_items.append(m)
                if h is not None:
                    hold_items.append(h)
                continue

        if disp_lines and not hard_lines and not hl_lines:
            if all(ln in donors_index.script_line_donors for _, ln in disp_lines):
                homologous_script_count += 1
                audited_keys[s_key] = 'script_display_exact_rc8'
                m, h = _audit_script_cell(
                    rid=rid,
                    row=row,
                    category='script_display_exact_rc8',
                    donors_index=donors_index,
                    rc9_handlers=rc9_handlers,
                    has_main_handlers=(main_rows is not None),
                )
                if m is not None:
                    mergeable_items.append(m)
                if h is not None:
                    hold_items.append(h)
                continue
            s_hits = [
                ln for _, ln in disp_lines if ln in donors_index.script_line_donors
            ]
            if s_hits:
                excluded_partial_count += len(s_hits)
                partial_keys.add(s_key)

        if (
            not disp_lines
            and not hl_lines
            and len(hard_lines) == 1
            and hard_lines[0][0] == 'AddBarEvent'
        ):
            bar_qs = extract_quoted_strings(hard_lines[0][1])
            if (
                len(bar_qs) == 2
                and (bar_qs[0], bar_qs[1]) in donors_index.bar_event_donors
            ):
                homologous_script_count += 1
                audited_keys[s_key] = 'script_bar_event_exact_rc8'
                m, h = _audit_script_cell(
                    rid=rid,
                    row=row,
                    category='script_bar_event_exact_rc8',
                    donors_index=donors_index,
                    rc9_handlers=rc9_handlers,
                    has_main_handlers=(main_rows is not None),
                )
                if m is not None:
                    mergeable_items.append(m)
                if h is not None:
                    hold_items.append(h)

    if reusable_json is not None:
        raw_reusable = json.loads(
            reusable_json.resolve(strict=True).read_text(encoding='utf-8')
        )
        expected_target = {
            str(x['key'])
            for x in raw_reusable
            if x['disposition'] in ('exclude_reusable_tier1', 'exclude_reusable_script')
        }
        expected_nav = {
            str(x['key'])
            for x in raw_reusable
            if x['disposition'] == 'exclude_reusable_tier2'
        }
        expected_partial = {
            str(x['key'])
            for x in raw_reusable
            if x['disposition'] == 'partial_in_exported_mixed'
        }
        require(
            set(audited_keys) == expected_target,
            f'目标键集合与 reusable_items.json 不一致: '
            f'extra={sorted(set(audited_keys) - expected_target)}, '
            f'missing={sorted(expected_target - set(audited_keys))}',
        )
        require(
            excluded_nav_keys == expected_nav,
            f'排除的 Tier2 导航键集合不一致: '
            f'{len(excluded_nav_keys)} vs {len(expected_nav)}',
        )
        require(
            partial_keys == expected_partial,
            f'排除的局部复用键集合不一致: {partial_keys} vs {expected_partial}',
        )

    audited_total = tier1_options_count + tier1_text_count + homologous_script_count
    require(
        len(mergeable_items) + len(hold_items) == audited_total,
        f'可合并({len(mergeable_items)}) + 留审({len(hold_items)}) != '
        f'总审核({audited_total})',
    )

    return ExactAuditReport(
        audited_total=audited_total,
        tier1_total=tier1_options_count + tier1_text_count,
        tier1_options_count=tier1_options_count,
        tier1_text_count=tier1_text_count,
        homologous_script_count=homologous_script_count,
        excluded_tier2_nav_count=excluded_tier2_nav_count,
        excluded_partial_count=excluded_partial_count,
        mergeable_items=tuple(mergeable_items),
        hold_items=tuple(hold_items),
    )


def report_summary_dict(report: ExactAuditReport) -> dict[str, Any]:
    """Build a JSON-serializable summary of audit counts."""
    hold_by_reason: dict[str, int] = {}
    hold_by_field: dict[str, int] = {}
    for item in report.hold_items:
        hold_by_reason[item.hold_reason] = hold_by_reason.get(item.hold_reason, 0) + 1
        hold_by_field[item.field] = hold_by_field.get(item.field, 0) + 1

    mergeable_by_field: dict[str, int] = {}
    for item in report.mergeable_items:
        mergeable_by_field[item.field] = mergeable_by_field.get(item.field, 0) + 1

    return {
        'audited_total': report.audited_total,
        'tier1_total': report.tier1_total,
        'tier1_options_count': report.tier1_options_count,
        'tier1_text_count': report.tier1_text_count,
        'homologous_script_count': report.homologous_script_count,
        'excluded_tier2_nav_count': report.excluded_tier2_nav_count,
        'excluded_partial_count': report.excluded_partial_count,
        'mergeable_count': len(report.mergeable_items),
        'mergeable_by_field': dict(sorted(mergeable_by_field.items())),
        'hold_count': len(report.hold_items),
        'hold_by_field': dict(sorted(hold_by_field.items())),
        'hold_by_reason': dict(sorted(hold_by_reason.items())),
    }


def mergeable_manifest_rows(report: ExactAuditReport) -> list[dict[str, Any]]:
    """Serialize mergeable items with target/original/source/translation fields."""
    return [asdict(item) for item in report.mergeable_items]


def hold_manifest_rows(report: ExactAuditReport) -> list[dict[str, Any]]:
    """Serialize hold/ambiguity items for human review."""
    return [asdict(item) for item in report.hold_items]

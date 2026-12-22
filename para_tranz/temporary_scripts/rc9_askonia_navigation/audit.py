"""Audit and export Tier 2 standard navigation reuse candidates."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from para_tranz.config import MAX_STRING_KEY_LENGTH
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String, configure_logging, contains_chinese

from ..rc9_askonia_new_terms.classifier import (
    ASKONIA_REL,
    RULE_FIELDS,
    RULES_REL,
    SAFE_NAV_OPTION_LABELS,
    parse_csv_rules,
    require,
    split_option_line,
)
from ..rc9_askonia_new_terms.export import (
    ASKONIA_JSON_REL,
    DEFAULT_RC8_JSON,
    DEFAULT_RC8_LOC,
    DEFAULT_RC8_ORIG,
    ensure_safe_temp_output,
    export_askonia_new_terms,
)

REVIEWED_STAGES = frozenset({5})
TIER2_NAV_LABELS = frozenset(SAFE_NAV_OPTION_LABELS)


@dataclass(frozen=True)
class Rc8NavDonor:
    rule_id: str
    donor_key: str
    stage: int
    option_id: str
    priority: str
    original_line: str
    translated_line: str
    original_label: str
    translated_label: str


@dataclass(frozen=True)
class ReusableNavItem:
    target_key: str
    rule_id: str
    field: str
    priority: str
    option_id: str
    original: str
    option_label: str
    donor_key: str
    donor_stage: int
    donor_original: str
    donor_translation: str
    reviewed_donor_count: int
    candidate_translation: str
    preserved_control_chars: str


@dataclass(frozen=True)
class ReviewNavItem:
    target_key: str
    rule_id: str
    field: str
    priority: str
    option_id: str
    original: str
    option_label: str
    reason: str
    reviewed_donor_count: int
    unreviewed_evidence: tuple[dict[str, Any], ...]
    rc9_trigger: str
    rc9_text_preview: str
    rc9_script_preview: str


@dataclass(frozen=True)
class NavigationAuditReport:
    total_tier2_count: int
    reusable_items: tuple[ReusableNavItem, ...]
    review_items: tuple[ReviewNavItem, ...]
    label_summary: dict[str, dict[str, Any]]
    control_char_items: tuple[str, ...]
    checklist_source: str | None


def parse_single_option_cell(
    raw_value: str,
) -> tuple[str, str, str, str, str] | None:
    """Parse a single-option cell preserving surrounding whitespace & control chars.

    Returns (leading_ws, priority, option_id, label, trailing_ws) or None.
    """
    stripped = raw_value.strip()
    if not stripped:
        return None
    idx = raw_value.find(stripped)
    leading_ws = raw_value[:idx]
    trailing_ws = raw_value[idx + len(stripped) :]
    if '\n' in stripped or '\r' in stripped or stripped.startswith('#'):
        return None
    parsed = split_option_line(stripped)
    if parsed is None:
        return None
    prio, opt_id, label = parsed
    return leading_ws, prio, opt_id, label, trailing_ws


def describe_control_chars(leading_ws: str, trailing_ws: str, value: str) -> str:
    """Return a concise description of preserved whitespace/control markers."""
    markers: list[str] = []
    if leading_ws:
        markers.append(f'leading={leading_ws!r}')
    if trailing_ws:
        markers.append(f'trailing={trailing_ws!r}')
    if '^n' in value:
        markers.append('^n')
    for ch in value:
        code = ord(ch)
        if code < 32 and ch not in ('\n', '\r', '\t'):
            markers.append(f'ctrl=0x{code:02x}')
    return ', '.join(markers)


def build_rc8_nav_evidence(
    rc8_json_path: Path,
    *,
    rc8_orig_path: Path | None = None,
    rc8_loc_path: Path | None = None,
) -> tuple[dict[str, list[Rc8NavDonor]], dict[str, list[Rc8NavDonor]]]:
    """Index RC8 ParaTranz $options donors by English label into reviewed/unreviewed."""
    entries = json.loads(rc8_json_path.resolve(strict=True).read_text(encoding='utf-8'))

    loc_by_id: dict[str, str] = {}
    if rc8_orig_path is not None and rc8_loc_path is not None:
        rc8_loader = CsvFile(
            Path(RULES_REL),
            'id',
            set(RULE_FIELDS),
            original_path=rc8_orig_path.resolve(strict=True),
            translation_path=rc8_loc_path.resolve(strict=True),
        )
        loc_by_id = {
            rid: row.get('options', '')
            for (rid,), row in rc8_loader.translation_id_data.items()
        }

    reviewed: dict[str, list[Rc8NavDonor]] = defaultdict(list)
    unreviewed: dict[str, list[Rc8NavDonor]] = defaultdict(list)

    for entry in entries:
        key = str(entry['key'])
        if not key.endswith('$options'):
            continue
        stage = int(entry['stage'])
        original = str(entry['original'])
        translation = str(entry.get('translation', ''))
        rid = key.split('#', 1)[1].rsplit('$', 1)[0]

        if rid in loc_by_id and stage in REVIEWED_STAGES:
            require(
                translation == loc_by_id[rid],
                f'{key}: ParaTranz 已审译文与 localization/rules.csv 不一致',
            )

        o_lines = [
            line.strip()
            for line in original.splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        t_lines = [
            line.strip()
            for line in translation.splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        t_by_id: dict[str, tuple[str, str]] = {}
        for t_line in t_lines:
            parsed_t = split_option_line(t_line)
            if parsed_t is not None:
                t_by_id[parsed_t[1]] = (parsed_t[2], t_line)

        for o_line in o_lines:
            parsed_o = split_option_line(o_line)
            if parsed_o is None:
                continue
            prio, opt_id, o_lbl = parsed_o
            if o_lbl not in TIER2_NAV_LABELS:
                continue
            if opt_id not in t_by_id:
                continue
            t_lbl, t_line = t_by_id[opt_id]
            if not contains_chinese(t_lbl):
                continue
            donor = Rc8NavDonor(
                rule_id=rid,
                donor_key=key,
                stage=stage,
                option_id=opt_id,
                priority=prio,
                original_line=o_line,
                translated_line=t_line,
                original_label=o_lbl,
                translated_label=t_lbl,
            )
            if stage in REVIEWED_STAGES:
                reviewed[o_lbl].append(donor)
            else:
                unreviewed[o_lbl].append(donor)

    return dict(reviewed), dict(unreviewed)


def load_tier2_targets_from_checklist(
    checklist_path: Path,
    askonia_rows: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    """Load and validate the 633 Tier 2 items from reusable_items.json."""
    items = json.loads(checklist_path.resolve(strict=True).read_text(encoding='utf-8'))
    tier2 = [
        item for item in items if item.get('disposition') == 'exclude_reusable_tier2'
    ]
    require(bool(tier2), f'清单中未找到 exclude_reusable_tier2 条目: {checklist_path}')
    seen_keys: set[str] = set()
    for item in tier2:
        key = str(item['key'])
        rid = str(item['rule_id'])
        field = str(item['field'])
        require(key not in seen_keys, f'清单存在重复键: {key}')
        seen_keys.add(key)
        require(field == 'options', f'{key}: Tier 2 仅应为 $options 字段')
        require(key == f'askoniaCrisis2.csv#{rid}$options', f'{key}: 键格式异常')
        require(rid in askonia_rows, f'{key}: RC9 askoniaCrisis2.csv 缺少规则 ID {rid}')
        require(
            askonia_rows[rid]['options'] == item['rc9_original'],
            f'{key}: 清单原文与 RC9 askoniaCrisis2.csv 不一致',
        )
    return tier2


def _select_canonical_donor(
    donors: list[Rc8NavDonor],
    target_opt_id: str,
) -> Rc8NavDonor:
    """Pick a deterministic reviewed donor, preferring matching option_id."""
    for donor in donors:
        if donor.option_id == target_opt_id:
            return donor
    return donors[0]


def audit_tier2_navigation(
    *,
    stock: Path,
    rc8_json: Path = DEFAULT_RC8_JSON,
    rc8_orig: Path | None = DEFAULT_RC8_ORIG,
    rc8_loc: Path | None = DEFAULT_RC8_LOC,
    reusable_checklist: Path | None = None,
    main_rules: Path | None = None,
    settings: Path | None = None,
) -> tuple[NavigationAuditReport, CsvFile]:
    """Audit Tier 2 navigation options against RC8 reviewed ParaTranz entries."""
    stock = stock.resolve(strict=True)
    askonia_loader = parse_csv_rules(stock, ASKONIA_REL)
    askonia_rows = {rid: row for (rid,), row in askonia_loader.original_id_data.items()}

    if main_rules is not None:
        main_loader = parse_csv_rules(main_rules.resolve(strict=True), RULES_REL)
        main_ids = {rid for (rid,) in main_loader.original_id_data}
        overlap = set(askonia_rows) & main_ids
        require(not overlap, f'与 rules.csv 存在重名 ID: {sorted(overlap)[:5]}')
        lower_overlap = {r.lower() for r in askonia_rows} & {
            r.lower() for r in main_ids
        }
        require(
            not lower_overlap,
            f'与 rules.csv 存在大小写冲突 ID: {sorted(lower_overlap)[:5]}',
        )

    if settings is not None:
        raw_settings = settings.resolve(strict=True).read_text(encoding='utf-8')
        stripped_settings = '\n'.join(
            line
            for line in raw_settings.splitlines()
            if not line.lstrip().startswith('#')
        )
        require(
            f'"{ASKONIA_REL}"' in stripped_settings,
            f'{settings} 未注册 {ASKONIA_REL}',
        )

    reviewed_map, unreviewed_map = build_rc8_nav_evidence(
        rc8_json, rc8_orig_path=rc8_orig, rc8_loc_path=rc8_loc
    )

    if reusable_checklist is None:
        raise ValueError('导航专项必须指定本次首轮导出的复用清单')
    tier2_rows = load_tier2_targets_from_checklist(reusable_checklist, askonia_rows)
    targets = [(str(item['rule_id']), str(item['key'])) for item in tier2_rows]
    checklist_source = str(reusable_checklist.resolve())

    reusable_items: list[ReusableNavItem] = []
    review_items: list[ReviewNavItem] = []
    control_char_items: list[str] = []
    label_counts: dict[str, Counter[str]] = defaultdict(Counter)

    for rid, target_key in targets:
        row = askonia_rows[rid]
        raw_opt = row['options']
        parsed = parse_single_option_cell(raw_opt)
        require(
            parsed is not None and parsed[3] in TIER2_NAV_LABELS,
            f'{target_key}: 不是单一标准选项格式: {raw_opt!r}',
        )
        assert parsed is not None
        leading_ws, prio, opt_id, label, trailing_ws = parsed
        ctrl_desc = describe_control_chars(leading_ws, trailing_ws, raw_opt)
        if ctrl_desc:
            control_char_items.append(target_key)

        reviewed_donors = reviewed_map.get(label, [])
        unreviewed_donors = unreviewed_map.get(label, [])
        reviewed_zh_set = sorted({d.translated_label for d in reviewed_donors})

        if len(reviewed_zh_set) == 1 and reviewed_donors:
            canonical_zh = reviewed_zh_set[0]
            donor = _select_canonical_donor(reviewed_donors, opt_id)
            prio_prefix = f'{prio}:' if prio else ''
            candidate_translation = (
                f'{leading_ws}{prio_prefix}{opt_id}:{canonical_zh}{trailing_ws}'
            )
            reusable_items.append(
                ReusableNavItem(
                    target_key=target_key,
                    rule_id=rid,
                    field='options',
                    priority=prio,
                    option_id=opt_id,
                    original=raw_opt,
                    option_label=label,
                    donor_key=donor.donor_key,
                    donor_stage=donor.stage,
                    donor_original=donor.original_line,
                    donor_translation=donor.translated_line,
                    reviewed_donor_count=len(reviewed_donors),
                    candidate_translation=candidate_translation,
                    preserved_control_chars=ctrl_desc,
                )
            )
            label_counts[label]['reusable'] += 1
        else:
            if not reviewed_donors:
                unrev_zh_set = sorted({d.translated_label for d in unreviewed_donors})
                reason = (
                    f'RC8 ParaTranz 缺少已审词条（stage 3/5/9 数为 0），'
                    f'仅有未审词条 {len(unreviewed_donors)} 条（候选: {unrev_zh_set}）'
                )
                if label == 'Close the comms interface':
                    reason += (
                        '；且未审译文“关闭通信界面”将 comms 译为“通信”，'
                        '与 RC8 已审导航词条“通讯”术语（切断通讯/打开通讯目录）冲突'
                    )
            else:
                reason = f'RC8 ParaTranz 已审词条存在多译文歧义: {reviewed_zh_set}'

            unrev_evidence = tuple(
                {
                    'donor_key': d.donor_key,
                    'stage': d.stage,
                    'original_line': d.original_line,
                    'translated_line': d.translated_line,
                    'translated_label': d.translated_label,
                }
                for d in unreviewed_donors
            )
            review_items.append(
                ReviewNavItem(
                    target_key=target_key,
                    rule_id=rid,
                    field='options',
                    priority=prio,
                    option_id=opt_id,
                    original=raw_opt,
                    option_label=label,
                    reason=reason,
                    reviewed_donor_count=len(reviewed_donors),
                    unreviewed_evidence=unrev_evidence,
                    rc9_trigger=row['trigger'],
                    rc9_text_preview=row['text'][:160],
                    rc9_script_preview=row['script'][:160],
                )
            )
            label_counts[label]['review'] += 1

    label_summary: dict[str, dict[str, Any]] = {}
    for label in sorted(label_counts):
        revs = reviewed_map.get(label, [])
        unrevs = unreviewed_map.get(label, [])
        label_summary[label] = {
            'tier2_total': (
                label_counts[label]['reusable'] + label_counts[label]['review']
            ),
            'reusable_count': label_counts[label]['reusable'],
            'review_count': label_counts[label]['review'],
            'rc8_reviewed_count': len(revs),
            'rc8_reviewed_variants': dict(Counter(d.translated_label for d in revs)),
            'rc8_unreviewed_count': len(unrevs),
            'rc8_unreviewed_variants': dict(
                Counter((d.stage, d.translated_label) for d in unrevs)
            )
            if unrevs
            else {},
        }
        # Convert tuple keys in rc8_unreviewed_variants to strings for JSON.
        label_summary[label]['rc8_unreviewed_variants'] = {
            f'stage{st}:{zh}': cnt
            for (st, zh), cnt in Counter(
                (d.stage, d.translated_label) for d in unrevs
            ).items()
        }

    report = NavigationAuditReport(
        total_tier2_count=len(targets),
        reusable_items=tuple(reusable_items),
        review_items=tuple(review_items),
        label_summary=label_summary,
        control_char_items=tuple(control_char_items),
        checklist_source=checklist_source,
    )
    return report, askonia_loader


def _write_tsv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text('', encoding='utf-8')
        return
    fieldnames = list(rows[0].keys())
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(
            stream, fieldnames=fieldnames, delimiter='\t', lineterminator='\n'
        )
        writer.writeheader()
        for row in rows:
            serialized = {
                k: (
                    json.dumps(v, ensure_ascii=False)
                    if isinstance(v, (str, list, tuple, dict))
                    else v
                )
                for k, v in row.items()
            }
            writer.writerow(serialized)


def build_paratranz_candidate_strings(
    report: NavigationAuditReport,
    askonia_loader: CsvFile,
) -> list[String]:
    """Build mergeable ParaTranz String objects for all reusable Tier 2 items."""
    row_by_id = {rid: row for (rid,), row in askonia_loader.original_id_data.items()}
    entries: list[String] = []
    for item in report.reusable_items:
        require(
            len(item.target_key) <= MAX_STRING_KEY_LENGTH,
            f'{item.target_key}: key 超过最大长度 {MAX_STRING_KEY_LENGTH}',
        )
        raw_context = askonia_loader.generate_row_context(row_by_id[item.rule_id])
        rc9_context, subs = re.subn(
            r'^版本：\S+', '版本：0.98.5a-RC9', raw_context, count=1
        )
        require(subs == 1, f'{item.target_key}: 导出版本上下文前缀替换失败')
        ctrl_note = (
            f'；保留控制字符: {item.preserved_control_chars}'
            if item.preserved_control_chars
            else ''
        )
        rc9_context += (
            f'\n复用来源：{item.donor_key} (stage:{item.donor_stage}){ctrl_note}'
        )
        entries.append(
            String(
                key=item.target_key,
                original=item.original,
                translation=item.candidate_translation,
                stage=1,
                context=rc9_context,
            )
        )
    return entries


def export_navigation_audit(
    *,
    stock: Path,
    output: Path,
    rc8_json: Path = DEFAULT_RC8_JSON,
    rc8_orig: Path | None = DEFAULT_RC8_ORIG,
    rc8_loc: Path | None = DEFAULT_RC8_LOC,
    reusable_checklist: Path | None = None,
    main_rules: Path | None = None,
    settings: Path | None = None,
) -> tuple[Path, NavigationAuditReport, list[String]]:
    """Run Tier 2 audit and write checklists + mergeable ParaTranz JSON to TEMP."""
    stock = stock.resolve(strict=True)
    if main_rules is None:
        candidate_main = stock.parent.parent / 'rules.csv'
        if candidate_main.is_file():
            main_rules = candidate_main
    if settings is None:
        candidate_settings = stock.parents[2] / 'config/settings.json'
        if candidate_settings.is_file():
            settings = candidate_settings
    inputs = [stock, rc8_json]
    for opt_path in (rc8_orig, rc8_loc, reusable_checklist, main_rules, settings):
        if opt_path is not None:
            inputs.append(opt_path)
    output = ensure_safe_temp_output(output, *inputs)

    output.mkdir(parents=True, exist_ok=False)
    if reusable_checklist is None:
        if rc8_orig is None or rc8_loc is None:
            raise ValueError('生成导航清单需要 RC8 原文与译文')
        scan = output / 'scan'
        export_askonia_new_terms(
            stock=stock,
            output=scan,
            main_rules=main_rules,
            settings=settings,
            rc8_orig=rc8_orig,
            rc8_loc=rc8_loc,
            rc8_json=rc8_json,
        )
        reusable_checklist = scan / 'checklists/reusable_items.json'
    report, askonia_loader = audit_tier2_navigation(
        stock=stock,
        rc8_json=rc8_json,
        rc8_orig=rc8_orig,
        rc8_loc=rc8_loc,
        reusable_checklist=reusable_checklist,
        main_rules=main_rules,
        settings=settings,
    )
    entries = build_paratranz_candidate_strings(report, askonia_loader)

    checklists_dir = output / 'checklists'
    checklists_dir.mkdir(parents=True, exist_ok=True)

    reusable_dicts = [asdict(item) for item in report.reusable_items]
    review_dicts = [asdict(item) for item in report.review_items]

    (checklists_dir / 'reusable_candidates.json').write_text(
        json.dumps(reusable_dicts, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    _write_tsv(checklists_dir / 'reusable_candidates.tsv', reusable_dicts)

    (checklists_dir / 'review_items.json').write_text(
        json.dumps(review_dicts, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    _write_tsv(checklists_dir / 'review_items.tsv', review_dicts)

    summary = {
        'total_tier2_count': report.total_tier2_count,
        'reusable_count': len(report.reusable_items),
        'review_count': len(report.review_items),
        'control_char_item_count': len(report.control_char_items),
        'control_char_items': list(report.control_char_items),
        'checklist_source': report.checklist_source,
        'label_summary': report.label_summary,
    }
    (checklists_dir / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )

    candidate_json = output / 'paratranz_candidates' / ASKONIA_JSON_REL
    CsvFile.write_json_strings(candidate_json, entries)
    readback = CsvFile.read_json_strings(candidate_json)
    expected_sorted = sorted(entries, key=lambda e: e.key)
    require(readback == expected_sorted, 'ParaTranz 候选 JSON 导出回读不一致')

    return candidate_json, report, expected_sorted


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--stock', type=Path, required=True, help='RC9 原版 askoniaCrisis2.csv'
    )
    parser.add_argument(
        '--rc8-json',
        type=Path,
        default=DEFAULT_RC8_JSON,
        help='RC8 ParaTranz rules.json',
    )
    parser.add_argument(
        '--rc8-orig', type=Path, default=DEFAULT_RC8_ORIG, help='RC8 original/rules.csv'
    )
    parser.add_argument(
        '--rc8-loc',
        type=Path,
        default=DEFAULT_RC8_LOC,
        help='RC8 localization/rules.csv',
    )
    parser.add_argument(
        '--reusable-checklist',
        type=Path,
        default=None,
        help='rc9_askonia_new_terms 产出的 reusable_items.json',
    )
    parser.add_argument(
        '--main-rules', type=Path, default=None, help='RC9 原版 rules.csv'
    )
    parser.add_argument(
        '--settings', type=Path, default=None, help='RC9 原版 settings.json'
    )
    parser.add_argument(
        '--output', type=Path, required=True, help='TEMP 下尚不存在的输出目录'
    )
    args = parser.parse_args()
    candidate_json, report, entries = export_navigation_audit(
        stock=args.stock,
        output=args.output,
        rc8_json=args.rc8_json,
        rc8_orig=args.rc8_orig,
        rc8_loc=args.rc8_loc,
        reusable_checklist=args.reusable_checklist,
        main_rules=args.main_rules,
        settings=args.settings,
    )
    print(
        f'已完成 {report.total_tier2_count} 条 Tier 2 导航核查：'
        f'可复用 {len(entries)} 条（已输出至 {candidate_json}），'
        f'歧义留审 {len(report.review_items)} 条'
    )


if __name__ == '__main__':
    main()

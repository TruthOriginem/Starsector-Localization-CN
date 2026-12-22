"""Export 82 RC9 revised rules.csv $text terms (stage:0) and handoff evidence."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from para_tranz.config import (
    EXPORTED_STRING_CONTEXT_PREFIX,
    MAX_STRING_KEY_LENGTH,
    PROJECT_DIRECTORY,
)
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.utils.util import String

from .manifest import (
    EXCLUDED_DRAFT_ITEMS,
    EXCLUDED_OBSOLETE_ITEMS,
    ITEMS,
    ITEMS_BY_KEY,
    RETRANSLATE_ITEMS,
    REUSABLE_ITEMS,
    AuditItem,
    validate_manifest,
)

RULES_REL = 'data/campaign/rules.csv'
RULES_JSON_REL = Path('data/campaign/rules.json')
RULE_FIELDS = {'text', 'options', 'script'}

DEFAULT_CORE = Path('F:/Game/Starsector/0985-RC9/starsector-core')
DEFAULT_RC8_ORIG = PROJECT_DIRECTORY / 'original'
DEFAULT_RC8_LOC = PROJECT_DIRECTORY / 'localization'
DEFAULT_DISPLAY_DIR = (
    Path(os.environ.get('TEMP', tempfile.gettempdir()))
    / 'rc9-display110-2783ce3e/tooltip_scripts'
)
DEFAULT_CLASSIFIED_TSV = (
    Path(os.environ.get('TEMP', tempfile.gettempdir()))
    / 'rc9-research-0985-8bd69f7b/report/pending_1289_classified.tsv'
)

HIGHLIGHT_CMD_RE = re.compile(r'^(?:Highlight|SetTextHighlights)\s+(.+)$', re.MULTILINE)
HIGHLIGHT_ARG_RE = re.compile(r'"([^"]+)"|(\S+)')


@dataclass(frozen=True)
class ExportResult:
    """Paths and counts produced by an isolated export run."""

    output_dir: Path
    draft_json: Path
    reusable_json: Path
    reusable_tsv: Path
    excluded_json: Path
    excluded_tsv: Path
    summary_json: Path
    retranslate_count: int
    reusable_count: int
    excluded_draft_count: int
    excluded_obsolete_count: int


def require(condition: bool, message: str) -> None:
    """Fail closed with ValueError when an audit invariant breaks."""
    if not condition:
        raise ValueError(message)


def _ensure_safe_temp_output(output: Path, *inputs: Path) -> Path:
    resolved = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    require(
        resolved != temp and resolved.is_relative_to(temp) and not resolved.exists(),
        f'输出目录必须是 TEMP 下尚不存在的目录: {resolved}',
    )
    repo = PROJECT_DIRECTORY.resolve()
    require(not resolved.is_relative_to(repo), f'输出目录不得位于仓库内: {resolved}')
    for src in inputs:
        src_res = src.resolve()
        require(
            not resolved.is_relative_to(src_res)
            and not src_res.is_relative_to(resolved),
            f'输出目录不得与输入路径重叠: {resolved} vs {src_res}',
        )
    return resolved


def extract_highlight_targets(script: str) -> list[str]:
    """Return literal or variable arguments passed to Highlight/SetTextHighlights."""
    targets: list[str] = []
    for match in HIGHLIGHT_CMD_RE.finditer(script):
        raw_args = match.group(1).strip()
        for arg_match in HIGHLIGHT_ARG_RE.finditer(raw_args):
            token = arg_match.group(1) or arg_match.group(2)
            if token:
                targets.append(token)
    return targets


def _normalize_audit_target(text: str) -> str:
    """Normalize cp1252 smart quotes / weird chars the same way CsvFile does."""
    return text.replace('\udc93', '"').replace('\x93', '"')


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
            writer.writerow(
                {
                    k: json.dumps(v, ensure_ascii=False)
                    if isinstance(v, (str, list, dict))
                    else v
                    for k, v in row.items()
                }
            )


def _verify_reusable_item(
    item: AuditItem,
    *,
    stock_text: str,
    rc8_orig_text: str,
    rc8_loc_text: str,
    audit_row: dict[str, Any],
) -> None:
    require(
        audit_row['source'] == rc8_orig_text
        and audit_row['translation'] == rc8_loc_text
        and bool(rc8_loc_text),
        f'{item.key}: 可复用项的 RC8 原译与审计台账不一致',
    )
    err = check_rule_text(stock_text, rc8_loc_text)
    if item.csv_id == 'CMSNTextSuitedPart1_persean':
        require(
            err == '显示文本含控制标记、特殊引号或转义'
            and check_rule_text(
                stock_text,
                rc8_loc_text.replace('[联盟宪章]', '联盟宪章'),
            )
            is None,
            f'{item.key}: 仅预期 [联盟宪章] 方括号触发 MARKUP，实际={err}',
        )
    else:
        require(err is None, f'{item.key}: 可复用旧译未通过规则文本守卫: {err}')


def review_note(item: AuditItem, stock_row: dict[str, str]) -> str:
    """Verify every RC9 variable and highlight target is documented in hint."""
    stock_text = stock_row.get('text', '')
    for var in sorted(set(VARIABLE.findall(stock_text))):
        require(var in item.hint, f'{item.key}: hint 缺少变量提示 {var}')
    for target in extract_highlight_targets(stock_row.get('script', '')):
        require(target in item.hint, f'{item.key}: hint 缺少高亮参数提示 {target}')
    return (
        f'RC8→RC9 差异：{item.diff_summary}\n'
        f'译审提示：{item.hint}\n'
        f'上下游与可见性：{item.visibility_note}'
    )


def _load_tsv_102(tsv_path: Path) -> dict[str, dict[str, str]]:
    with tsv_path.open('r', encoding='utf-8', newline='') as stream:
        rows = [
            row
            for row in csv.DictReader(stream, delimiter='\t', strict=True)
            if row.get('subcat') == 'changed_text_substantive'
        ]
    require(len(rows) == 102, f'期望 TSV 中有 102 条，实际 {len(rows)}')
    by_key = {row['key']: row for row in rows}
    require(
        set(by_key) == set(ITEMS_BY_KEY),
        f'TSV 键集与清单不一致: {set(by_key) ^ set(ITEMS_BY_KEY)}',
    )
    for row in rows:
        item = ITEMS_BY_KEY[row['key']]
        require(
            int(row['index']) == item.tsv_index
            and row['field'] == 'text'
            and row['audit_status'] == 'changed_source'
            and row['other_team'] == 'False',
            f'{item.key}: TSV 元数据不符: {row}',
        )
    return by_key


def _verify_display_baseline(display_dir: Path) -> dict[str, dict[str, Any]]:
    audit_path = display_dir / 'audit/mapped-dispositions.json'
    receipts_path = display_dir / 'candidate/verified-mapped.json'
    draft_path = display_dir / 'terms/draft/data/campaign/rules.json'
    recheck_path = display_dir / 'terms/recheck/data/campaign/rules.json'

    audit_rows = json.loads(audit_path.read_text(encoding='utf-8'))
    audit_by_key = {row['key']: row for row in audit_rows}
    receipt_keys = {k for _, _, k, _ in json.loads(receipts_path.read_text('utf-8'))}
    draft_keys = {e['key'] for e in json.loads(draft_path.read_text('utf-8'))}
    recheck_keys = {e['key'] for e in json.loads(recheck_path.read_text('utf-8'))}

    for item in ITEMS:
        arow = audit_by_key.get(item.key)
        require(arow is not None, f'{item.key}: 缺少 display110 审计记录')
        assert arow is not None
        require(
            arow['kind'] == 'csv'
            and arow['path'] == RULES_REL
            and arow['status'] == 'changed_source'
            and arow['resolution']['status'] == 'pending',
            f'{item.key}: 非 pending changed_source 状态: {arow["resolution"]}',
        )
        require(item.key not in receipt_keys, f'{item.key}: 已有写入回执')

    expected_draft = {item.key for item in EXCLUDED_DRAFT_ITEMS}
    require(
        (set(ITEMS_BY_KEY) & draft_keys) == expected_draft,
        f'terms/draft 交集不符: {(set(ITEMS_BY_KEY) & draft_keys) ^ expected_draft}',
    )
    require(
        not (set(ITEMS_BY_KEY) & recheck_keys),
        f'terms/recheck 不应包含本批键: {set(ITEMS_BY_KEY) & recheck_keys}',
    )
    return audit_by_key


def export_revised_text_terms(
    *,
    core: Path = DEFAULT_CORE,
    display_dir: Path = DEFAULT_DISPLAY_DIR,
    classified_tsv: Path = DEFAULT_CLASSIFIED_TSV,
    rc8_orig: Path = DEFAULT_RC8_ORIG,
    rc8_loc: Path = DEFAULT_RC8_LOC,
    output: Path,
) -> ExportResult:
    """Audit all 102 items fail-closed and export 82 stage:0 entries + handoff files."""
    validate_manifest()
    core = core.resolve(strict=True)
    display_dir = display_dir.resolve(strict=True)
    classified_tsv = classified_tsv.resolve(strict=True)
    rc8_orig = rc8_orig.resolve(strict=True)
    rc8_loc = rc8_loc.resolve(strict=True)
    output = _ensure_safe_temp_output(
        output, core, display_dir, classified_tsv, rc8_orig, rc8_loc
    )

    _load_tsv_102(classified_tsv)
    audit_by_key = _verify_display_baseline(display_dir)

    stock_csv = core / RULES_REL
    overlay_csv = display_dir / 'candidate/overlay' / RULES_REL
    rc8_orig_csv = rc8_orig / RULES_REL
    rc8_loc_csv = rc8_loc / RULES_REL

    stock_rows = rule_rows(read_rules_file(stock_csv))
    overlay_rows = rule_rows(read_rules_file(overlay_csv))
    rc8_orig_rows = rule_rows(read_rules_file(rc8_orig_csv))
    rc8_loc_rows = rule_rows(read_rules_file(rc8_loc_csv))

    reusable_records: list[dict[str, Any]] = []
    excluded_records: list[dict[str, Any]] = []

    for item in ITEMS:
        srow = stock_rows.get(item.csv_id)
        orow = overlay_rows.get(item.csv_id)
        require(srow is not None and orow is not None, f'{item.key}: 缺少 RC9/覆盖行')
        assert srow is not None and orow is not None
        require(
            srow['text'] == orow['text'],
            f'{item.key}: display110 覆盖层与 RC9 原版不一致（疑似提前写入）',
        )
        require(
            not item.csv_id.upper().startswith('DEV')
            and 'isDevMode' not in srow.get('conditions', ''),
            f'{item.key}: 属于 DEV 规则，不应纳入',
        )

        if item.disposition == 'excluded_obsolete':
            require(
                srow['text'] == '' and orow['text'] == '',
                f'{item.key}: 标记为失效清空，但 RC9 原文非空',
            )
            excluded_records.append(
                {
                    **asdict(item),
                    'rc8_source': audit_by_key[item.key]['source'],
                    'rc8_translation': audit_by_key[item.key]['translation'],
                    'rc9_text': srow['text'],
                    'rc9_script': srow['script'],
                }
            )
            continue

        if item.disposition == 'excluded_terms_draft':
            excluded_records.append(
                {
                    **asdict(item),
                    'rc8_source': audit_by_key[item.key]['source'],
                    'rc8_translation': audit_by_key[item.key]['translation'],
                    'rc9_text': _normalize_audit_target(srow['text']),
                }
            )
            continue

        require(bool(srow['text']), f'{item.key}: 活跃项在 RC9 原版正文为空')
        normalized_stock = _normalize_audit_target(srow['text'])
        require(
            normalized_stock == audit_by_key[item.key]['target'],
            f'{item.key}: RC9 原版与审计目标不一致',
        )

        if item.disposition == 'reusable':
            old_row = rc8_orig_rows[item.csv_id]
            loc_row = rc8_loc_rows[item.csv_id]
            _verify_reusable_item(
                item,
                stock_text=normalized_stock,
                rc8_orig_text=old_row['text'],
                rc8_loc_text=loc_row['text'],
                audit_row=audit_by_key[item.key],
            )
            reusable_records.append(
                {
                    **asdict(item),
                    'rc8_source': old_row['text'],
                    'rc9_source': normalized_stock,
                    'rc8_translation': loc_row['text'],
                    'evidence': (
                        f'{item.diff_summary}；{item.hint}；'
                        f'已核对 RC8 原/译与审计台账一致，未写入覆盖。'
                    ),
                }
            )

    # Build stage:0 String objects via official CsvFile loader
    retranslate_ids = {item.csv_id for item in RETRANSLATE_ITEMS}
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        loader = CsvFile(
            Path(RULES_REL),
            'id',
            set(RULE_FIELDS),
            original_path=stock_csv,
            translation_path=work / 'no-translation.csv',
        )
        loader.original_id_data = {
            k: row
            for k, row in loader.original_id_data.items()
            if k[0] in retranslate_ids
        }
        all_entries = loader.get_strings()
        retranslate_keys = {item.key for item in RETRANSLATE_ITEMS}
        entries: list[String] = []
        for entry in all_entries:
            if entry.key not in retranslate_keys:
                continue
            item = ITEMS_BY_KEY[entry.key]
            stock_text = _normalize_audit_target(stock_rows[item.csv_id]['text'])
            require(
                entry.original == stock_text,
                f'{entry.key}: CsvFile 读取原文与 RC9 不一致',
            )
            require(
                len(entry.key) <= MAX_STRING_KEY_LENGTH,
                f'{entry.key}: key 超过最大长度 {MAX_STRING_KEY_LENGTH}',
            )
            require(
                bool(entry.original) and entry.translation == '' and entry.stage == 0,
                f'{entry.key}: stage:0 空译导出前提不满足',
            )
            suffix_ctx = entry.context.split(' ', 1)[1]
            entry.context = f'版本：0.98.5a-RC9 {suffix_ctx}\n' + review_note(
                item, stock_rows[item.csv_id]
            )
            entries.append(entry)

        require(
            len(entries) == len(RETRANSLATE_ITEMS)
            and {e.key for e in entries} == retranslate_keys,
            f'导出词条数量不符: {len(entries)} != {len(RETRANSLATE_ITEMS)}',
        )

        result_dir = work / 'out'
        draft_json = result_dir / 'draft' / RULES_JSON_REL
        CsvFile.write_json_strings(draft_json, entries)
        roundtrip = CsvFile.read_json_strings(draft_json)
        expected_sorted = sorted(entries, key=lambda e: e.key)
        require(roundtrip == expected_sorted, 'CsvFile JSON 往返回读不一致')

        reusable_json = result_dir / 'reusable_handoff.json'
        reusable_tsv = result_dir / 'reusable_handoff.tsv'
        reusable_json.write_text(
            json.dumps(reusable_records, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        _write_tsv(reusable_tsv, reusable_records)

        excluded_json = result_dir / 'excluded_items.json'
        excluded_tsv = result_dir / 'excluded_items.tsv'
        excluded_json.write_text(
            json.dumps(excluded_records, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        _write_tsv(excluded_tsv, excluded_records)

        summary_json = result_dir / 'summary.json'
        summary_data = {
            'total_subcat_changed_text_substantive': len(ITEMS),
            'retranslate_stage0_count': len(entries),
            'reusable_handoff_count': len(reusable_records),
            'excluded_terms_draft_count': len(EXCLUDED_DRAFT_ITEMS),
            'excluded_obsolete_count': len(EXCLUDED_OBSOLETE_ITEMS),
            'overlay_written': False,
            'sources': {
                'core': str(core),
                'display_dir': str(display_dir),
                'classified_tsv': str(classified_tsv),
            },
        }
        summary_json.write_text(
            json.dumps(summary_data, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        result_dir.rename(output)

    return ExportResult(
        output_dir=output,
        draft_json=output / 'draft' / RULES_JSON_REL,
        reusable_json=output / 'reusable_handoff.json',
        reusable_tsv=output / 'reusable_handoff.tsv',
        excluded_json=output / 'excluded_items.json',
        excluded_tsv=output / 'excluded_items.tsv',
        summary_json=output / 'summary.json',
        retranslate_count=len(RETRANSLATE_ITEMS),
        reusable_count=len(REUSABLE_ITEMS),
        excluded_draft_count=len(EXCLUDED_DRAFT_ITEMS),
        excluded_obsolete_count=len(EXCLUDED_OBSOLETE_ITEMS),
    )


def _extract_subset_csv(src_csv: Path, dest_csv: Path, target_ids: set[str]) -> None:
    """Copy header + rows matching target_ids verbatim using raw bytes."""
    raw = src_csv.read_bytes()
    text = raw.decode('utf-8', errors='surrogateescape')
    lines = text.splitlines(keepends=True)
    header_line = lines[0]
    rows = list(csv.reader(text.splitlines()))
    header = rows[0]
    id_idx = header.index('id')

    # Walk physical lines alongside logical CSV records
    out_chunks = [header_line]
    buf = ''
    for line in lines[1:]:
        buf += line
        try:
            parsed = next(csv.reader([buf]))
        except csv.Error:
            continue
        # Wait until quote balance closes
        if buf.count('"') % 2 != 0:
            continue
        if parsed and parsed[id_idx] in target_ids:
            out_chunks.append(buf)
        buf = ''
    dest_csv.write_bytes(''.join(out_chunks).encode('utf-8', errors='surrogateescape'))


def _replace_csv_rows(base_csv: Path, updated_csv: Path, dest_csv: Path) -> None:
    """Splice updated CSV rows (by id) back into a copy of base_csv."""
    updated_by_id: dict[str, str] = {}
    upd_text = updated_csv.read_bytes().decode('utf-8', errors='surrogateescape')
    upd_lines = upd_text.splitlines(keepends=True)
    header = next(csv.reader([upd_lines[0]]))
    id_idx = header.index('id')
    buf = ''
    for line in upd_lines[1:]:
        buf += line
        if buf.count('"') % 2 != 0:
            continue
        parsed = next(csv.reader([buf]))
        if parsed:
            updated_by_id[parsed[id_idx]] = buf
        buf = ''

    base_text = base_csv.read_bytes().decode('utf-8', errors='surrogateescape')
    base_lines = base_text.splitlines(keepends=True)
    out_chunks = [base_lines[0]]
    buf = ''
    for line in base_lines[1:]:
        buf += line
        if buf.count('"') % 2 != 0:
            continue
        parsed = next(csv.reader([buf]))
        rid = parsed[id_idx] if parsed else ''
        out_chunks.append(updated_by_id.get(rid, buf))
        buf = ''
    dest_csv.write_bytes(''.join(out_chunks).encode('utf-8', errors='surrogateescape'))


def verify_csv_roundtrip(
    *,
    stock_csv: Path,
    base_overlay_csv: Path,
    draft_json: Path,
    work_dir: Path,
) -> Path:
    """Round-trip synthetic payloads via CsvFile.update_strings/save_file."""
    work_dir.mkdir(parents=True, exist_ok=True)
    all_ids = {item.csv_id for item in ITEMS}
    sub_stock = work_dir / 'sub_stock.csv'
    sub_rt = work_dir / 'sub_rt.csv'
    _extract_subset_csv(stock_csv, sub_stock, all_ids)
    _extract_subset_csv(base_overlay_csv, sub_rt, all_ids)

    entries = {e.key: e for e in CsvFile.read_json_strings(draft_json)}
    require(
        len(entries) == len(RETRANSLATE_ITEMS),
        f'draft JSON 条数不符: {len(entries)}',
    )

    # Representative edge keys: leading-space ID, 0x93 normalized row, * * * divider,
    # OR branches, new variables + SetTextHighlights, Highlight literal, Highlight vars.
    # Synthetic sentinels only: never create candidate prose for untranslated keys.
    sample_payloads = {
        'rules.csv# gaFCReturnHubLeague$text': '哨兵甲\n\n哨兵乙',
        'rules.csv#gaDataMissionTextBasicOrPirates$text': (
            '甲 $gaData_systemName 乙 $gaData_planetName 丙 $heOrShe '
            '丁 $gaData_dist 戊 $gaData_target 己\n\n庚\n\n辛 $gaData_reward 壬'
        ),
        'rules.csv#gaKAReturnToAcademy2$text': '* * *\n\n甲\n\n乙\n\n丙',
        'rules.csv#contactGreetingAristo$text': (
            '甲 $personName 乙\nOR\n丙 $playerName 丁 $personName 戊\nOR\n'
            '己 $heOrShe 庚\n\n辛 $hisOrHer 壬'
        ),
        'rules.csv#lptOfferTextBarRich$text': (
            '甲 $lpt_hisOrHer 乙 $lpt_heOrShe 丙\n\n'
            '丁 $lpt_heOrShe 戊 $lpt_systemName 己 $lpt_visitTargetName '
            '庚 $lpt_entityName 辛 $lpt_reward 壬 $lpt_dist 癸'
        ),
        'rules.csv#ZGRtechTurnInResponseFirst$text': (
            '甲\n\n乙 Faro Inesis 丙\n\n丁\n\n戊'
        ),
        'rules.csv#CBPirateAristo$text': (
            '甲 $HeOrShe 乙\n\n丙 $PersonName 丁 $hisOrHer '
            '戊 $bcb_TargetHeOrShe 己\n\n庚 $bcb_systemName '
            '辛 $bcb_dist 壬 $bcb_reward 癸 $bcb_days 甲'
        ),
    }

    updates: list[String] = []
    for key, payload in sample_payloads.items():
        orig_entry = entries[key]
        updates.append(
            String(
                key=key,
                original=orig_entry.original,
                translation=payload,
                stage=1,
                context=(f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：rules.csv\n行：00001'),
            )
        )

    loader = CsvFile(
        Path(RULES_REL),
        'id',
        set(RULE_FIELDS),
        original_path=sub_stock,
        translation_path=sub_rt,
    )
    loader.update_strings(updates)
    loader.save_file()

    # Re-read and verify exact round-trip preservation
    reloaded = CsvFile(
        Path(RULES_REL),
        'id',
        set(RULE_FIELDS),
        original_path=sub_stock,
        translation_path=sub_rt,
    )
    for key, payload in sample_payloads.items():
        cid = ITEMS_BY_KEY[key].csv_id
        actual = reloaded.translation_id_data[(cid,)]['text']
        require(actual == payload, f'{key}: CSV 往返回读不一致')

    # Negative control: CsvFile.validate_before_save rejects Chinese curly quotes
    neg_csv = work_dir / 'neg_curly.csv'
    shutil.copyfile(sub_rt, neg_csv)
    neg_loader = CsvFile(
        Path(RULES_REL),
        'id',
        set(RULE_FIELDS),
        original_path=sub_stock,
        translation_path=neg_csv,
    )
    bad_entry = entries['rules.csv#gaKAReturnToAcademy2$text']
    neg_loader.update_strings(
        [
            String(
                key=bad_entry.key,
                original=bad_entry.original,
                translation='* * *\n\n“非法中文引号”',
                stage=1,
                context=(f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：rules.csv\n行：00001'),
            )
        ]
    )
    rejected = False
    try:
        neg_loader.save_file()
    except ValueError:
        rejected = True
    require(rejected, '负控失败：CsvFile 未拦截中文弯引号')

    rt_csv = work_dir / 'roundtrip_rules.csv'
    _replace_csv_rows(base_overlay_csv, sub_rt, rt_csv)
    return rt_csv


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, default=DEFAULT_CORE)
    parser.add_argument('--display-dir', type=Path, default=DEFAULT_DISPLAY_DIR)
    parser.add_argument('--classified-tsv', type=Path, default=DEFAULT_CLASSIFIED_TSV)
    parser.add_argument('--rc8-orig', type=Path, default=DEFAULT_RC8_ORIG)
    parser.add_argument('--rc8-loc', type=Path, default=DEFAULT_RC8_LOC)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    res = export_revised_text_terms(**vars(args))
    print(
        f'已导出 {res.retranslate_count} 条 stage:0 待复译词条到 {res.draft_json}；'
        f'单列 {res.reusable_count} 条可复用旧译证据到 {res.reusable_json}；'
        f'排除 {res.excluded_draft_count} 条 terms/draft 与 '
        f'{res.excluded_obsolete_count} 条失效清空规则。'
    )


if __name__ == '__main__':
    main()

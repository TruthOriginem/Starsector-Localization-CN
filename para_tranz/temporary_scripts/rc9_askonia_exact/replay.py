"""Isolated manifest export and replay verification for RC9 askoniaCrisis2.csv."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

from para_tranz.config import (
    EXPORTED_STRING_CONTEXT_PREFIX,
    MAX_STRING_KEY_LENGTH,
)
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String, configure_logging

from ..rc9_askonia_new_terms.export import ensure_safe_temp_output
from .audit import (
    ASKONIA_REL,
    DEFAULT_RC8_JSON,
    DEFAULT_RC8_LOC,
    DEFAULT_RC8_ORIG,
    RULE_FIELDS,
    ExactAuditReport,
    audit_askonia_exact,
    hold_manifest_rows,
    mergeable_manifest_rows,
    parse_csv_rules,
    report_summary_dict,
    require,
)

ASKONIA_JSON_REL = Path(ASKONIA_REL).with_suffix('.json')
ALL_CSV_COLS = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')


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


def _compare_csv_cells(stock_csv: Path, other_csv: Path) -> list[tuple[str, str]]:
    """Return all (key, kind) differences across active and raw CSV rows."""
    stock_loader = parse_csv_rules(stock_csv, ASKONIA_REL)
    other_loader = parse_csv_rules(other_csv, ASKONIA_REL)
    require(
        len(stock_loader.original_data) == len(other_loader.original_data),
        f'CSV 总行数不一致: {len(stock_loader.original_data)} vs '
        f'{len(other_loader.original_data)}',
    )
    diffs: list[tuple[str, str]] = []
    for idx, (s_row, o_row) in enumerate(
        zip(stock_loader.original_data, other_loader.original_data, strict=True),
        start=1,
    ):
        rid = s_row.get('id', '')
        for col in ALL_CSV_COLS:
            if s_row.get(col, '') != o_row.get(col, ''):
                key = (
                    f'askoniaCrisis2.csv#{rid}${col}'
                    if rid and not rid.startswith('#')
                    else f'raw_row_{idx}${col}'
                )
                diffs.append((key, col))
    return diffs


def write_checklists(checklist_dir: Path, report: ExactAuditReport) -> dict[str, Path]:
    """Write mergeable_manifest, hold_manifest, and summary into checklists/."""
    checklist_dir.mkdir(parents=True, exist_ok=True)
    mergeable_rows = mergeable_manifest_rows(report)
    hold_rows = hold_manifest_rows(report)
    summary = report_summary_dict(report)

    paths: dict[str, Path] = {}
    for name, rows in (
        ('mergeable_manifest', mergeable_rows),
        ('hold_manifest', hold_rows),
    ):
        json_path = checklist_dir / f'{name}.json'
        tsv_path = checklist_dir / f'{name}.tsv'
        json_path.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        _write_tsv(tsv_path, rows)
        paths[f'{name}_json'] = json_path
        paths[f'{name}_tsv'] = tsv_path

    summary_path = checklist_dir / 'summary.json'
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    paths['summary_json'] = summary_path
    return paths


def replay_askonia_exact(
    *,
    stock: Path,
    output: Path,
    main_rules: Path | None = None,
    settings: Path | None = None,
    rc8_orig: Path = DEFAULT_RC8_ORIG,
    rc8_loc: Path = DEFAULT_RC8_LOC,
    rc8_json: Path = DEFAULT_RC8_JSON,
    reusable_json: Path | None = None,
) -> tuple[Path, ExactAuditReport, dict[str, Any]]:
    """Audit, export manifests, and run isolated CSV write-back + roundtrip checks."""
    stock = stock.resolve(strict=True)
    if main_rules is None:
        candidate_main = stock.parent.parent / 'rules.csv'
        if candidate_main.is_file():
            main_rules = candidate_main
    if settings is None:
        candidate_settings = stock.parents[2] / 'config/settings.json'
        if candidate_settings.is_file():
            settings = candidate_settings

    inputs = [stock, rc8_orig, rc8_loc, rc8_json]
    if main_rules is not None:
        inputs.append(main_rules)
    if settings is not None:
        inputs.append(settings)
    if reusable_json is not None:
        inputs.append(reusable_json)
    output = ensure_safe_temp_output(output, *inputs)

    report = audit_askonia_exact(
        stock=stock,
        main_rules=main_rules,
        settings=settings,
        rc8_orig=rc8_orig,
        rc8_loc=rc8_loc,
        rc8_json=rc8_json,
        reusable_json=reusable_json,
    )

    output.mkdir(parents=True)
    write_checklists(output / 'checklists', report)

    # Build isolated ParaTranz JSON containing only the verified mergeable entries.
    askonia_loader = parse_csv_rules(stock, ASKONIA_REL)
    row_index_by_id: dict[str, int] = {}
    for idx, row in enumerate(askonia_loader.original_data, start=1):
        rid = row['id']
        if rid and not rid.startswith('#'):
            row_index_by_id[rid] = idx

    entries: list[String] = []
    for item in report.mergeable_items:
        require(
            len(item.target_key) <= MAX_STRING_KEY_LENGTH,
            f'词条 key 超长: {item.target_key}',
        )
        row_no = row_index_by_id[item.rule_id]
        entries.append(
            String(
                key=item.target_key,
                original=item.original,
                translation=item.candidate_translation,
                stage=1,
                context=(
                    '版本：0.98.5a-RC9 词条格式：v2\n'
                    f'文件：askoniaCrisis2.csv\n'
                    f'行：{str(row_no).zfill(5)}'
                ),
            )
        )

    mergeable_json = output / 'para_tranz' / ASKONIA_JSON_REL
    mergeable_json.parent.mkdir(parents=True, exist_ok=True)
    CsvFile.write_json_strings(mergeable_json, entries)

    replay_report = replay_entries(stock, output, mergeable_json)
    replay_report['summary'] = report_summary_dict(report)
    (output / 'replay_report.json').write_text(
        json.dumps(replay_report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    return output, report, replay_report


def replay_entries(stock: Path, output: Path, mergeable_json: Path) -> dict[str, Any]:
    """Validate RC9 entries before adapting in-memory context for the RC8 loader."""
    overlay_csv = output / 'overlay' / ASKONIA_REL
    overlay_csv.parent.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(stock, overlay_csv)
    raw = parse_csv_rules(stock).original_id_data
    expected = {}
    entries = []
    for entry in CsvFile.read_json_strings(mergeable_json):
        rid, field = entry.key.removeprefix('askoniaCrisis2.csv#').rsplit('$', 1)
        require(
            entry.key == f'askoniaCrisis2.csv#{rid}${field}'
            and field in RULE_FIELDS
            and entry.key not in expected
            and entry.stage == 1
            and bool(entry.translation)
            and entry.context.startswith('版本：0.98.5a-RC9 词条格式：v2\n')
            and raw[(rid,)][field] == entry.original,
            f'候选键、版本或原文不符: {entry.key}',
        )
        expected[entry.key] = entry.translation
        entries.append(
            replace(
                entry,
                context=EXPORTED_STRING_CONTEXT_PREFIX
                + entry.context.split('\n', 1)[1],
            )
        )

    def apply(path: Path, updates: list[String]) -> None:
        loader = CsvFile(
            Path(ASKONIA_REL),
            'id',
            set(RULE_FIELDS),
            original_path=stock,
            translation_path=path,
        )
        loader.update_strings(updates)
        loader.save_file()

    apply(overlay_csv, entries)
    diffs = _compare_csv_cells(stock, overlay_csv)
    require(
        len(diffs) == len(expected) and {k for k, _ in diffs} == expected.keys(),
        '隔离回写差分与核准键集合不符',
    )
    actual = parse_csv_rules(overlay_csv).original_id_data
    for key, value in expected.items():
        rid, field = key.split('#', 1)[1].rsplit('$', 1)
        require(actual[(rid,)][field] == value, f'回写后译文不一致: {key}')
    first = overlay_csv.read_bytes()
    apply(overlay_csv, entries)
    require(overlay_csv.read_bytes() == first, '重复回写不满足幂等性')
    scratch = output / 'scratch_reverse' / ASKONIA_REL
    scratch.parent.mkdir(parents=True)
    shutil.copyfile(overlay_csv, scratch)
    apply(scratch, [replace(entry, translation=entry.original) for entry in entries])
    require(not _compare_csv_cells(stock, scratch), '逆向恢复后仍存在差分')
    return dict(
        stock_csv=str(stock),
        overlay_csv=str(overlay_csv),
        mergeable_json=str(mergeable_json),
        diff_count=len(diffs),
        idempotent=True,
        reverse_restore_diff_count=0,
    )


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--stock', type=Path, required=True, help='RC9 原版 askoniaCrisis2.csv'
    )
    parser.add_argument(
        '--main-rules', type=Path, default=None, help='RC9 原版 rules.csv'
    )
    parser.add_argument(
        '--settings', type=Path, default=None, help='RC9 原版 settings.json'
    )
    parser.add_argument(
        '--reusable-json',
        type=Path,
        default=None,
        help='可选：对照核验的 reusable_items.json 路径',
    )
    parser.add_argument(
        '--output', type=Path, required=True, help='TEMP 下尚不存在的输出目录'
    )
    args = parser.parse_args()
    out, report, _ = replay_askonia_exact(
        stock=args.stock,
        output=args.output,
        main_rules=args.main_rules,
        settings=args.settings,
        reusable_json=args.reusable_json,
    )
    print(
        f'隔离审核与回写通过：{out} '
        f'(总核查={report.audited_total}, 可合并={len(report.mergeable_items)}, '
        f'留审={len(report.hold_items)})'
    )


if __name__ == '__main__':
    main()

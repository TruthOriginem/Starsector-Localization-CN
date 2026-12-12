"""Export confirmed active, player-visible, RC9-only askoniaCrisis2.csv terms."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from para_tranz.config import MAX_STRING_KEY_LENGTH, PROJECT_DIRECTORY
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String, configure_logging

from .classifier import (
    ASKONIA_REL,
    RULE_FIELDS,
    RULES_REL,
    ClassificationReport,
    build_rc8_donor_index,
    classify_askonia_rules,
    parse_csv_rules,
    report_summary_dict,
    require,
)

DEFAULT_RC8_ORIG = PROJECT_DIRECTORY / 'original/data/campaign/rules.csv'
DEFAULT_RC8_LOC = PROJECT_DIRECTORY / 'localization/data/campaign/rules.csv'
DEFAULT_RC8_JSON = PROJECT_DIRECTORY / 'para_tranz/output/data/campaign/rules.json'
ASKONIA_JSON_REL = Path(ASKONIA_REL).with_suffix('.json')


def _ensure_safe_temp_output(output: Path, *inputs: Path) -> Path:
    resolved = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    require(
        resolved != temp and resolved.is_relative_to(temp) and not resolved.exists(),
        f'输出目录必须是 TEMP 下尚不存在的目录: {resolved}',
    )
    repo = PROJECT_DIRECTORY.resolve()
    require(
        not resolved.is_relative_to(repo),
        f'输出目录不得位于仓库内: {resolved}',
    )
    for src in inputs:
        src_res = src.resolve()
        require(
            not resolved.is_relative_to(src_res)
            and not src_res.is_relative_to(resolved),
            f'输出目录不得与输入路径重叠: {resolved} vs {src_res}',
        )
    return resolved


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
                k: json.dumps(v, ensure_ascii=False) if isinstance(v, str) else v
                for k, v in row.items()
            }
            writer.writerow(serialized)


def _write_checklists(checklist_dir: Path, report: ClassificationReport) -> None:
    checklist_dir.mkdir(parents=True, exist_ok=True)
    datasets: tuple[tuple[str, list[dict[str, Any]]], ...] = (
        ('reusable_items', [asdict(item) for item in report.reusable_items]),
        ('mixed_items', [asdict(item) for item in report.mixed_items]),
        ('hard_display_items', [asdict(item) for item in report.hard_display_items]),
    )
    for name, items in datasets:
        (checklist_dir / f'{name}.json').write_text(
            json.dumps(items, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        _write_tsv(checklist_dir / f'{name}.tsv', items)

    (checklist_dir / 'summary.json').write_text(
        json.dumps(report_summary_dict(report), ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )


def export_askonia_new_terms(
    *,
    stock: Path,
    output: Path,
    main_rules: Path | None = None,
    settings: Path | None = None,
    rc8_orig: Path = DEFAULT_RC8_ORIG,
    rc8_loc: Path = DEFAULT_RC8_LOC,
    rc8_json: Path | None = DEFAULT_RC8_JSON,
) -> tuple[Path, ClassificationReport, list[String]]:
    """Classify askoniaCrisis2.csv and write stage:0 RC9 JSON + checklists into TEMP."""
    stock = stock.resolve(strict=True)
    if main_rules is None:
        candidate_main = stock.parent.parent / 'rules.csv'
        if candidate_main.is_file():
            main_rules = candidate_main
    if settings is None:
        candidate_settings = stock.parents[2] / 'config/settings.json'
        if candidate_settings.is_file():
            settings = candidate_settings

    inputs = [stock, rc8_orig, rc8_loc]
    if main_rules is not None:
        inputs.append(main_rules)
    if settings is not None:
        inputs.append(settings)
    output = _ensure_safe_temp_output(output, *inputs)

    askonia_loader = parse_csv_rules(stock, ASKONIA_REL)
    main_ids: set[str] | None = None
    if main_rules is not None:
        main_loader = parse_csv_rules(main_rules, RULES_REL)
        main_ids = {rid for (rid,) in main_loader.original_id_data}

    donors = build_rc8_donor_index(rc8_orig, rc8_loc, rc8_json)
    report = classify_askonia_rules(
        askonia_loader,
        donors,
        main_rules_ids=main_ids,
        settings_path=settings,
    )

    export_keys = report.export_keys
    raw_by_id = {rid: row for (rid,), row in askonia_loader.original_id_data.items()}

    # Build String objects via CsvFile.get_strings() on a dedicated loader instance.
    export_loader = CsvFile(
        Path(ASKONIA_REL),
        'id',
        set(RULE_FIELDS),
        original_path=stock,
        translation_path=output / '__no_translation__.csv',
    )
    selected_ids = {k.split('#', 1)[1].split('$', 1)[0] for k in export_keys}
    export_loader.original_id_data = {
        key: row
        for key, row in export_loader.original_id_data.items()
        if key[0] in selected_ids
    }
    entries = [s for s in export_loader.get_strings() if s.key in export_keys]
    require(
        len(entries) == len(export_keys) and {e.key for e in entries} == export_keys,
        f'导出词条键集与分类范围不符: {len(entries)} vs {len(export_keys)}',
    )

    for entry in entries:
        require(
            len(entry.key) <= MAX_STRING_KEY_LENGTH,
            f'{entry.key}: key 超过最大长度 {MAX_STRING_KEY_LENGTH}',
        )
        require(
            bool(entry.original) and entry.translation == '' and entry.stage == 0,
            f'{entry.key}: 导出词条必须有原文、译文为空且 stage=0',
        )
        rid = entry.key.split('#', 1)[1].split('$', 1)[0]
        col = entry.key.rsplit('$', 1)[1]
        require(
            entry.original == raw_by_id[rid][col],
            f'{entry.key}: String 归一化后与 CsvFile 原文不一致',
        )
        entry.context, substitutions = re.subn(
            r'^版本：\S+', '版本：0.98.5a-RC9', entry.context, count=1
        )
        require(substitutions == 1, f'{entry.key}: 导出版本上下文前缀替换失败')

    output.mkdir(parents=True, exist_ok=False)
    draft_json = output / ASKONIA_JSON_REL
    export_loader.write_json_strings(draft_json, entries)
    readback = export_loader.read_json_strings(draft_json)
    expected_sorted = sorted(entries, key=lambda e: e.key)
    require(readback == expected_sorted, 'JSON 导出回读不一致')

    _write_checklists(output / 'checklists', report)
    return draft_json, report, expected_sorted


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
        '--output', type=Path, required=True, help='TEMP 下尚不存在的输出目录'
    )
    args = parser.parse_args()
    draft_json, report, entries = export_askonia_new_terms(
        stock=args.stock,
        output=args.output,
        main_rules=args.main_rules,
        settings=args.settings,
    )
    print(
        f'已导出 {len(entries)} 条 RC9 askoniaCrisis2.csv 待译词条到 {draft_json} '
        f'(可复用清单 {len(report.reusable_items)} 条, '
        f'混合清单 {len(report.mixed_items)} 条, '
        f'难辨显示参数清单 {len(report.hard_display_items)} 条)'
    )


if __name__ == '__main__':
    main()

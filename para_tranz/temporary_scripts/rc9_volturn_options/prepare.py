"""Prepare the fixed Volturn #1736/#1737 option candidate in an isolated TEMP dir."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    VOLTURN_SHRINE_CONTROLS,
    VOLTURN_SHRINE_POST_LPP_RULE,
    VOLTURN_SHRINE_STOCK_OPTION,
    VOLTURN_SHRINE_ZH_OPTION,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import require
from para_tranz.temporary_scripts.rule_data_guards import check_options, rule_rows
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS, anchors
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

HERE = Path(__file__).resolve().parent
WITNESS = HERE / 'rows.json'
OLD_OPTION = '3:lpp_volturnVisitStart:Take a shuttle to visit the Luddic shrine'
DONOR_OPTION = '3:lpp_volturnVisitStart:乘坐穿梭机前去拜访卢德圣地'
TARGET_SPECS = (
    (1736, 'lppVolturnShrineOption'),
    (1737, 'lppVolturnShrineOptionAgain'),
)
HELD_SPEC = (1738, VOLTURN_SHRINE_POST_LPP_RULE)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def _files_in(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}


def validate_witness_rows(
    witness: list[dict[str, Any]],
    canonical_by_row: Mapping[int, list[Any]],
    mapped_by_row: Mapping[int, dict[str, Any]],
    game_rows: Mapping[str, Mapping[str, str]],
    old_rows: Mapping[str, Mapping[str, str]],
    donor_rows: Mapping[str, Mapping[str, str]],
    stock_rows: Mapping[str, Mapping[str, str]],
    baseline_rows: Mapping[str, Mapping[str, str]],
) -> list[Approval]:
    """Validate fixed #1736/#1737/#1738 witness rows and build two approvals."""
    require(len(witness) == 3, 'rows.json 须恰含 1736/1737/1738 三条固定见证')
    by_row = {entry['row']: entry for entry in witness}
    require(set(by_row) == {1736, 1737, 1738}, 'rows.json 行号集合异常')

    held_row, held_rid = HELD_SPEC
    held_entry = by_row[held_row]
    held_key = f'rules.csv#{held_rid}$options'
    require(
        held_entry['canonical']
        == ['csv', RULES, held_key, 'missing_key', OLD_OPTION, DONOR_OPTION, None],
        '1738 canonical 固定见证漂移',
    )
    require(
        canonical_by_row[held_row] == held_entry['canonical']
        and [mapped_by_row[held_row].get(k) for k in FIELDS] == held_entry['canonical'],
        '1738 台账漂移',
    )
    require(
        mapped_by_row[held_row].get('resolution')
        == {'status': 'pending', 'target': None, 'additional_targets': []},
        '1738 处置状态必须保持 pending',
    )
    require(
        game_rows.get(held_rid) == held_entry['old']
        and old_rows.get(held_rid) == held_entry['old']
        and donor_rows.get(held_rid) == held_entry['donor'],
        '1738 旧版或译文行漂移',
    )
    require(
        held_entry['old']['options'] == OLD_OPTION
        and held_entry['donor']['options'] == DONOR_OPTION,
        '1738 固定旧原译漂移',
    )
    require(
        held_entry['stock'] is None and held_entry['baseline'] is None,
        '1738 stock/baseline 见证必须为空',
    )
    require(
        held_rid not in stock_rows and held_rid not in baseline_rows,
        '1738 不得在 RC9 原版或基底中存在',
    )

    approvals: list[Approval] = []
    for row_num, rid in TARGET_SPECS:
        entry = by_row[row_num]
        key = f'rules.csv#{rid}$options'
        expected_canonical = [
            'csv',
            RULES,
            key,
            'changed_source',
            OLD_OPTION,
            DONOR_OPTION,
            VOLTURN_SHRINE_STOCK_OPTION,
        ]
        require(entry['canonical'] == expected_canonical, f'{row_num} canonical 漂移')
        require(
            canonical_by_row[row_num] == expected_canonical
            and [mapped_by_row[row_num].get(k) for k in FIELDS] == expected_canonical,
            f'{row_num} 台账漂移',
        )
        require(
            mapped_by_row[row_num].get('resolution')
            == {'status': 'pending', 'target': None, 'additional_targets': []},
            f'{row_num} 处置状态必须为 pending',
        )
        require(
            game_rows.get(rid) == entry['old']
            and old_rows.get(rid) == entry['old']
            and donor_rows.get(rid) == entry['donor'],
            f'{row_num} 旧版或译文行漂移',
        )
        require(
            entry['old']['options'] == OLD_OPTION
            and entry['donor']['options'] == DONOR_OPTION,
            f'{row_num} 固定旧原译漂移',
        )
        require(
            stock_rows.get(rid) == entry['stock']
            and baseline_rows.get(rid) == entry['baseline']
            and entry['stock'] == entry['baseline'],
            f'{row_num} RC9 原版或基底行漂移',
        )
        for field, expected_value in VOLTURN_SHRINE_CONTROLS[rid].items():
            require(
                stock_rows[rid].get(field) == expected_value
                and baseline_rows[rid].get(field) == expected_value,
                f'{rid}.{field} 控制字段漂移',
            )
        require(
            stock_rows[rid]['options'] == VOLTURN_SHRINE_STOCK_OPTION
            and VOLTURN_SHRINE_STOCK_OPTION.split(':', 2)[:2]
            == VOLTURN_SHRINE_ZH_OPTION.split(':', 2)[:2]
            == ['21', 'lpp_volturnVisitStart']
            and check_options(VOLTURN_SHRINE_STOCK_OPTION, VOLTURN_SHRINE_ZH_OPTION)
            is None,
            f'{rid}.options 优先级、动作 ID 或标签检查失败',
        )
        approvals.append(
            Approval(key, rid, VOLTURN_SHRINE_STOCK_OPTION, VOLTURN_SHRINE_ZH_OPTION)
        )
    return approvals


def build_candidate(
    out_dir: Path,
    repo_root: Path,
    witness_path: Path,
    *,
    baseline_layer: Path | None = None,
    baseline_audit: Path | None = None,
) -> dict[str, Any]:
    """Verify anchors and materialize the isolated candidate layer."""
    temp = Path(os.environ['TEMP']).resolve()
    out_dir = out_dir.resolve()
    require(
        out_dir != temp and out_dir.is_relative_to(temp),
        f'输出目录必须位于 TEMP 下：{out_dir}',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    ptr_layer, ptr_audit, use, jars = anchors(ptr, use_ptr)
    explicit_baseline = baseline_layer is not None or baseline_audit is not None
    require(
        (baseline_layer is None) == (baseline_audit is None),
        '--baseline-layer 与 --baseline-audit 须同时提供或同时省略',
    )
    layer = ptr_layer if baseline_layer is None else baseline_layer.resolve(strict=True)
    audit = ptr_audit if baseline_audit is None else baseline_audit.resolve(strict=True)
    inv = use / 'data-inventory-checked/data-audit.json'
    stock = Path(_read_json(layer / 'changes.json')['stock'])
    core = stock.parents[2]

    canonical = _read_json(inv)
    mapped = _read_json(audit / 'mapped-dispositions.json')
    require(
        len(canonical) == len(mapped) == 17847
        and all(
            [r[k] for k in FIELDS] == c for r, c in zip(mapped, canonical, strict=True)
        ),
        '17,847 条台账结构或字段漂移',
    )

    paths = [
        repo_root / 'game data' / RULES,
        repo_root / 'original' / RULES,
        repo_root / 'localization' / RULES,
        stock,
        layer / 'overlay' / RULES,
    ]
    raw_texts = [read_rules_file(p) for p in paths]
    tables = [rule_rows(text) for text in raw_texts]
    witness = _read_json(witness_path)
    approvals = validate_witness_rows(
        witness,
        {i: canonical[i] for i in (1736, 1737, 1738)},
        {i: mapped[i] for i in (1736, 1737, 1738)},
        tables[0],
        tables[1],
        tables[2],
        tables[3],
        tables[4],
    )

    result, edits, already = apply_batch(raw_texts[4], raw_texts[3], approvals)
    require(len(edits) == 2 and not already, '写入数量异常')

    candidate = out_dir / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        result.encode('utf-8', errors='surrogateescape')
    )
    before_files = _files_in(layer / 'overlay')
    after_files = _files_in(candidate / 'overlay')
    require(
        len(before_files) == len(after_files) == 674
        and before_files.keys() == after_files.keys()
        and [
            k
            for k in before_files
            if before_files[k].read_bytes() != after_files[k].read_bytes()
        ]
        == [RULES],
        'overlay 文件集合或字节差分异常',
    )
    new_rows = rule_rows(result)
    require(
        list(new_rows) == list(tables[4]) and len(new_rows) == 10627,
        'rules.csv 规则 ID 或顺序变化',
    )
    require(
        {
            (rid, col)
            for rid in new_rows
            for col in new_rows[rid]
            if new_rows[rid][col] != tables[4][rid][col]
        }
        == {(rid, 'options') for _, rid in TARGET_SPECS},
        'rules.csv 差分超出 Volturn #1736/#1737 options',
    )

    prior = _read_json(layer / 'verified-mapped.json')
    additions = [['csv', RULES, a.key, 'verified_write'] for a in approvals]
    require(
        not ({tuple(x[:3]) for x in prior} & {tuple(x[:3]) for x in additions}),
        '目标回执与既有回执冲突',
    )
    (candidate / 'verified-mapped.json').write_text(
        json.dumps(prior + additions, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    shutil.copy2(layer / 'changes.json', candidate / 'changes.json')
    (candidate / 'result.json').write_text(
        json.dumps(additions, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )

    refs: dict[str, Any] = {
        'layer': str(layer),
        'audit': str(audit),
        'use': str(use),
        'reviewed': str(jars),
        'stock': str(stock),
        'core': str(core),
        'inventory': str(inv),
        'explicit_baseline': explicit_baseline,
        'head': subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=repo_root, text=True
        ).strip(),
    }
    (out_dir / 'anchors.json').write_text(
        json.dumps(refs, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    check = [
        *paths,
        inv,
        audit / 'mapped-dispositions.json',
        layer / 'verified-mapped.json',
        layer / 'changes.json',
        ptr / 'checked-data-layer-pointer.txt',
        ptr / 'checked-data-audit-pointer.txt',
        use_ptr,
        use / 'latest-formal-v3-replay.txt',
        *before_files.values(),
        *[
            jars / n
            for n in (
                'starfarer_obf.jar',
                'starfarer.api.jar',
                'fs.common_obf.jar',
                'fs.sound_obf.jar',
            )
        ],
        *core.glob('*.jar'),
    ]
    finger = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in check}
    (out_dir / 'fingerprints.json').write_text(
        json.dumps(finger, indent=2) + '\n', encoding='utf-8'
    )
    return refs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--output',
        type=Path,
        default=None,
        help='TEMP 下的工作目录（默认使用当前脚本所在 TEMP 目录）',
    )
    parser.add_argument(
        '--baseline-layer',
        type=Path,
        default=None,
        help='可选的基线候选层目录（默认读取 TEMP 指针）',
    )
    parser.add_argument(
        '--baseline-audit',
        type=Path,
        default=None,
        help='可选的基线审计目录（默认读取 TEMP 指针）',
    )
    args = parser.parse_args()
    out_dir = HERE if args.output is None else args.output.resolve()
    if args.output is not None:
        require(not out_dir.exists(), f'输出目录已存在：{out_dir}')
        out_dir.mkdir(parents=True, exist_ok=False)
        for asset in ('rows.json', 'manifest.tsv', 'sites.tsv', 'log4j.properties'):
            if (HERE / asset).is_file():
                shutil.copy2(HERE / asset, out_dir / asset)
    refs = build_candidate(
        out_dir,
        Path.cwd().resolve(),
        WITNESS,
        baseline_layer=args.baseline_layer,
        baseline_audit=args.baseline_audit,
    )
    print(
        'PASS three sources and translations; 17847 audit rows; '
        '674 files; two options; anchors',
        refs,
    )


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise SystemExit(1) from exc

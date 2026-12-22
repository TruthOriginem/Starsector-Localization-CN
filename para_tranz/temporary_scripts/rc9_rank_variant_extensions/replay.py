"""Isolated idempotent reversible replay for default_ranks (4) and variants (4)."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import tempfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED as SHARED_EXTENDED,
)
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    Closure,
    known_closures,
    read_inventory,
    reconcile,
)
from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired

from .guards import (
    DEFAULT_RANKS_PATH,
    EXTENDED,
    NEW_VARIANT_PATHS,
    SOURCE_KEYS,
    SPECS,
    TARGET_KEYS,
    Key,
    read_utf8_exact,
    require,
    verify_legacy_sources,
    verify_overlay,
    write_utf8_exact,
)
from .patcher import apply_json_specs, reverse_json_specs

REPO = Path(__file__).resolve().parents[3]


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def _validate_paths(base: Path, stock_core: Path, output: Path) -> None:
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    require(
        not output.is_relative_to(base)
        and not base.is_relative_to(output)
        and not output.is_relative_to(REPO)
        and not stock_core.is_relative_to(output)
        and not output.is_relative_to(stock_core),
        '输出不能与仓库、基底或原版目录重叠',
    )
    require(
        (stock_core / DEFAULT_RANKS_PATH).is_file(),
        f'找不到 RC9 原版 {DEFAULT_RANKS_PATH}：{stock_core}',
    )
    require(
        (base / 'overlay' / DEFAULT_RANKS_PATH).is_file(),
        f'基底缺少 {DEFAULT_RANKS_PATH}',
    )


def replay(
    base: Path,
    stock_core: Path,
    output: Path,
    *,
    inventory_path: Path,
    orig_root: Path | None = None,
    loc_root: Path | None = None,
    relocated: Mapping[Key, tuple[Key, ...]] | None = None,
    closures: dict[Key, Closure] | None = None,
    base_extended: Mapping[Key, tuple[Key, ...]] | None = None,
) -> Path:
    """Replay the 8 target slots onto base into a fresh TEMP output directory."""
    base = base.resolve()
    stock_core = stock_core.resolve()
    output = output.resolve()
    orig_dir = (orig_root or REPO / 'original').resolve()
    loc_dir = (loc_root or REPO / 'localization').resolve()
    _validate_paths(base, stock_core, output)

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    require(
        len(old_keys) == len(set(old_keys)), '基底 verified-mapped.json 存在重复回执'
    )
    receipt_set = set(old_keys)
    for source_key in SOURCE_KEYS:
        require(source_key in receipt_set, f'基底缺少源键回执：{source_key}')
    for target_key in TARGET_KEYS:
        require(target_key not in receipt_set, f'基底已包含目标回执：{target_key}')

    verify_legacy_sources(orig_dir, loc_dir, stock_core)

    inventory = read_inventory(inventory_path.resolve())
    reloc_map = RELOCATED if relocated is None else relocated
    closure_map = known_closures() if closures is None else closures
    ext = SHARED_EXTENDED if base_extended is None else {**base_extended, **EXTENDED}
    base_overlay = base / 'overlay'
    base_res = reconcile(inventory, receipt_set, reloc_map, closure_map, ext)
    verify_overlay(inventory, stock_core, base_overlay, receipt_set)

    # 1. Patch default_ranks.json (4 slots: 1 rank + 3 AI core posts).
    rank_specs = [spec for spec in SPECS if spec.group == 'default_ranks']
    stock_ranks_raw = read_utf8_exact(stock_core / DEFAULT_RANKS_PATH)
    base_ranks_raw = read_utf8_exact(base_overlay / DEFAULT_RANKS_PATH)

    patched_ranks, rank_edited, rank_already = apply_json_specs(
        base_ranks_raw, stock_ranks_raw, DEFAULT_RANKS_PATH, rank_specs
    )
    require(
        len(rank_edited) == len(rank_specs) and not rank_already,
        'default_ranks.json 4 个目标并非全部处于待写英文原值状态',
    )
    again_ranks, rank_edited2, rank_already2 = apply_json_specs(
        patched_ranks, stock_ranks_raw, DEFAULT_RANKS_PATH, rank_specs
    )
    require(
        again_ranks == patched_ranks
        and not rank_edited2
        and rank_already2 == [spec.target_key for spec in rank_specs],
        'default_ranks.json 重放不幂等',
    )
    restored_ranks, rank_rev, rank_rev_already = reverse_json_specs(
        patched_ranks, stock_ranks_raw, DEFAULT_RANKS_PATH, rank_specs
    )
    require(
        len(rank_rev) == len(rank_specs)
        and not rank_rev_already
        and restored_ranks == base_ranks_raw,
        'default_ranks.json 逆向恢复无法逐字节还原基底',
    )

    # 2. Patch 4 new .variant files from stock_core (not present in base_overlay).
    variant_specs = [spec for spec in SPECS if spec.group == 'variant_display_name']
    patched_variants: dict[str, str] = {}
    for spec in variant_specs:
        require(
            not (base_overlay / spec.target_path).exists(),
            f'基底覆盖层不应预先存在新增文件：{spec.target_path}',
        )
        stock_var_raw = read_utf8_exact(stock_core / spec.target_path)
        patched_var, var_edited, var_already = apply_json_specs(
            stock_var_raw, stock_var_raw, spec.target_path, [spec]
        )
        require(
            var_edited == [spec.target_key] and not var_already,
            f'{spec.target_path} 未命中预期写入',
        )
        again_var, var_edited2, var_already2 = apply_json_specs(
            patched_var, stock_var_raw, spec.target_path, [spec]
        )
        require(
            again_var == patched_var
            and not var_edited2
            and var_already2 == [spec.target_key],
            f'{spec.target_path} 重放不幂等',
        )
        restored_var, var_rev, var_rev_already = reverse_json_specs(
            patched_var, stock_var_raw, spec.target_path, [spec]
        )
        require(
            var_rev == [spec.target_key]
            and not var_rev_already
            and restored_var == stock_var_raw,
            f'{spec.target_path} 逆向恢复无法逐字节还原 RC9 原版',
        )
        patched_variants[spec.target_path] = patched_var

    # 3. Materialize isolated candidate tree.
    base_files = _files_in(base_overlay)
    output.mkdir(parents=True)
    candidate = output / 'candidate'
    cand_overlay = candidate / 'overlay'
    shutil.copytree(base_overlay, cand_overlay)
    write_utf8_exact(cand_overlay / DEFAULT_RANKS_PATH, patched_ranks)
    for rel_path, content in patched_variants.items():
        write_utf8_exact(cand_overlay / rel_path, content)

    after_files = _files_in(cand_overlay)
    added_files = set(after_files) - set(base_files)
    removed_files = set(base_files) - set(after_files)
    changed_existing = {
        rel
        for rel in base_files
        if base_files[rel].read_bytes() != after_files[rel].read_bytes()
    }
    require(
        not removed_files
        and added_files == set(NEW_VARIANT_PATHS)
        and changed_existing == {DEFAULT_RANKS_PATH},
        f'隔离覆盖层文件改动不符合预期：added={sorted(added_files)}, '
        f'changed={sorted(changed_existing)}, removed={sorted(removed_files)}',
    )

    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    added_entries = [
        [spec.target_loader, spec.target_path, spec.target_key_str, 'verified_write']
        for spec in SPECS
    ]
    (candidate / 'result.json').write_text(
        json.dumps(added_entries, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (candidate / 'verified-mapped.json').write_text(
        json.dumps([*old_ledger, *added_entries], ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )

    # 4. Post-write guard and cross-loader/cross-file reconciliation.
    new_receipts = receipt_set | set(TARGET_KEYS)
    verify_overlay(
        inventory,
        stock_core,
        cand_overlay,
        new_receipts,
        base_overlay_root=base_overlay,
    )
    after_res = reconcile(inventory, new_receipts, reloc_map, closure_map, ext)
    require(
        Counter(r.status for r in base_res.values())
        == Counter(r.status for r in after_res.values()),
        '增补扩展目标回执不得改变旧键处置总数（禁止双计旧键）',
    )
    changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
    require(
        set(changed_keys) == set(SOURCE_KEYS) and len(changed_keys) == len(SOURCE_KEYS),
        f'对账结果仅允许更新 7 个源键，实际变化：{changed_keys}',
    )
    for source_key, targets in EXTENDED.items():
        res = after_res[source_key]
        require(
            res.status == 'verified_write'
            and res.target == source_key
            and res.additional_targets == targets,
            f'源键 {source_key} 对账结构异常：{res}',
        )
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path, help='基底 candidate 目录')
    parser.add_argument(
        '--stock',
        required=True,
        type=Path,
        help='RC9 原版 starsector-core 目录',
    )
    parser.add_argument(
        '--inventory', required=True, type=Path, help='RC8 盘点 data-audit.json'
    )
    parser.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = parser.parse_args()
    try:
        candidate = replay(
            args.base,
            args.stock,
            args.output,
            inventory_path=args.inventory,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()

"""Replay the 15 RC9 descriptions.csv same-source extensions into a new TEMP dir."""

from __future__ import annotations

import argparse
import csv
import io
import json
import shutil
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
    known_closures,
    read_inventory,
    reconcile,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    ReviewRequired,
    Site,
    csv_sites,
    normalize,
    splice,
)

from .guards import (
    DESC_MAP_ITEM,
    DESCRIPTION_EXTENDED,
    DESCRIPTIONS,
    SOURCE_KEYS,
    SPECS,
    TARGET_KEYS,
    ExtensionSpec,
    Key,
    description_rows,
    read_descriptions_file,
    require,
    verify_descriptions_receipts,
    verify_legacy_sources,
    verify_overlay,
)

REPO = Path(__file__).resolve().parents[3]


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def _csv_token(value: str) -> str:
    buf = io.StringIO(newline='')
    csv.writer(buf, lineterminator='\r\n').writerow([value])
    return buf.getvalue().removesuffix('\r\n')


def _raw_at(text: str, site: Site) -> str:
    return text[site.start : site.end]


def apply_descriptions_batch(
    raw_text: str,
    stock_raw: str,
    specs: Sequence[ExtensionSpec] = SPECS,
) -> tuple[str, list[str], list[str]]:
    """Idempotently splice RC8 translations into target descriptions.csv cells."""
    sites = csv_sites(raw_text, DESCRIPTIONS, DESC_MAP_ITEM)
    stock_sites = csv_sites(stock_raw, DESCRIPTIONS, DESC_MAP_ITEM)
    edits: list[tuple[Site, str]] = []
    applied: list[str] = []
    already: list[str] = []
    for spec in specs:
        key_str = spec.target_key_str
        require(
            key_str in sites and key_str in stock_sites,
            f'缺少目标定位键：{key_str}',
        )
        site = sites[key_str]
        stock_site = stock_sites[key_str]
        require(
            normalize(stock_site.value) == spec.source,
            f'RC9 原版目标单元格与预期原文不符：{key_str}',
        )
        if normalize(site.value) == spec.translation:
            already.append(key_str)
            continue
        require(
            _raw_at(raw_text, site) == _raw_at(stock_raw, stock_site)
            and normalize(site.value) == spec.source,
            f'基底目标单元格并非未修改的原版文本：{key_str}',
        )
        edits.append((site, _csv_token(spec.translation)))
        applied.append(key_str)
    patched = splice(raw_text, edits) if edits else raw_text
    return patched, applied, already


def reverse_descriptions_batch(
    patched_raw: str,
    stock_raw: str,
    specs: Sequence[ExtensionSpec] = SPECS,
) -> tuple[str, list[str]]:
    """Reverse the 15 extended targets back to exact RC9 stock bytes."""
    sites = csv_sites(patched_raw, DESCRIPTIONS, DESC_MAP_ITEM)
    stock_sites = csv_sites(stock_raw, DESCRIPTIONS, DESC_MAP_ITEM)
    edits: list[tuple[Site, str]] = []
    reverted: list[str] = []
    for spec in specs:
        key_str = spec.target_key_str
        require(
            key_str in sites and key_str in stock_sites, f'逆向缺少定位键：{key_str}'
        )
        site = sites[key_str]
        stock_site = stock_sites[key_str]
        require(
            normalize(site.value) == spec.translation,
            f'逆向目标单元格并非预期译文：{key_str}',
        )
        edits.append((site, _raw_at(stock_raw, stock_site)))
        reverted.append(key_str)
    return splice(patched_raw, edits), reverted


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path | None = None,
    original_path: Path | None = None,
    localization_path: Path | None = None,
    relocated_map: Mapping[Key, tuple[Key, ...]] | None = None,
    closures_map: dict[Key, Closure] | None = None,
    base_extended_map: Mapping[Key, tuple[Key, ...]] | None = None,
) -> Path:
    """Replay the 15 descriptions.csv extensions onto base in a new TEMP dir."""
    base, stock_path, output = base.resolve(), stock_path.resolve(), output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    require(
        not output.is_relative_to(base)
        and not base.is_relative_to(output)
        and not output.is_relative_to(REPO)
        and not stock_path.is_relative_to(output),
        '输出不能与仓库、基底或原版目录重叠',
    )
    require(stock_path.is_file(), f'找不到 RC9 原版 {DESCRIPTIONS}：{stock_path}')
    base_desc_path = base / 'overlay' / DESCRIPTIONS
    require(base_desc_path.is_file(), f'基底缺少 {DESCRIPTIONS}')

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    require(
        len(old_keys) == len(set(old_keys)),
        '基底 verified-mapped.json 存在重复回执',
    )
    receipt_set = set(old_keys)
    for source_key in SOURCE_KEYS:
        require(
            source_key in receipt_set,
            f'基底缺少源键回执：{source_key[2]}',
        )
    for target_key in TARGET_KEYS:
        require(
            target_key not in receipt_set,
            f'基底已包含目标回执：{target_key[2]}',
        )

    orig_file = original_path or (REPO / 'original' / DESCRIPTIONS)
    loc_file = localization_path or (REPO / 'localization' / DESCRIPTIONS)
    stock_raw = read_descriptions_file(stock_path, strict_utf8=True)
    base_raw = read_descriptions_file(base_desc_path, strict_utf8=True)
    orig_raw = read_descriptions_file(orig_file, strict_utf8=False)
    loc_raw = read_descriptions_file(loc_file, strict_utf8=False)

    stock_table = description_rows(stock_raw)
    base_table = description_rows(base_raw)
    orig_table = description_rows(orig_raw)
    loc_table = description_rows(loc_raw)

    verify_legacy_sources(orig_table, loc_table, stock_table)
    verify_descriptions_receipts(stock_raw, base_raw, receipt_set)

    base_ext = EXTENDED if base_extended_map is None else base_extended_map
    extended_map = {**base_ext, **DESCRIPTION_EXTENDED}
    relocated = RELOCATED if relocated_map is None else relocated_map
    if inventory_path is not None:
        inventory = read_inventory(inventory_path)
        closures = known_closures() if closures_map is None else closures_map
        base_res = reconcile(inventory, receipt_set, relocated, closures, extended_map)
        verify_overlay(
            inventory,
            stock_table,
            base_table,
            receipt_set,
            stock_raw=stock_raw,
            overlay_raw=base_raw,
        )
    else:
        inventory = None
        closures = None
        base_res = None

    patched_raw, applied, already = apply_descriptions_batch(base_raw, stock_raw, SPECS)
    require(
        len(applied) == len(SPECS) and not already,
        '基底 descriptions.csv 目标单元格并非全部为待写原版英文',
    )

    again_raw, applied2, already2 = apply_descriptions_batch(
        patched_raw, stock_raw, SPECS
    )
    require(
        again_raw == patched_raw
        and not applied2
        and already2 == [spec.target_key_str for spec in SPECS],
        'descriptions.csv 扩展目标重放不幂等',
    )

    restored_raw, reverted = reverse_descriptions_batch(patched_raw, stock_raw, SPECS)
    require(
        len(reverted) == len(SPECS) and restored_raw == base_raw,
        '逆向替换无法逐字节还原基底 descriptions.csv',
    )

    patched_bytes = patched_raw.encode('utf-8', errors='strict')
    added_entries = [
        ['csv', DESCRIPTIONS, spec.target_key_str, 'verified_write'] for spec in SPECS
    ]
    new_receipts = receipt_set | set(TARGET_KEYS)
    patched_table = description_rows(patched_raw)
    verify_descriptions_receipts(stock_raw, patched_raw, new_receipts)

    base_overlay = base / 'overlay'
    base_files = _files_in(base_overlay)

    with tempfile.TemporaryDirectory(
        prefix='.rc9-desc-ext-', dir=output.parent
    ) as stage_tmp:
        stage = Path(stage_tmp) / 'out'
        candidate = stage / 'candidate'
        cand_overlay = candidate / 'overlay'
        shutil.copytree(base_overlay, cand_overlay)
        (cand_overlay / DESCRIPTIONS).write_bytes(patched_bytes)

        after_files = _files_in(cand_overlay)
        changed_files = {
            rel
            for rel in base_files
            if base_files[rel].read_bytes() != after_files[rel].read_bytes()
        }
        require(
            base_files.keys() == after_files.keys() and changed_files == {DESCRIPTIONS},
            f'隔离覆盖层仅允许修改 {DESCRIPTIONS}，实际改动：{sorted(changed_files)}',
        )

        shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
        (candidate / 'result.json').write_text(
            json.dumps(added_entries, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        (candidate / 'verified-mapped.json').write_text(
            json.dumps([*old_ledger, *added_entries], ensure_ascii=False, indent=2)
            + '\n',
            encoding='utf-8',
        )

        if inventory is not None and closures is not None and base_res is not None:
            verify_overlay(
                inventory,
                stock_table,
                patched_table,
                new_receipts,
                stock_raw=stock_raw,
                overlay_raw=patched_raw,
            )
            after_res = reconcile(
                inventory, new_receipts, relocated, closures, extended_map
            )
            require(
                Counter(r.status for r in base_res.values())
                == Counter(r.status for r in after_res.values()),
                '增补扩展目标回执不得改变旧键处置总数（禁止双计旧键）',
            )
            changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
            require(
                len(changed_keys) == len(SOURCE_KEYS)
                and set(changed_keys) == set(SOURCE_KEYS),
                f'对账结果仅允许更新 2 个源键，实际变化：{changed_keys}',
            )
            for source_key in SOURCE_KEYS:
                res = after_res[source_key]
                require(
                    res.status == 'verified_write'
                    and res.target == source_key
                    and res.additional_targets == DESCRIPTION_EXTENDED[source_key],
                    f'源键 {source_key[2]} 对账结构异常：{res}',
                )

        stage.rename(output)
    return output / 'candidate'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--inventory', type=Path, required=True)
    args = parser.parse_args()
    try:
        candidate = replay(
            args.base, args.stock, args.output, inventory_path=args.inventory
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()

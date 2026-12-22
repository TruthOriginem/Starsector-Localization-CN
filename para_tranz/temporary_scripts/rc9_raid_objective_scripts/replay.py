"""Reversible, idempotent replay for the 14 approved AddRaidObjective/mixed scripts."""

from __future__ import annotations

import argparse
import base64
import csv
import json
import shutil
import tempfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
    known_closures,
    read_inventory,
    reconcile,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import (
    APPROVED_INDICES,
    Key,
    RaidObjectiveManifest,
    load_manifest,
    require,
    stage0_retranslation_entries,
    verify_audit_overlay,
    verify_legacy_sources,
    verify_overlay,
)

REPO = Path(__file__).resolve().parents[3]


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def resolve_stock_rules(stock_path: Path) -> Path:
    """Resolve either starsector-core dir or direct rules.csv path."""
    resolved = stock_path.resolve()
    if resolved.is_dir():
        resolved = resolved / RULES
    require(resolved.is_file(), f'找不到 RC9 原版 {RULES}：{resolved}')
    return resolved


def write_probe_tsv(path: Path, manifest: RaidObjectiveManifest) -> None:
    """Serialize all 19 entries (14 approved + 5 held) as base64 TSV for Java probe."""
    rows: list[str] = []
    for entry in manifest.all_entries:
        status = 'approved' if entry.approved else 'held'
        story = entry.story_option
        cols = (
            status,
            entry.hold_kind,
            str(entry.index),
            entry.rule_id,
            entry.subcat,
            entry.trigger,
            entry.raid_objective.icon,
            entry.raid_objective.danger,
            entry.raid_objective.xp,
            entry.raid_objective.trigger,
            ''
            if entry.raid_objective.show_in_custom_only is None
            else str(entry.raid_objective.show_in_custom_only).lower(),
            entry.raid_objective.source_label,
            entry.raid_objective.translation_label,
            ','.join(entry.raid_objective.variables),
            '' if story is None else story.option_id,
            '' if story is None else str(story.num_points),
            '' if story is None else story.bonus_xp_id,
            '' if story is None else story.sound_id,
            '' if story is None else story.source_log_text,
            '' if story is None else story.translation_log_text,
            '' if story is None else ','.join(story.variables),
        )
        rows.append('\t'.join(_b64(col) for col in cols))
    path.write_text('\n'.join(rows) + '\n', encoding='utf-8')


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
    extended_map: Mapping[Key, tuple[Key, ...]] | None = None,
    manifest: RaidObjectiveManifest | None = None,
    check_dispatch: bool = True,
) -> Path:
    """Replay the 14 approved AddRaidObjective script writes onto base in fresh TEMP."""
    base = base.resolve()
    stock_rules = resolve_stock_rules(stock_path)
    output = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    require(
        not output.is_relative_to(base)
        and not base.is_relative_to(output)
        and not output.is_relative_to(REPO)
        and not stock_rules.is_relative_to(output),
        '输出不能与仓库、基底或原版目录重叠',
    )
    base_rules_path = base / 'overlay' / RULES
    require(base_rules_path.is_file(), f'基底缺少 {RULES}')

    mf = manifest or load_manifest()
    approvals = [item.to_approval() for item in mf.approved]
    expected_count = len(APPROVED_INDICES)

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    require(
        len(old_keys) == len(set(old_keys)),
        '基底 verified-mapped.json 存在重复回执',
    )
    receipt_set = set(old_keys)
    require(not (receipt_set & mf.approved_keys), '基底已包含本次待写核准回执')
    require(not (receipt_set & mf.held_keys), '基底不得包含留审项回执')

    orig_file = (original_path or (REPO / 'original' / RULES)).resolve()
    loc_file = (localization_path or (REPO / 'localization' / RULES)).resolve()
    stock_raw = read_rules_file(stock_rules)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(orig_file)
    loc_raw = read_rules_file(loc_file)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    verify_legacy_sources(
        orig_table,
        loc_table,
        stock_table,
        manifest=mf,
        check_dispatch=check_dispatch,
    )
    verify_overlay(stock_table, base_table, receipt_set, manifest=mf)
    stage0_records = stage0_retranslation_entries(stock_table)

    relocated = RELOCATED if relocated_map is None else relocated_map
    extended = EXTENDED if extended_map is None else extended_map
    if inventory_path is not None:
        inventory = read_inventory(inventory_path.resolve())
        closures = known_closures() if closures_map is None else closures_map
        verify_audit_overlay(
            inventory, stock_table, base_table, receipt_set, manifest=mf
        )
        base_res = reconcile(inventory, receipt_set, relocated, closures, extended)
    else:
        inventory = None
        closures = None
        base_res = None

    patched_raw, edits, already = apply_batch(
        base_raw, stock_raw, approvals, column='script'
    )
    require(
        len(edits) == expected_count and not already,
        f'基底并非 {expected_count} 项全部待写',
    )

    again_raw, edits2, already2 = apply_batch(
        patched_raw, stock_raw, approvals, column='script'
    )
    require(
        again_raw == patched_raw and not edits2 and len(already2) == expected_count,
        'AddRaidObjective 脚本重放不幂等',
    )

    reverse_approvals = [
        Approval(a.key, a.rule_id, a.translation, a.source) for a in approvals
    ]
    restored_raw, rev_edits, rev_already = apply_batch(
        patched_raw, patched_raw, reverse_approvals, column='script'
    )
    require(
        restored_raw == base_raw
        and len(rev_edits) == expected_count
        and not rev_already,
        '逆向替换无法逐字节还原基底 rules.csv',
    )

    patched_table = rule_rows(patched_raw)
    require(list(base_table) == list(patched_table), '补丁前后规则顺序或集合发生变化')
    approved_rids = {a.rule_id for a in approvals}
    for rid, b_row in base_table.items():
        p_row = patched_table[rid]
        for field, b_val in b_row.items():
            if rid in approved_rids and field == 'script':
                continue
            require(p_row[field] == b_val, f'{rid}.{field}：非目标字段发生意外改动')

    patched_bytes = patched_raw.encode('utf-8', errors='surrogateescape')
    added_entries = [['csv', RULES, a.key, 'verified_write'] for a in approvals]
    new_receipts = receipt_set | mf.approved_keys
    verify_overlay(stock_table, patched_table, new_receipts, manifest=mf)

    base_overlay = base / 'overlay'
    base_files = _files_in(base_overlay)

    with tempfile.TemporaryDirectory(
        prefix='.rc9-raid-objective-', dir=output.parent
    ) as stage_tmp:
        stage = Path(stage_tmp) / 'out'
        candidate = stage / 'candidate'
        cand_overlay = candidate / 'overlay'
        shutil.copytree(base_overlay, cand_overlay)
        (cand_overlay / RULES).write_bytes(patched_bytes)

        after_files = _files_in(cand_overlay)
        changed_files = {
            rel
            for rel in base_files
            if base_files[rel].read_bytes() != after_files[rel].read_bytes()
        }
        require(
            base_files.keys() == after_files.keys() and changed_files == {RULES},
            f'隔离覆盖层仅允许修改 {RULES}，实际改动：{sorted(changed_files)}',
        )

        if (base / 'changes.json').is_file():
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
        write_probe_tsv(candidate / 'raid-objective-scripts.b64.tsv', mf)
        (candidate / 'stage0-retranslation.json').write_text(
            json.dumps(stage0_records, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        (candidate / 'control-misbound-or-unreachable.json').write_text(
            json.dumps(
                list(mf.control_misbound_or_unreachable),
                ensure_ascii=False,
                indent=2,
            )
            + '\n',
            encoding='utf-8',
        )

        if inventory is not None and closures is not None and base_res is not None:
            verify_audit_overlay(
                inventory, stock_table, patched_table, new_receipts, manifest=mf
            )
            after_res = reconcile(
                inventory, new_receipts, relocated, closures, extended
            )
            base_counts = Counter(r.status for r in base_res.values())
            after_counts = Counter(r.status for r in after_res.values())
            require(
                base_counts['pending'] - after_counts['pending'] == expected_count
                and after_counts['verified_write'] - base_counts['verified_write']
                == expected_count,
                f'对账迁移计数不符：{base_counts} -> {after_counts}',
            )
            changed_keys = {k for k in inventory if base_res[k] != after_res[k]}
            require(
                changed_keys == mf.approved_keys,
                f'对账变化键集合与 {expected_count} 项核准不符：{sorted(changed_keys)}',
            )
            for h_key in mf.held_keys:
                require(
                    after_res[h_key].status == 'pending',
                    f'留审键 {h_key[2]} 必须保持 pending',
                )

        stage.rename(output)
    return output / 'candidate'


def _default_inventory_from_pointer() -> Path | None:
    use_ptr = (
        Path(tempfile.gettempdir()).resolve() / 'starsector-rc9-current-use-audit.txt'
    )
    if not use_ptr.is_file():
        return None
    use_root = Path(use_ptr.read_text(encoding='utf-8').strip())
    inv = use_root / 'data-inventory-checked' / 'data-audit.json'
    return inv if inv.is_file() else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--inventory', type=Path, default=None)
    args = parser.parse_args()
    inv_path = (
        args.inventory
        if args.inventory is not None
        else _default_inventory_from_pointer()
    )
    try:
        candidate = replay(args.base, args.stock, args.output, inventory_path=inv_path)
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()

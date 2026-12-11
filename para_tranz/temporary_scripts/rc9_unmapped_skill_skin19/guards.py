"""Guards for live anchors, non-overlap with 17,847, semantic diff, and ledger."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import normalize
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.manifest import (
    DMOD2_SKIN_RELS,
    SKIN_SIBLING_MAPPED_FIELDS,
    TARGETS,
    VENTURE_P_EXPECTED_REMOVED_ENGINE_SLOTS,
    VENTURE_P_EXPECTED_REMOVED_WEAPON_SLOTS,
    VENTURE_P_REL,
    SkillSkinTarget,
    approved_targets,
    held_targets,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.patcher import (
    parse_alexson_strict,
)
from para_tranz.temporary_scripts.rule_firstpass_rc9 import anchors

CANONICAL_LEDGER_COUNT = 17847
EXPECTED_JAR_DISPOSITION_COUNT = 12518


@dataclass(frozen=True)
class LiveAnchors:
    data_dir: Path
    audit_dir: Path
    use_dir: Path
    formal_dir: Path
    formal_reviewed: Path
    stock_core: Path
    stock_java: Path


def resolve_live_anchors(temp_root: Path | None = None) -> LiveAnchors:
    """Resolve current read-only DATA/AUDIT/USE/FORMAL/STOCK anchors from TEMP."""
    root = (temp_root or Path(os.environ['TEMP'])).resolve(strict=True)
    ptr_dir = (root / 'starsector-rc9-remaining-data-f531f795').resolve(strict=True)
    use_ptr = (root / 'starsector-rc9-current-use-audit.txt').resolve(strict=True)
    data_dir, audit_dir, use_dir, formal_reviewed = anchors(ptr_dir, use_ptr)
    formal_dir = formal_reviewed.parent
    changes = json.loads((data_dir / 'changes.json').read_text(encoding='utf-8'))
    stock_path = Path(changes['stock']).resolve(strict=True)
    stock_core = stock_path.parents[2]
    stock_java = (stock_core.parent / 'jre/bin/java.exe').resolve(strict=True)
    return LiveAnchors(
        data_dir=data_dir,
        audit_dir=audit_dir,
        use_dir=use_dir,
        formal_dir=formal_dir,
        formal_reviewed=formal_reviewed,
        stock_core=stock_core,
        stock_java=stock_java,
    )


def _walk_leaves(
    obj: Any, segs: tuple[str | int, ...] = ()
) -> dict[tuple[Any, ...], Any]:
    out: dict[tuple[Any, ...], Any] = {}
    if isinstance(obj, dict):
        if not obj:
            out[segs] = {}
        for k, v in obj.items():
            out.update(_walk_leaves(v, (*segs, k)))
    elif isinstance(obj, list):
        if not obj:
            out[segs] = []
        for idx, item in enumerate(obj):
            out.update(_walk_leaves(item, (*segs, idx)))
    else:
        out[segs] = obj
    return out


def verify_not_in_main_ledgers(
    *,
    verified_mapped: list[list[Any]],
    mapped_dispositions: list[dict[str, Any]],
    jar_disposition_keys: set[str],
) -> dict[str, Any]:
    """Prove all 19 keys are absent from DATA 17,847 and Jar 12,518 ledgers."""
    if len(mapped_dispositions) != CANONICAL_LEDGER_COUNT:
        raise ValueError(
            f'AUDIT mapped-dispositions.json 条数异常：{len(mapped_dispositions)} '
            f'!= {CANONICAL_LEDGER_COUNT}'
        )
    if len(jar_disposition_keys) != EXPECTED_JAR_DISPOSITION_COUNT:
        raise ValueError(
            f'FORMAL jar-all-dispositions.tsv 键数异常：{len(jar_disposition_keys)} '
            f'!= {EXPECTED_JAR_DISPOSITION_COUNT}'
        )

    vm_keys = {(row[1], row[2]): row[3] for row in verified_mapped}
    md_keys = {(row['path'], row['key']): row for row in mapped_dispositions}

    target_paths = {t.rel_path for t in TARGETS}
    for target in TARGETS:
        pair = (target.rel_path, target.key)
        if pair in vm_keys:
            raise ValueError(f'目标键意外存在于 verified-mapped.json：{pair}')
        if pair in md_keys:
            raise ValueError(f'目标键意外存在于 mapped-dispositions.json：{pair}')
        if target.key in jar_disposition_keys:
            raise ValueError(f'目标键意外存在于 jar-all-dispositions.tsv：{target.key}')

    # Confirm 12 .skill files have zero entries in 17,847; 5 .skin files have exact
    # 15 sibling entries (hullName/tech/descriptionPrefix x 5) as verified_write.
    expected_skin_siblings: set[tuple[str, str]] = set()
    for target in TARGETS:
        if target.kind == 'skin_designation':
            for field in SKIN_SIBLING_MAPPED_FIELDS:
                expected_skin_siblings.add(
                    (target.rel_path, f'{target.rel_path}$.{field}')
                )

    actual_hits_in_md = {pair for pair in md_keys if pair[0] in target_paths}
    if actual_hits_in_md != expected_skin_siblings:
        raise ValueError(
            '目标 17 个文件在 17,847 主台账中的覆盖键集合与预期不符：'
            f'{actual_hits_in_md ^ expected_skin_siblings}'
        )
    for pair in expected_skin_siblings:
        if vm_keys.get(pair) != 'verified_write':
            raise ValueError(f'同文件已映射皮肤字段 {pair} 未处于 verified_write')
        if md_keys[pair]['resolution']['status'] != 'verified_write':
            raise ValueError(f'同文件已映射皮肤字段 {pair} 审计状态异常')

    return {
        'canonical_ledger_count': len(mapped_dispositions),
        'verified_mapped_receipt_count': len(verified_mapped),
        'jar_disposition_count': len(jar_disposition_keys),
        'target_overlap_count': 0,
        'verified_skin_sibling_count': len(expected_skin_siblings),
    }


def verify_venture_p_and_rc9_structures(
    *,
    stock_root: Path,
    base_overlay_root: Path,
    loc_root: Path,
) -> None:
    """Confirm base overlay preserves RC9 structural updates and venture_p slots."""
    vp_stock = parse_alexson_strict(
        (stock_root / VENTURE_P_REL).read_text(encoding='utf-8'),
        f'stock/{VENTURE_P_REL}',
    )
    vp_base = parse_alexson_strict(
        (base_overlay_root / VENTURE_P_REL).read_text(encoding='utf-8'),
        f'base/{VENTURE_P_REL}',
    )
    vp_loc = parse_alexson_strict(
        (loc_root / VENTURE_P_REL).read_text(encoding='utf-8'),
        f'loc/{VENTURE_P_REL}',
    )

    if vp_stock.get('removeWeaponSlots') != VENTURE_P_EXPECTED_REMOVED_WEAPON_SLOTS:
        raise ValueError('RC9 stock venture_p.skin removeWeaponSlots 与预期不符')
    if vp_stock.get('removeEngineSlots') != VENTURE_P_EXPECTED_REMOVED_ENGINE_SLOTS:
        raise ValueError('RC9 stock venture_p.skin removeEngineSlots 与预期不符')
    if vp_base.get('removeWeaponSlots') != VENTURE_P_EXPECTED_REMOVED_WEAPON_SLOTS:
        raise ValueError('DATA/overlay venture_p.skin 丢失 removeWeaponSlots')
    if vp_base.get('removeEngineSlots') != VENTURE_P_EXPECTED_REMOVED_ENGINE_SLOTS:
        raise ValueError('DATA/overlay venture_p.skin 丢失 removeEngineSlots')
    # Confirm the historical RC8 loc deletion really exists so the guard is meaningful.
    if 'removeWeaponSlots' in vp_loc or 'removeEngineSlots' in vp_loc:
        raise ValueError('RC8 localization venture_p.skin 结构与历史审计记录不符')

    for rel in DMOD2_SKIN_RELS:
        stk = parse_alexson_strict(
            (stock_root / rel).read_text(encoding='utf-8'), f'stock/{rel}'
        )
        base = parse_alexson_strict(
            (base_overlay_root / rel).read_text(encoding='utf-8'), f'base/{rel}'
        )
        if stk.get('parts/dmod') != 2 or base.get('parts/dmod') != 2:
            raise ValueError(f'{rel}: 丢失 RC9 parts/dmod:2')

    cg_stk = parse_alexson_strict(
        (stock_root / 'data/characters/skills/carrier_group.skill').read_text(
            encoding='utf-8'
        ),
        'stock/carrier_group.skill',
    )
    scripts = [
        eff.get('script')
        for grp in cg_stk.get('effectGroups', [])
        for eff in grp.get('effects', [])
    ]
    if 'com.fs.starfarer.api.impl.campaign.skills.CarrierGroup$Level2' not in scripts:
        raise ValueError('RC9 stock carrier_group.skill 缺少 CarrierGroup$Level2')


def verify_semantic_and_nontarget_diff(
    *,
    rel_path: str,
    base_text: str,
    candidate_text: str,
    stock_text: str,
    targets: list[SkillSkinTarget],
) -> dict[str, Any]:
    """Verify ONLY approved fields changed and non-target semantics/comments hold."""
    base_dict = parse_alexson_strict(base_text, f'base/{rel_path}')
    cand_dict = parse_alexson_strict(candidate_text, f'candidate/{rel_path}')
    stock_dict = parse_alexson_strict(stock_text, f'stock/{rel_path}')

    base_leaves = _walk_leaves(base_dict)
    cand_leaves = _walk_leaves(cand_dict)
    stock_leaves = _walk_leaves(stock_dict)

    if set(base_leaves) != set(cand_leaves):
        raise ValueError(f'{rel_path}: 候选与基线键路径集合发生变化')
    if set(stock_leaves) != set(cand_leaves):
        raise ValueError(f'{rel_path}: 候选与 RC9 stock 键路径集合不一致')

    allowed_segs = {(t.field_name,) for t in targets}
    changed_segs: set[tuple[Any, ...]] = set()
    for segs, base_val in base_leaves.items():
        cand_val = cand_leaves[segs]
        if base_val != cand_val:
            if segs not in allowed_segs:
                raise ValueError(
                    f'{rel_path}: 非目标字段发生变化 {segs}: {base_val!r} -> {cand_val!r}'  # noqa: E501
                )
            changed_segs.add(segs)

    if changed_segs != allowed_segs:
        raise ValueError(
            f'{rel_path}: 实际变更字段 {changed_segs} != 预期 {allowed_segs}'
        )

    # For skins, also verify non-translatable structural fields equal RC9 stock.
    if rel_path.endswith('.skin'):
        preserved_mapped = {(f,) for f in SKIN_SIBLING_MAPPED_FIELDS}
        for segs, stk_val in stock_leaves.items():
            if segs in allowed_segs or segs in preserved_mapped:
                continue
            if cand_leaves[segs] != stk_val:
                raise ValueError(
                    f'{rel_path}: 非译文结构字段偏离 RC9 stock {segs}: '
                    f'{cand_leaves[segs]!r} != {stk_val!r}'
                )

    # Comment-line preservation check.
    base_comments = [line for line in normalize(base_text).split('\n') if '#' in line]
    cand_comments = [
        line for line in normalize(candidate_text).split('\n') if '#' in line
    ]
    if base_comments != cand_comments:
        raise ValueError(f'{rel_path}: 注释行发生变化')

    return {
        'rel_path': rel_path,
        'changed_fields': sorted(s[0] for s in changed_segs),
        'comment_line_count': len(cand_comments),
    }


def build_independent_ledger(
    *,
    write_records_by_key: dict[str, dict[str, Any]],
    main_ledger_check: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Build standalone unmapped-skill-skin19 dispositions and summary."""
    entries: list[dict[str, Any]] = []
    for target in TARGETS:
        if target.disposition == 'approved_write':
            if target.key not in write_records_by_key:
                raise ValueError(f'批准条目缺少试写回执：{target.key}')
            w = write_records_by_key[target.key]
            entries.append(
                {
                    'key': target.key,
                    'kind': target.kind,
                    'rel_path': target.rel_path,
                    'json_path': target.json_path,
                    'rc8_original': target.rc8_original,
                    'rc8_localization': target.rc8_localization,
                    'rc9_stock': target.rc9_stock,
                    'disposition': 'approved_isolated_write',
                    'candidate_value': w['after'],
                    'main_ledger_17847': False,
                    'rationale': target.rationale,
                    'consumer_note': target.consumer_note,
                }
            )
        else:
            if target.key in write_records_by_key:
                raise ValueError(f'留审条目不应存在试写回执：{target.key}')
            entries.append(
                {
                    'key': target.key,
                    'kind': target.kind,
                    'rel_path': target.rel_path,
                    'json_path': target.json_path,
                    'rc8_original': target.rc8_original,
                    'rc8_localization': target.rc8_localization,
                    'rc9_stock': target.rc9_stock,
                    'disposition': 'held_for_review',
                    'candidate_value': target.rc9_stock,
                    'main_ledger_17847': False,
                    'rationale': target.rationale,
                    'consumer_note': target.consumer_note,
                }
            )

    summary = {
        'scope': 'dbf3620c_p1_skill_skin_19',
        'total': len(TARGETS),
        'approved_isolated_write': len(approved_targets()),
        'approved_skill_scope': sum(
            1 for t in approved_targets() if t.kind == 'skill_scope'
        ),
        'approved_skin_designation': sum(
            1 for t in approved_targets() if t.kind == 'skin_designation'
        ),
        'held_for_review': len(held_targets()),
        'held_keys': [t.key for t in held_targets()],
        'main_ledger_receipts_added': 0,
        'main_ledger_check': main_ledger_check,
    }
    return summary, entries


def write_independent_ledger(
    output_dir: Path, summary: dict[str, Any], entries: list[dict[str, Any]]
) -> None:
    """Persist standalone unmapped ledger files inside ``output_dir`` only."""
    (output_dir / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (output_dir / 'unmapped-skill-skin19-dispositions.json').write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    cols = [
        'key',
        'kind',
        'rel_path',
        'json_path',
        'disposition',
        'rc8_original',
        'rc8_localization',
        'rc9_stock',
        'candidate_value',
        'main_ledger_17847',
        'consumer_note',
        'rationale',
    ]
    with (output_dir / 'unmapped-skill-skin19-dispositions.tsv').open(
        'w', encoding='utf-8', newline='\n'
    ) as f:
        writer = csv.DictWriter(f, fieldnames=cols, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        for row in entries:
            writer.writerow({k: row[k] for k in cols})


def file_sha256_map(paths: list[Path]) -> dict[Path, bytes]:
    return {p: hashlib.sha256(p.read_bytes()).digest() for p in paths}

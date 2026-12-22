"""Exact-scope Alexson splice, reverse-diff, and semantic guards for tooltips8."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from para_tranz.temporary_scripts.migrate_data_batch import (
    Site,
    json_sites,
    normalize,
    splice,
)
from para_tranz.utils.mapping import JsonMapItem

from .manifest import (
    EXPECTED_MAPPED_TOOLTIPS_COUNT,
    EXPECTED_MAPPING_PATHS,
    HOLD_ITEMS,
    ITEMS,
    ITEMS_BY_FULL_KEY,
    TARGET_PATH,
    WRITE_ITEMS,
    require,
)

TWO_LEVEL_MAP_ITEM = JsonMapItem('json', TARGET_PATH, ['$.*.*'])
THREE_LEVEL_MAP_ITEM = JsonMapItem('json', TARGET_PATH, list(EXPECTED_MAPPING_PATHS))
MARKUP_PATTERN = re.compile(r'%[A-Za-z0-9.+-]*|\$[A-Za-z_][A-Za-z0-9_]*|[{}[\]<>]')


@dataclass(frozen=True)
class MaterializeResult:
    output_text: str
    written_keys: tuple[str, ...]
    held_keys: tuple[str, ...]
    edit_count: int


def collect_two_level_sites(text: str) -> dict[str, Site]:
    sites = json_sites(text, TARGET_PATH, TWO_LEVEL_MAP_ITEM)
    require(
        set(sites) == set(ITEMS_BY_FULL_KEY),
        f'两层字符串键集合不符：expected={sorted(ITEMS_BY_FULL_KEY)}, '
        f'actual={sorted(sites)}',
    )
    return sites


def collect_three_level_sites(text: str) -> dict[str, Site]:
    sites = json_sites(text, TARGET_PATH, THREE_LEVEL_MAP_ITEM)
    require(
        len(sites) == EXPECTED_MAPPED_TOOLTIPS_COUNT,
        f'三层映射字符串数异常：{len(sites)} != {EXPECTED_MAPPED_TOOLTIPS_COUNT}',
    )
    return sites


def _mask_sites(text: str, sites: list[Site]) -> str:
    return splice(text, [(site, '""') for site in sites])


def _has_forbidden_markup(value: str) -> list[str]:
    return MARKUP_PATTERN.findall(value)


def verify_source_and_baseline(
    rc8_orig_text: str,
    rc8_loc_text: str,
    rc9_stock_text: str,
    data_overlay_text: str,
) -> tuple[dict[str, Site], dict[str, Site], dict[str, Site], dict[str, Site]]:
    """Validate RC8 orig/loc, RC9 stock, and DATA overlay tooltips.json invariants."""
    rc8_orig_2 = collect_two_level_sites(rc8_orig_text)
    rc8_loc_2 = collect_two_level_sites(rc8_loc_text)
    rc9_2 = collect_two_level_sites(rc9_stock_text)
    data_2 = collect_two_level_sites(data_overlay_text)

    rc8_orig_3 = collect_three_level_sites(rc8_orig_text)
    rc9_3 = collect_three_level_sites(rc9_stock_text)
    data_3 = collect_three_level_sites(data_overlay_text)

    require(set(rc8_orig_3) == set(rc9_3) == set(data_3), '三层键集合在各端不一致')
    changed_3 = sorted(
        key for key in rc9_3 if rc8_orig_3[key].value != rc9_3[key].value
    )
    require(
        changed_3
        == [
            'data/strings/tooltips.json$.fleetScreen.tooltipBuy.body',
            'data/strings/tooltips.json$.fleetScreen.tooltipSell.body',
        ],
        f'RC8->RC9 三层变更键超出预期：{changed_3}',
    )
    require(
        '%s' in data_3['data/strings/tooltips.json$.fleetScreen.tooltipBuy.body'].value
        and '%s'
        in data_3['data/strings/tooltips.json$.fleetScreen.tooltipSell.body'].value,
        'DATA overlay 的 tooltipBuy/tooltipSell 未含 RC9 %s 占位符',
    )

    # Compare non-leaf structure, comments and separators outside string literals.
    stock_all = [*rc9_2.values(), *rc9_3.values()]
    data_all = [*data_2.values(), *data_3.values()]
    require(
        normalize(_mask_sites(rc9_stock_text, stock_all))
        == normalize(_mask_sites(data_overlay_text, data_all)),
        'DATA overlay 与 RC9 stock 在非目标结构/注释/空白上存在偏差',
    )

    for item in ITEMS:
        k = item.full_key
        require(
            rc8_orig_2[k].value == item.rc8_source,
            f'{k}: RC8 原文不符',
        )
        require(
            rc8_loc_2[k].value == item.rc8_translation,
            f'{k}: RC8 旧译不符',
        )
        require(
            rc9_2[k].value == item.rc9_source,
            f'{k}: RC9 原文不符',
        )
        require(
            not _has_forbidden_markup(item.rc9_source),
            f'{k}: RC9 原文意外含标记/变量',
        )
        require(
            not _has_forbidden_markup(item.overlay_target_value),
            f'{k}: 目标写入值含意外标记/变量',
        )

    # Semantic & term invariants on the 5 safe writes
    require(
        '星币' in rc8_loc_2[f'{TARGET_PATH}$.logistics.credits'].value,
        '$.logistics.credits 缺少「星币」术语',
    )
    require(
        '船员' in rc8_loc_2[f'{TARGET_PATH}$.logistics.crew'].value,
        '$.logistics.crew 缺少「船员」术语',
    )
    require(
        '陆战队员' in rc8_loc_2[f'{TARGET_PATH}$.logistics.marines'].value,
        '$.logistics.marines 缺少「陆战队员」术语',
    )
    normal_zh = rc8_loc_2[f'{TARGET_PATH}$.misc.jumpPointNormal'].value
    require(
        '超空间' in normal_zh and '正常空间' in normal_zh,
        '$.misc.jumpPointNormal 缺少空间术语',
    )
    star_zh = rc8_loc_2[f'{TARGET_PATH}$.misc.jumpPointStar'].value
    require(
        '离开超空间' in star_zh,
        '$.misc.jumpPointStar 缺少「离开超空间」语义',
    )

    # Confirm the two semantic defects on held items still hold as documented
    gas_zh = rc8_loc_2[f'{TARGET_PATH}$.misc.jumpPointGasGiant'].value
    require(
        '跳跃至超空间' in gas_zh and '气态' not in gas_zh,
        '$.misc.jumpPointGasGiant 留审前提变化',
    )
    combat_zh = rc8_loc_2[f'{TARGET_PATH}$.warroom.combatTime'].value
    require('倒计时' in combat_zh, '$.warroom.combatTime 留审前提变化')

    return rc8_orig_2, rc8_loc_2, rc9_2, data_2


def materialize_tooltips8(
    base_text: str,
    rc8_loc_text: str,
    rc9_stock_text: str,
) -> MaterializeResult:
    """Apply only the 5 safe two-level writes onto base_text with full guards."""
    base_2 = collect_two_level_sites(base_text)
    base_3 = collect_three_level_sites(base_text)
    loc_2 = collect_two_level_sites(rc8_loc_text)
    stock_2 = collect_two_level_sites(rc9_stock_text)

    for item in HOLD_ITEMS:
        k = item.full_key
        require(
            base_2[k].value == stock_2[k].value == item.rc9_source,
            f'{k}: 留审项在输入基底中偏离 RC9 原文',
        )

    edits: list[tuple[Site, str]] = []
    written_keys: list[str] = []
    reverse_expected: dict[str, str] = {}
    for item in WRITE_ITEMS:
        k = item.full_key
        require(
            loc_2[k].value == item.rc8_translation,
            f'{k}: RC8 译文供体与清单一不致',
        )
        require(
            stock_2[k].value == item.rc9_source,
            f'{k}: RC9 原文与清单不一致',
        )
        site = base_2[k]
        if site.value == item.overlay_target_value:
            continue
        require(
            site.value == item.rc9_source,
            f'{k}: 基底字段既非 RC9 原文亦非目标译文：{site.value!r}',
        )
        replacement_literal = json.dumps(item.overlay_target_value, ensure_ascii=False)
        edits.append((site, replacement_literal))
        written_keys.append(k)
        reverse_expected[k] = json.dumps(item.rc9_source, ensure_ascii=False)

    if not edits:
        return MaterializeResult(
            output_text=base_text,
            written_keys=(),
            held_keys=tuple(item.full_key for item in HOLD_ITEMS),
            edit_count=0,
        )

    output_text = splice(base_text, edits)

    # Re-parse output strictly and verify exact preservation of everything else.
    out_2 = collect_two_level_sites(output_text)
    out_3 = collect_three_level_sites(output_text)
    for item in WRITE_ITEMS:
        require(
            out_2[item.full_key].value == item.overlay_target_value,
            f'{item.full_key}: 写入回读值不符',
        )
    for item in HOLD_ITEMS:
        require(
            out_2[item.full_key].value == item.rc9_source,
            f'{item.full_key}: 留审项被意外修改',
        )
    for key, site in base_3.items():
        require(
            out_3[key].value == site.value,
            f'{key}: 非目标三层映射字段发生变化',
        )

    # Non-target byte preservation check via masking the edited sites
    edited_base_sites = [site for site, _ in edits]
    edited_out_sites = [out_2[k] for k in written_keys]
    require(
        _mask_sites(base_text, edited_base_sites)
        == _mask_sites(output_text, edited_out_sites),
        '非目标字段、注释、换行或格式字节未完整保留',
    )

    # Reverse-diff check: restore RC9 stock literals on the edited sites
    reverse_edits = [(out_2[k], reverse_expected[k]) for k in written_keys]
    reverted = splice(output_text, reverse_edits)
    require(
        reverted == base_text,
        '逆向差分未逐字节还原至输入基底',
    )

    return MaterializeResult(
        output_text=output_text,
        written_keys=tuple(written_keys),
        held_keys=tuple(item.full_key for item in HOLD_ITEMS),
        edit_count=len(edits),
    )

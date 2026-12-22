"""Manifest and canonical-boundary checks for the 8 unmapped tooltips.json strings."""

from __future__ import annotations

import csv
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from para_tranz.json_loader.json_file import JsonFile
from para_tranz.utils.mapping import PARA_TRANZ_MAP, JsonMapItem

TARGET_PATH = 'data/strings/tooltips.json'
COHORT = 'scope_omission_mapped_file'
PRIORITY = 'P1'
EXPECTED_MAPPING_PATHS = ('$.*.*.title', '$.*.*.body')
EXPECTED_TWO_LEVEL_PATHS = (
    '$.logistics.credits',
    '$.logistics.crew',
    '$.logistics.marines',
    '$.misc.jumpPointNormal',
    '$.misc.jumpPointStar',
)
EXPECTED_MAPPED_TOOLTIPS_COUNT = 51
EXPECTED_AUDIT_TOTAL = 17847
EXPECTED_JAR_TOTAL = 12518

WRITE_STATUS = 'verified_write'
HOLD_STATUS = 'review_hold'


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class UnmappedTooltipItem:
    json_path: str
    group: str
    leaf: str
    rc8_source: str
    rc8_translation: str
    rc9_source: str
    disposition: str
    rc9_consumer: str
    hold_reason: str
    overlay_target_value: str
    recommended_candidate: str
    audit_notes: str

    @property
    def full_key(self) -> str:
        return f'{TARGET_PATH}{self.json_path}'


ITEMS: tuple[UnmappedTooltipItem, ...] = (
    UnmappedTooltipItem(
        json_path='$.logistics.credits',
        group='logistics',
        leaf='credits',
        rc8_source='Available credits.',
        rc8_translation='拥有的星币。',
        rc9_source='Available credits.',
        disposition=WRITE_STATUS,
        rc9_consumer=(
            'com.fs.starfarer.coreui.Stringnew -> '
            'StandardTooltipV2.createTextTooltip("logistics", "credits", 300.0f, null)'
            ' -> StarfarerStrings.new'
        ),
        hold_reason='',
        overlay_target_value='拥有的星币。',
        recommended_candidate='拥有的星币。',
        audit_notes=(
            '无占位符或高亮参数；title 为 null；货币名称「星币」与 '
            'commodities.csv 及 tooltips.json 既有词条一致。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.logistics.crew',
        group='logistics',
        leaf='crew',
        rc8_source=(
            'Number of crew in the fleet, and the number needed to meet the '
            'minimum requirements on all ships in the fleet.'
        ),
        rc8_translation='当前船员总数/最低船员需求。',
        rc9_source=(
            'Number of crew in the fleet, and the number needed to meet the '
            'minimum requirements on all ships in the fleet.'
        ),
        disposition=WRITE_STATUS,
        rc9_consumer=(
            'com.fs.starfarer.coreui.Stringnew -> '
            'StandardTooltipV2.createTextTooltip("logistics", "crew", 300.0f, null)'
            ' -> StarfarerStrings.new'
        ),
        hold_reason='',
        overlay_target_value='当前船员总数/最低船员需求。',
        recommended_candidate='当前船员总数/最低船员需求。',
        audit_notes=(
            '无占位符或高亮参数；title 为 null；邻近 HUD 数值 Stringnew$14 '
            '按 "<totalCrew> / <minCrew>" 展示，人员名称「船员」'
            '与 commodities.csv 一致。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.logistics.marines',
        group='logistics',
        leaf='marines',
        rc8_source='Number of marines in the fleet.',
        rc8_translation='当前陆战队员总数。',
        rc9_source='Number of marines in the fleet.',
        disposition=WRITE_STATUS,
        rc9_consumer=(
            'com.fs.starfarer.coreui.Stringnew -> '
            'StandardTooltipV2.createTextTooltip("logistics", "marines", 300.0f, null)'
            ' -> StarfarerStrings.new'
        ),
        hold_reason='',
        overlay_target_value='当前陆战队员总数。',
        recommended_candidate='当前陆战队员总数。',
        audit_notes=(
            '无占位符或高亮参数；title 为 null；兵种名称「陆战队员」与 '
            'commodities.csv 及 strings.json 一致。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.logistics.supplies',
        group='logistics',
        leaf='supplies',
        rc8_source='Available supplies and supply use per day.',
        rc8_translation='可用的补给以及每天使用的补给。',
        rc9_source='Available supplies and supply use per day.',
        disposition=HOLD_STATUS,
        rc9_consumer=(
            'none_in_rc9_jars (Stringnew 改用 LogisticsTooltipFactory.void -> '
            'LogisticsTooltipFactory$1)'
        ),
        hold_reason='no_rc9_consumer',
        overlay_target_value='Available supplies and supply use per day.',
        recommended_candidate='',
        audit_notes=(
            'RC9 四个 Jar 中无任何 StarfarerStrings/createTextTooltip("logistics", '
            '"supplies") 调用；舰队补给条悬停实际由 FORMAL #004488/#004489 '
            '（LogisticsTooltipFactory$1）负责，隔离层保持 RC9 原文。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.misc.jumpPointGasGiant',
        group='misc',
        leaf='jumpPointGasGiant',
        rc8_source=(
            'The gravity well of a gas giant is often deep enough to provide a '
            'one-way exit from hyperspace.'
        ),
        rc8_translation='巨行星的重力井往往足以维持一个跳跃至超空间的单向出口。',
        rc9_source=(
            'The gravity well of a gas giant is often deep enough to provide a '
            'one-way exit from hyperspace.'
        ),
        disposition=HOLD_STATUS,
        rc9_consumer=(
            'com.fs.starfarer.ui.impl.JumpPointTooltipFactory$1.createImpl '
            '(isGasGiantAnchor && !isStarAnchor) -> StarfarerStrings.new'
        ),
        hold_reason='semantic_defect_direction_reversed_and_term',
        overlay_target_value=(
            'The gravity well of a gas giant is often deep enough to provide a '
            'one-way exit from hyperspace.'
        ),
        recommended_candidate='',
        audit_notes=(
            'RC8 译文「跳跃至超空间」将原文 "exit from hyperspace"'
            '（离开超空间）方向写反，'
            '且「巨行星」漏译「气态」（全库一致称「气态巨行星」）；虽有真实消费且无占位符，'
            '安全留审保持 RC9 原文待译者/平台确认。Jar 侧 JumpPointTooltipFactory$1 '
            '(#004434..#004451) 与 MarketTooltipFactory$8 (#000579..#000595) 均非目标。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.misc.jumpPointNormal',
        group='misc',
        leaf='jumpPointNormal',
        rc8_source=(
            'Jump points can be used to transit between hyperspace and normal '
            'space. Some jump points also lead to other destinations.'
        ),
        rc8_translation='用于往返超空间与正常空间的通道。有些跳跃点可能会通往其他地方。',
        rc9_source=(
            'Jump points can be used to transit between hyperspace and normal '
            'space. Some jump points also lead to other destinations.'
        ),
        disposition=WRITE_STATUS,
        rc9_consumer=(
            'com.fs.starfarer.ui.impl.JumpPointTooltipFactory$1.createImpl '
            '(!isStarAnchor && !isGasGiantAnchor) -> StarfarerStrings.new'
        ),
        hold_reason='',
        overlay_target_value='用于往返超空间与正常空间的通道。有些跳跃点可能会通往其他地方。',
        recommended_candidate='用于往返超空间与正常空间的通道。有些跳跃点可能会通往其他地方。',
        audit_notes=(
            '无占位符或高亮参数；title 为 null（窗口标题由 JumpPoint.getName() 提供）；'
            '非虫洞时由 addPara(body, 10.0f) 消费；'
            '现行 Jar 跳跃点/市场 tooltip 非目标。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.misc.jumpPointStar',
        group='misc',
        leaf='jumpPointStar',
        rc8_source=(
            'The gravity well of a star is deep enough to provide a one-way exit '
            'from hyperspace. Using one is, however, extremely difficult and dangerous.'
        ),
        rc8_translation=(
            '恒星的重力足以维持离开超空间的一个单向出口，如果使用此出口将会带来一定的风险。'
        ),
        rc9_source=(
            'The gravity well of a star is deep enough to provide a one-way exit '
            'from hyperspace. Using one is, however, extremely difficult and dangerous.'
        ),
        disposition=WRITE_STATUS,
        rc9_consumer=(
            'com.fs.starfarer.ui.impl.JumpPointTooltipFactory$1.createImpl '
            '(isStarAnchor) -> StarfarerStrings.new'
        ),
        hold_reason='',
        overlay_target_value=(
            '恒星的重力足以维持离开超空间的一个单向出口，如果使用此出口将会带来一定的风险。'
        ),
        recommended_candidate=(
            '恒星的重力足以维持离开超空间的一个单向出口，如果使用此出口将会带来一定的风险。'
        ),
        audit_notes=(
            '无占位符或高亮参数；方向「离开超空间」准确；可后续润色「重力井」「极其困难且危险」，'
            '但不影响事实语义，允许最小安全写入。'
        ),
    ),
    UnmappedTooltipItem(
        json_path='$.warroom.combatTime',
        group='warroom',
        leaf='combatTime',
        rc8_source=(
            'Time elapsed with both fleets in contact with each other.\n\n'
            'The peak performance time of reinforcements is reduced by half of '
            'the combat time.'
        ),
        rc8_translation=(
            '双方舰队接触后倒计时开始。\n\n'
            '援军的峰值时间将被影响而降低一部分，数值相当于战斗持续时间的一半。'
        ),
        rc9_source=(
            'Time elapsed with both fleets in contact with each other.\n\n'
            'The peak performance time of reinforcements is reduced by half of '
            'the combat time.'
        ),
        disposition=HOLD_STATUS,
        rc9_consumer=(
            'none_in_rc9_jars (实际战斗界面 ui.impl.oO0O 直接拼接 "Combat time: " / '
            'FORMAL #004892)'
        ),
        hold_reason='no_rc9_consumer_and_semantic_defect',
        overlay_target_value=(
            'Time elapsed with both fleets in contact with each other.\n\n'
            'The peak performance time of reinforcements is reduced by half of '
            'the combat time.'
        ),
        recommended_candidate='',
        audit_notes=(
            'RC9 四个 Jar 无消费点；且 RC8 将 "Time elapsed"'
            '（已流逝战斗时间）误译为「倒计时」，'
            '隔离层保持 RC9 原文并记为人工留审。'
        ),
    ),
)

ITEMS_BY_JSON_PATH: dict[str, UnmappedTooltipItem] = {
    item.json_path: item for item in ITEMS
}
ITEMS_BY_FULL_KEY: dict[str, UnmappedTooltipItem] = {
    item.full_key: item for item in ITEMS
}
WRITE_ITEMS: tuple[UnmappedTooltipItem, ...] = tuple(
    item for item in ITEMS if item.disposition == WRITE_STATUS
)
HOLD_ITEMS: tuple[UnmappedTooltipItem, ...] = tuple(
    item for item in ITEMS if item.disposition == HOLD_STATUS
)


def verify_manifest_invariants() -> None:
    require(len(ITEMS) == 8, f'目标集合必须精确为 8 项，当前={len(ITEMS)}')
    require(len(ITEMS_BY_JSON_PATH) == 8, 'json_path 存在重复')
    require(len(ITEMS_BY_FULL_KEY) == 8, 'full_key 存在重复')
    require(len(WRITE_ITEMS) == 5, f'安全写入应为 5 项，当前={len(WRITE_ITEMS)}')
    require(len(HOLD_ITEMS) == 3, f'人工留审应为 3 项，当前={len(HOLD_ITEMS)}')
    for item in ITEMS:
        require(item.json_path.count('.') == 2, f'非两层路径：{item.json_path}')
        if item.disposition == WRITE_STATUS:
            require(not item.hold_reason, f'写入项不应含留审原因：{item.json_path}')
            require(
                item.overlay_target_value == item.rc8_translation,
                f'写入项值应来自已核定译文：{item.json_path}',
            )
        else:
            require(bool(item.hold_reason), f'留审项缺少留审原因：{item.json_path}')
            require(
                item.overlay_target_value == item.rc9_source,
                f'留审项必须保持 RC9 原文：{item.json_path}',
            )


def verify_mapping_excludes_eight() -> dict[str, Any]:
    """Check the unchanged 51-key baseline and the five explicit safe paths."""
    matches = [
        item
        for item in PARA_TRANZ_MAP
        if isinstance(item, JsonMapItem) and item.path == TARGET_PATH
    ]
    require(len(matches) == 1, f'tooltips.json 映射项应唯一，当前={len(matches)}')
    map_item = matches[0]
    require(
        tuple(map_item.text_paths) == EXPECTED_MAPPING_PATHS + EXPECTED_TWO_LEVEL_PATHS,
        f'tooltips.json 映射路径漂移：{map_item.text_paths!r}',
    )
    strings = JsonFile(TARGET_PATH, list(EXPECTED_MAPPING_PATHS)).get_strings()
    require(
        len(strings) == EXPECTED_MAPPED_TOOLTIPS_COUNT,
        f'JsonFile 读取 tooltips.json 条数异常：{len(strings)} '
        f'!= {EXPECTED_MAPPED_TOOLTIPS_COUNT}',
    )
    mapped_keys = {row.key for row in strings}
    overlap = sorted(mapped_keys & set(ITEMS_BY_FULL_KEY))
    require(not overlap, f'8 项两层键意外出现在现行映射输出中：{overlap}')
    all_strings = JsonFile(TARGET_PATH, list(map_item.text_paths)).get_strings()
    all_keys = [row.key for row in all_strings]
    require(len(all_keys) == 56 and len(set(all_keys)) == 56, '映射词条数或唯一性异常')
    require(
        set(all_keys) - mapped_keys == {x.full_key for x in WRITE_ITEMS},
        '新增白名单不符',
    )
    return {
        'text_paths': list(map_item.text_paths),
        'mapped_count': len(strings),
        'overlap_with_8': 0,
        'added_safe_paths': list(EXPECTED_TWO_LEVEL_PATHS),
        'held_paths_excluded': len(HOLD_ITEMS),
    }


def verify_canonical_no_duplicate(
    audit_dir: Path,
    data_dir: Path,
    formal_dir: Path,
) -> dict[str, Any]:
    """Read-only verification that none of the 8 keys appear in DATA/AUDIT/FORMAL."""
    mapped_path = audit_dir / 'mapped-dispositions.json'
    mapped_rows: Sequence[Mapping[str, Any]] = json.loads(
        mapped_path.read_text(encoding='utf-8')
    )
    require(
        len(mapped_rows) == EXPECTED_AUDIT_TOTAL,
        f'AUDIT 映射台账总数异常：{len(mapped_rows)} != {EXPECTED_AUDIT_TOTAL}',
    )
    audit_tooltips = [row for row in mapped_rows if row.get('path') == TARGET_PATH]
    require(
        len(audit_tooltips) == EXPECTED_MAPPED_TOOLTIPS_COUNT,
        f'AUDIT tooltips.json 条数异常：{len(audit_tooltips)} '
        f'!= {EXPECTED_MAPPED_TOOLTIPS_COUNT}',
    )
    audit_keys = {str(row.get('key', '')) for row in audit_tooltips}
    audit_overlap = sorted(audit_keys & set(ITEMS_BY_FULL_KEY))
    require(not audit_overlap, f'AUDIT 17847 与 8 项重叠：{audit_overlap}')

    summary_path = audit_dir / 'summary.json'
    audit_summary = json.loads(summary_path.read_text(encoding='utf-8'))
    expected_receipts = int(audit_summary['write_receipts'])
    require(
        int(audit_summary.get('total', -1)) == EXPECTED_AUDIT_TOTAL,
        f'AUDIT summary.json 总数异常：{audit_summary.get("total")} '
        f'!= {EXPECTED_AUDIT_TOTAL}',
    )

    verified_path = data_dir / 'verified-mapped.json'
    receipts: Sequence[Sequence[Any]] = json.loads(
        verified_path.read_text(encoding='utf-8')
    )
    require(
        len(receipts) == expected_receipts,
        f'DATA 物理回执数异常：{len(receipts)} != {expected_receipts}',
    )
    data_tooltips = [row for row in receipts if len(row) >= 3 and row[1] == TARGET_PATH]
    require(
        len(data_tooltips) == EXPECTED_MAPPED_TOOLTIPS_COUNT,
        f'DATA tooltips.json 回执数异常：{len(data_tooltips)} '
        f'!= {EXPECTED_MAPPED_TOOLTIPS_COUNT}',
    )
    data_keys = {str(row[2]) for row in data_tooltips}
    data_overlap = sorted(data_keys & set(ITEMS_BY_FULL_KEY))
    require(not data_overlap, f'DATA 物理回执与 8 项重叠：{data_overlap}')

    jar_tsv = formal_dir / 'jar-all-dispositions.tsv'
    with jar_tsv.open(encoding='utf-8', newline='') as fh:
        jar_rows = list(csv.DictReader(fh, delimiter='\t', strict=True))
    require(
        len(jar_rows) == EXPECTED_JAR_TOTAL,
        f'FORMAL Jar 台账数异常：{len(jar_rows)} != {EXPECTED_JAR_TOTAL}',
    )
    jar_keys = {row['old_key'] for row in jar_rows}
    jar_overlap = sorted(jar_keys & set(ITEMS_BY_FULL_KEY))
    require(not jar_overlap, f'FORMAL Jar 台账与 8 项重叠：{jar_overlap}')

    return {
        'audit_total': len(mapped_rows),
        'audit_tooltips': len(audit_tooltips),
        'data_receipts': len(receipts),
        'data_tooltips': len(data_tooltips),
        'formal_jar_total': len(jar_rows),
        'overlap_with_8': 0,
    }

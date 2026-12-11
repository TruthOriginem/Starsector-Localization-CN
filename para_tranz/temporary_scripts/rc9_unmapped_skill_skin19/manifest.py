"""Frozen adjudication manifest for the 19 P1 unmapped skill/skin keys."""

from __future__ import annotations

from dataclasses import dataclass

RECONCILIATION_COMMIT = 'dbf3620c'
SKILL_SCOPE_COUNT = 14
SKIN_DESIGNATION_COUNT = 5
TOTAL_TARGET_COUNT = SKILL_SCOPE_COUNT + SKIN_DESIGNATION_COUNT


@dataclass(frozen=True)
class SkillSkinTarget:
    """One P1 unmapped skill/skin target from the reconciliation TSV."""

    key: str
    kind: str  # 'skill_scope' | 'skin_designation'
    rel_path: str
    json_path: str
    field_name: str
    rc8_original: str
    rc8_localization: str
    rc9_stock: str
    expected_data_overlay: str | None
    disposition: str  # 'approved_write' | 'held'
    candidate_value: str | None
    rationale: str
    consumer_note: str


TARGETS: tuple[SkillSkinTarget, ...] = (
    SkillSkinTarget(
        key='data/characters/skills/automated_ships.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/automated_ships.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all automated ships',
        rc8_localization='所有自动化舰船',
        rc9_stock='all automated ships',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有自动化舰船',
        rationale=(
            'RC8/RC9 原文与 scope=CUSTOM 一致；术语“自动化舰船”与 '
            'AutomatedShips$Level0/Level2 一致，无占位符或脏标记。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/auxiliary_support.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/auxiliary_support.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all ships with Militarized Subsystems',
        rc8_localization='所有安装 军事化子系统 的舰船',
        rc9_stock='all ships with Militarized Subsystems',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有安装 军事化子系统 的舰船',
        rationale=(
            'RC8/RC9 原文与 scope=CUSTOM 一致；“军事化子系统”及前后空格与 '
            'hull_mods.csv 和 StandardTooltipV2.o00000 一致。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/best_of_the_best.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/best_of_the_best.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='fleet',
        rc8_localization='舰队',
        rc9_stock='fleet',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='舰队',
        rationale=(
            'RC8/RC9 原文与 scope=CUSTOM 一致；译文“舰队”与 '
            'StandardTooltipV2.o00000(FLEET) 一致。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/carrier_group.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/carrier_group.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all ships with fighter bays',
        rc8_localization='所有带飞行甲板的舰船',
        rc9_stock='all ships with fighter bays',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有带飞行甲板的舰船',
        rationale=(
            'RC8/RC9 scope/scopeStr 一致（保留 RC9 新增 effectGroups 中 '
            'CarrierGroup$Level2）；“飞行甲板”为既有船插与描述常用译名。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s 与 %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/carrier_group.skill$.scopeStr2',
        kind='skill_scope',
        rel_path='data/characters/skills/carrier_group.skill',
        json_path='$.scopeStr2',
        field_name='scopeStr2',
        rc8_original='grants increased effect to ships with officers, including flagship',  # noqa: E501
        rc8_localization='配备军官的舰船，包括座舰 (效果更佳)',
        rc9_stock='grants increased effect to ships with officers, including flagship',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='配备军官的舰船，包括座舰 (效果更佳)',
        rationale=(
            'RC8/RC9 scope2/scopeStr2 一致；配合 StandardTooltipV2$3 '
            '“影响： %s 与 %s”语句通顺，CarrierGroup.isOfficer 包含军官与玩家座舰。'
        ),
        consumer_note='SkillSpec.getScopeStr2 -> StandardTooltipV2$3: 影响： %s 与 %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/coordinated_maneuvers.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/coordinated_maneuvers.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all ships with officers, including flagship',
        rc8_localization='所有配备军官的舰船，包括旗舰',
        rc9_stock='all ships with officers, including flagship',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有配备军官的舰船，包括旗舰',
        rationale='RC8/RC9 原文与 scope=CUSTOM 一致；译文忠实无占位符或脏标记。',
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/fighter_uplink.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/fighter_uplink.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all fighters',
        rc8_localization='所有战机',
        rc9_stock='all fighters',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有战机',
        rationale=(
            'RC8/RC9 原文与 scope=CUSTOM 一致；译文“所有战机”与 '
            'StandardTooltipV2.o00000(ALL_FIGHTERS) 一致。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s 与 %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/fighter_uplink.skill$.scopeStr2',
        kind='skill_scope',
        rel_path='data/characters/skills/fighter_uplink.skill',
        json_path='$.scopeStr2',
        field_name='scopeStr2',
        rc8_original='grants increased effect to ships with officers, including flagship',  # noqa: E501
        rc8_localization='配备军官的舰船，包括座舰 (效果更佳)',
        rc9_stock='grants increased effect to ships with officers, including flagship',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='配备军官的舰船，包括座舰 (效果更佳)',
        rationale=(
            'RC8/RC9 scope2/scopeStr2 一致；配合 StandardTooltipV2$3 '
            '“影响： %s 与 %s”语句通顺，FighterUplink.isOfficer 包含军官与玩家座舰。'
        ),
        consumer_note='SkillSpec.getScopeStr2 -> StandardTooltipV2$3: 影响： %s 与 %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/flux_regulation.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/flux_regulation.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='ship loadouts',
        rc8_localization='舰船装配',
        rc9_stock='ship loadouts',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='舰船装配',
        rationale='RC8/RC9 原文与 scope=CUSTOM 一致；“舰船装配”准确无歧义。',
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/neural_link.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/neural_link.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='ships with the Neural Interface hullmod',
        rc8_localization='配备了 神经接口 船插的舰船',
        rc9_stock='ships with the Neural Interface hullmod',
        expected_data_overlay=None,
        disposition='held',
        candidate_value=None,
        rationale=(
            '人工留审：RC8 旧译使用口语简称“船插”（live DATA/overlay 与 ParaTranz '
            '输出均 0 命中），而既有数据与 Jar 技能文本统一使用“船体插件”或“插件”；'
            '不擅自本地改词，保持 RC9 原版待译审定夺。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3（保持 RC9 原文）',
    ),
    SkillSkinTarget(
        key='data/characters/skills/phase_corps.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/phase_corps.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all combat phase ships',
        rc8_localization='所有战斗相位舰船',
        rc9_stock='all combat phase ships',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有战斗相位舰船',
        rationale=(
            'RC8/RC9 原文与 scope=CUSTOM 一致；术语与 PhaseCorps$Level3 '
            '“战斗相位舰船”完全一致。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/special_modifications.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/special_modifications.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='ship loadouts',
        rc8_localization='舰船装配',
        rc9_stock='ship loadouts',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='舰船装配',
        rationale='RC8/RC9 原文与 scope=CUSTOM 一致；“舰船装配”准确无歧义。',
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/support_doctrine.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/support_doctrine.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all ships without officers',
        rc8_localization='所有未配备军官的舰船',
        rc9_stock='all ships without officers',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value='所有未配备军官的舰船',
        rationale='RC8/RC9 原文与 scope=CUSTOM 一致；译文忠实无占位符或脏标记。',
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/characters/skills/wolfpack_tactics.skill$.scopeStr',
        kind='skill_scope',
        rel_path='data/characters/skills/wolfpack_tactics.skill',
        json_path='$.scopeStr',
        field_name='scopeStr',
        rc8_original='all frigates and destroyers with officers, including flagship',
        rc8_localization=(
            '所有配备军官的护卫舰与驱逐舰，包括旗舰 (如果旗舰是护卫舰或驱逐舰)'
        ),
        rc9_stock='all frigates and destroyers with officers, including flagship',
        expected_data_overlay=None,
        disposition='approved_write',
        candidate_value=(
            '所有配备军官的护卫舰与驱逐舰，包括旗舰 (如果旗舰是护卫舰或驱逐舰)'
        ),
        rationale=(
            'RC8/RC9 原文与 scope=CUSTOM 一致；经 WolfpackTactics.isFrigateAndOfficer '
            '与 isDestroyerAndOfficer 字节码核对，仅护卫舰/驱逐舰旗舰受加成，补充括号说明'  # noqa: E501
            '符合机制且术语/格式规范。'
        ),
        consumer_note='SkillSpec.getScopeStr -> StandardTooltipV2$3: 影响： %s',
    ),
    SkillSkinTarget(
        key='data/hulls/skins/cerberus_luddic_path.skin$.hullDesignation',
        kind='skin_designation',
        rel_path='data/hulls/skins/cerberus_luddic_path.skin',
        json_path='$.hullDesignation',
        field_name='hullDesignation',
        rc8_original='Frigate',
        rc8_localization='护卫舰',
        rc9_stock='Frigate',
        expected_data_overlay='Frigate',
        disposition='approved_write',
        candidate_value='护卫舰',
        rationale=(
            'RC8/RC9 一致；与 ship_data.csv “护卫舰”一致；同文件已翻译 '
            'hullName/tech/descriptionPrefix 及 RC9 parts/dmod:2 均完整保留。'
        ),
        consumer_note='ShipHullSpecLoader.setDesignation -> CodexDataV2$15/Tooltip/Variant',  # noqa: E501
    ),
    SkillSkinTarget(
        key='data/hulls/skins/hound_luddic_path.skin$.hullDesignation',
        kind='skin_designation',
        rel_path='data/hulls/skins/hound_luddic_path.skin',
        json_path='$.hullDesignation',
        field_name='hullDesignation',
        rc8_original='Frigate',
        rc8_localization='护卫舰',
        rc9_stock='Frigate',
        expected_data_overlay='Frigate',
        disposition='approved_write',
        candidate_value='护卫舰',
        rationale=(
            'RC8/RC9 一致；与 ship_data.csv “护卫舰”一致；同文件已翻译 '
            'hullName/tech/descriptionPrefix 及 RC9 parts/dmod:2 均完整保留。'
        ),
        consumer_note='ShipHullSpecLoader.setDesignation -> CodexDataV2$15/Tooltip/Variant',  # noqa: E501
    ),
    SkillSkinTarget(
        key='data/hulls/skins/mudskipper2.skin$.hullDesignation',
        kind='skin_designation',
        rel_path='data/hulls/skins/mudskipper2.skin',
        json_path='$.hullDesignation',
        field_name='hullDesignation',
        rc8_original='Frigate',
        rc8_localization='护卫舰',
        rc9_stock='Frigate',
        expected_data_overlay='Frigate',
        disposition='approved_write',
        candidate_value='护卫舰',
        rationale=(
            'RC8/RC9 一致；与 ship_data.csv “护卫舰”一致；同文件已翻译 '
            'hullName/tech/descriptionPrefix 及槽位修改均完整保留。'
        ),
        consumer_note='ShipHullSpecLoader.setDesignation -> CodexDataV2$15/Tooltip/Variant',  # noqa: E501
    ),
    SkillSkinTarget(
        key='data/hulls/skins/venture_p.skin$.hullDesignation',
        kind='skin_designation',
        rel_path='data/hulls/skins/venture_p.skin',
        json_path='$.hullDesignation',
        field_name='hullDesignation',
        rc8_original='Cruiser',
        rc8_localization='巡洋舰',
        rc9_stock='Cruiser',
        expected_data_overlay='Cruiser',
        disposition='approved_write',
        candidate_value='巡洋舰',
        rationale=(
            'RC8/RC9 一致；与 ship_data.csv “巡洋舰”一致；基于 DATA/overlay 点改，'
            '严格保留 removeWeaponSlots:["WS 008"]、removeEngineSlots:[] 与原注释。'
        ),
        consumer_note='ShipHullSpecLoader.setDesignation -> CodexDataV2$15/Tooltip/Variant',  # noqa: E501
    ),
    SkillSkinTarget(
        key='data/hulls/skins/venture_pather.skin$.hullDesignation',
        kind='skin_designation',
        rel_path='data/hulls/skins/venture_pather.skin',
        json_path='$.hullDesignation',
        field_name='hullDesignation',
        rc8_original='Cruiser',
        rc8_localization='巡洋舰',
        rc9_stock='Cruiser',
        expected_data_overlay='Cruiser',
        disposition='approved_write',
        candidate_value='巡洋舰',
        rationale=(
            'RC8/RC9 一致；与 ship_data.csv “巡洋舰”一致；同文件已翻译 '
            'hullName/tech/descriptionPrefix 及武器/槽位配置均完整保留。'
        ),
        consumer_note='ShipHullSpecLoader.setDesignation -> CodexDataV2$15/Tooltip/Variant',  # noqa: E501
    ),
)

VENTURE_P_REL = 'data/hulls/skins/venture_p.skin'
VENTURE_P_EXPECTED_REMOVED_WEAPON_SLOTS = ['WS 008']
VENTURE_P_EXPECTED_REMOVED_ENGINE_SLOTS: list[int] = []

DMOD2_SKIN_RELS = (
    'data/hulls/skins/cerberus_luddic_path.skin',
    'data/hulls/skins/hound_luddic_path.skin',
)
SKIN_SIBLING_MAPPED_FIELDS = ('hullName', 'tech', 'descriptionPrefix')


def approved_targets() -> tuple[SkillSkinTarget, ...]:
    return tuple(t for t in TARGETS if t.disposition == 'approved_write')


def held_targets() -> tuple[SkillSkinTarget, ...]:
    return tuple(t for t in TARGETS if t.disposition == 'held')


def targets_by_file(*, only_approved: bool = False) -> dict[str, list[SkillSkinTarget]]:
    grouped: dict[str, list[SkillSkinTarget]] = {}
    for item in TARGETS:
        if only_approved and item.disposition != 'approved_write':
            continue
        grouped.setdefault(item.rel_path, []).append(item)
    return grouped

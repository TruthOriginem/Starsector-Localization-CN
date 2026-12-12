"""Frozen manifest classifying all 138 RC9 non-rule mapped new keys."""

from __future__ import annotations

from dataclasses import dataclass

COMMODITIES_PATH = 'data/campaign/commodities.csv'
HULLMODS_PATH = 'data/hullmods/hull_mods.csv'
WEAPONS_PATH = 'data/weapons/weapon_data.csv'
DESCRIPTIONS_PATH = 'data/strings/descriptions.csv'
CUSTOM_ENTITIES_PATH = 'data/config/custom_entities.json'
DEFAULT_RANKS_PATH = 'data/world/factions/default_ranks.json'
ACHILLES_FACTION_PATH = 'data/world/factions/diktat_achilles.faction'

COMMODITIES_OUTPUT = 'data/campaign/commodities.json'
HULLMODS_OUTPUT = 'data/hullmods/hull_mods.json'
WEAPONS_OUTPUT = 'data/weapons/weapon_data.json'
DESCRIPTIONS_OUTPUT = 'data/strings/descriptions.json'
CUSTOM_ENTITIES_OUTPUT = 'data/config/custom_entities.json'
DEFAULT_RANKS_OUTPUT = 'data/world/factions/default_ranks.json'
VARIANTS_OUTPUT = 'data/variants/variants_combined.json'

THREAT_SHIP_IDS = (
    'skirmish_unit',
    'overseer_unit',
    'assault_unit',
    'hive_unit',
    'standoff_unit',
    'fabricator_unit',
)
SHROUDED_SHIP_IDS = (
    'shrouded_vortex',
    'shrouded_tendril',
    'shrouded_eye',
    'shrouded_maelstrom',
    'shrouded_maw',
)
VOLTURN_VARIANT_IDS = (
    'planet_volturn_achilles',
    'planet_volturn_church',
    'planet_volturn_persean',
    'planet_volturn_indie',
)
PLANET_NEW_TEXT_PAIRS: dict[str, tuple[str, ...]] = {
    'planet_sindria_hector': ('text1', 'text3'),
    'planet_sindria_pl': ('text1', 'text3'),
    'planet_sindria_independent': ('text1', 'text3'),
    'planet_sindria_exploded': ('text1', 'text3'),
    'planet_cruor_league': ('text1', 'text3'),
    'planet_cruor_pirate': ('text1', 'text3'),
    'planet_cruor_deciv': ('text1', 'text3'),
    'planet_volturn_achilles': ('text3',),
    'planet_volturn_church': ('text3',),
    'planet_volturn_persean': ('text3',),
    'planet_volturn_indie': ('text3',),
    'planet_umbra_tt': ('text1', 'text3'),
    'planet_umbra_heg': ('text1', 'text3'),
    'planet_umbra_pl': ('text1', 'text3'),
    'planet_umbra_indie': ('text1', 'text3'),
    'planet_umbra_sd': ('text1', 'text3'),
    'planet_nortia_sd': ('text1', 'text3'),
    'planet_nortia_tt': ('text1', 'text3'),
    'planet_nortia_pirates': ('text1', 'text3'),
    'planet_nortia_heg': ('text1', 'text3'),
    'planet_nortia_pl': ('text1', 'text3'),
}
GALLERY_NEW_IDS = (
    'cruor',
    'distant_asteroid',
    'marines_space_op',
    'committee',
    'base_interior',
)
SD7S_CUSTOM_FIELDS: dict[str, tuple[str, ...]] = {
    'sd7s_perseus': ('text1', 'text2', 'text3'),
    'sd7s_hercules': ('text1', 'text2', 'text3'),
    'sd7s_jason': ('text1', 'text2'),
    'sd7s_achilles': ('text1', 'text2'),
    'sd7s_leonidas': ('text1', 'text2', 'text3'),
    'sd7s_pericles': ('text1', 'text2'),
    'sd7s_hector': ('text1', 'text2', 'text3', 'text4'),
}

UNIDENTIFIED_VESSEL = 'Unidentified Vessel'
UNKNOWN_ENTRY_TEXT = (
    'UNKNOWN ENTRY\n\nPlease register your Tri-Tachyon datapad to receive the '
    'latest news and updates.'
)


@dataclass(frozen=True)
class AlreadyHandledSpec:
    path: str
    key: str
    expected_original: str
    handled_by: str


@dataclass(frozen=True)
class NonTranslatableSpec:
    path: str
    key: str
    expected_original: str
    kind: str  # 'control_flag' | 'numeric_placeholder'
    rationale: str


@dataclass(frozen=True)
class ReusableKeySpec:
    path: str
    key: str
    expected_original: str
    source_output_file: str
    source_key: str
    rationale: str
    control_sensitive: bool = False


@dataclass(frozen=True)
class ExportKeySpec:
    path: str
    key: str
    output_file: str
    group: str


ALREADY_HANDLED: tuple[AlreadyHandledSpec, ...] = (
    AlreadyHandledSpec(
        path=ACHILLES_FACTION_PATH,
        key=f'{ACHILLES_FACTION_PATH}$.displayName',
        expected_original='Sindrian Reformers',
        handled_by='para_tranz/temporary_scripts/rc9_faction_new_fields/entries.json',
    ),
    AlreadyHandledSpec(
        path=ACHILLES_FACTION_PATH,
        key=f'{ACHILLES_FACTION_PATH}$.displayNameWithArticle',
        expected_original='the Reformed Sindrian Diktat',
        handled_by='para_tranz/temporary_scripts/rc9_faction_new_fields/entries.json',
    ),
)

NON_TRANSLATABLE: tuple[NonTranslatableSpec, ...] = (
    NonTranslatableSpec(
        path=DESCRIPTIONS_PATH,
        key="descriptions.csv#('distant_asteroid', 'GALLERY')$text3",
        expected_original='unlocked',
        kind='control_flag',
        rationale=(
            'CodexDataV2$23.isLocked() 通过 Description.getText3().toLowerCase()'
            '.contains("unlocked") 判断图鉴是否默认解锁，属于内部控制标记。'
        ),
    ),
    NonTranslatableSpec(
        path=WEAPONS_PATH,
        key='weapon_data.csv#taclaser$customPrimaryHL',
        expected_original='3% | 6% | 8% | 10% | 4',
        kind='numeric_placeholder',
        rationale=(
            '纯数值与符号高亮参数，不含英文文本；CsvFile 自动判为 stage=1 留空，'
            '保留 RC9 原版数值。'
        ),
    ),
)

REUSABLE_SAME_SOURCE: tuple[ReusableKeySpec, ...] = (
    *(
        ReusableKeySpec(
            path=DESCRIPTIONS_PATH,
            key=f"descriptions.csv#('{ship_id}', 'SHIP')$text2",
            expected_original=UNIDENTIFIED_VESSEL,
            source_output_file=DESCRIPTIONS_OUTPUT,
            source_key="descriptions.csv#('aspect', 'SHIP')$text2",
            rationale='ui.impl.L$1 按英文判等改读 text3，暂不复用「不明舰船」。',
            control_sensitive=True,
        )
        for ship_id in THREAT_SHIP_IDS
    ),
    *(
        ReusableKeySpec(
            path=DESCRIPTIONS_PATH,
            key=f"descriptions.csv#('{ship_id}', 'SHIP')$text3",
            expected_original=UNKNOWN_ENTRY_TEXT,
            source_output_file=DESCRIPTIONS_OUTPUT,
            source_key="descriptions.csv#('aspect', 'SHIP')$text3",
            rationale=(
                '同文件同列 SHIP$text3 已有 stage:5 旧译「未知条目\\n\\n请注册您的'
                '速子科技数据平板以获得最新资讯与功能升级。」。'
            ),
        )
        for ship_id in (*THREAT_SHIP_IDS, *SHROUDED_SHIP_IDS)
    ),
    *(
        ReusableKeySpec(
            path=DESCRIPTIONS_PATH,
            key=f"descriptions.csv#('{planet_id}', 'CUSTOM')$text1",
            # Checked dynamically against RC8 planet_volturn$text1
            expected_original='',
            source_output_file=DESCRIPTIONS_OUTPUT,
            source_key="descriptions.csv#('planet_volturn', 'CUSTOM')$text1",
            rationale='与 RC8 planet_volturn 首段逐字相同，已有 stage:5 旧译。',
        )
        for planet_id in VOLTURN_VARIANT_IDS
    ),
    ReusableKeySpec(
        path=DEFAULT_RANKS_PATH,
        key=f'{DEFAULT_RANKS_PATH}$.ranks.criminal.name',
        expected_original='Criminal',
        source_output_file=DEFAULT_RANKS_OUTPUT,
        source_key=f'{DEFAULT_RANKS_PATH}$.posts.criminal.name',
        rationale='同文件 $.posts.criminal.name 已有 stage:1 旧译「罪犯」。',
    ),
    ReusableKeySpec(
        path=DEFAULT_RANKS_PATH,
        key=f'{DEFAULT_RANKS_PATH}$.posts.gammaCore.name',
        expected_original='Gamma Core',
        source_output_file=COMMODITIES_OUTPUT,
        source_key='commodities.csv#gamma_core$name',
        rationale='commodities.csv#gamma_core$name 已有 stage:1 旧译「Gamma 核心」。',
    ),
    ReusableKeySpec(
        path=DEFAULT_RANKS_PATH,
        key=f'{DEFAULT_RANKS_PATH}$.posts.betaCore.name',
        expected_original='Beta Core',
        source_output_file=COMMODITIES_OUTPUT,
        source_key='commodities.csv#beta_core$name',
        rationale='commodities.csv#beta_core$name 已有 stage:1 旧译「Beta 核心」。',
    ),
    ReusableKeySpec(
        path=DEFAULT_RANKS_PATH,
        key=f'{DEFAULT_RANKS_PATH}$.posts.alphaCore.name',
        expected_original='Alpha Core',
        source_output_file=COMMODITIES_OUTPUT,
        source_key='commodities.csv#alpha_core$name',
        rationale='commodities.csv#alpha_core$name 已有 stage:1 旧译「Alpha 核心」。',
    ),
    ReusableKeySpec(
        path='data/variants/grendel_Assault.variant',
        key='data/variants/grendel_Assault.variant$.displayName',
        expected_original='Assault',
        source_output_file=VARIANTS_OUTPUT,
        source_key='data/variants/aurora/aurora_Assault.variant$.displayName',
        rationale='variants_combined.json 已有 32 条 "Assault" -> "突击" 旧译。',
    ),
    ReusableKeySpec(
        path='data/variants/grendel_Support.variant',
        key='data/variants/grendel_Support.variant$.displayName',
        expected_original='Support',
        source_output_file=VARIANTS_OUTPUT,
        source_key='data/variants/aurora/aurora_Support.variant$.displayName',
        rationale='variants_combined.json 已有 27 条 "Support" -> "支援" 旧译。',
    ),
    ReusableKeySpec(
        path='data/variants/hyperion_Starting.variant',
        key='data/variants/hyperion_Starting.variant$.displayName',
        expected_original='Custom',
        source_output_file=VARIANTS_OUTPUT,
        source_key='data/variants/apogee_Starting.variant$.displayName',
        rationale='variants_combined.json 已有 15 条 "Custom" -> "特装" 旧译。',
    ),
    ReusableKeySpec(
        path='data/variants/mudskipper2_Starting.variant',
        key='data/variants/mudskipper2_Starting.variant$.displayName',
        expected_original='Custom',
        source_output_file=VARIANTS_OUTPUT,
        source_key='data/variants/apogee_Starting.variant$.displayName',
        rationale='variants_combined.json 已有 15 条 "Custom" -> "特装" 旧译。',
    ),
)

# The two grammatical slots are consumed with dynamic names and location text.
# A matching English article or verb elsewhere does not establish equivalence.
GRAMMAR_REVIEW = {
    f'{CUSTOM_ENTITIES_PATH}$.asteroid_base.aOrAn': (
        'an',
        '目标名称前的冠词，须与 nameInText 及扫描任务的整句语序一并核对。',
    ),
    f'{CUSTOM_ENTITIES_PATH}$.asteroid_base.isOrAre': (
        'is',
        '短名与动态位置之间的连接词，须与 shortName 和位置描述一并核对。',
    ),
}

NEW_VISIBLE_EXPORTS: tuple[ExportKeySpec, ...] = (
    *(
        ExportKeySpec(
            CUSTOM_ENTITIES_PATH, key, CUSTOM_ENTITIES_OUTPUT, 'entity_grammar_review'
        )
        for key in GRAMMAR_REVIEW
    ),
    ExportKeySpec(
        path=COMMODITIES_PATH,
        key='commodities.csv#parts$name',
        output_file=COMMODITIES_OUTPUT,
        group='commodity_parts',
    ),
    *(
        ExportKeySpec(
            path=HULLMODS_PATH,
            key=f'hull_mods.csv#{hullmod_id}${field}',
            output_file=HULLMODS_OUTPUT,
            group='hullmod_new_fields',
        )
        for hullmod_id, fields in (
            ('low_maintenance', ('name', 'short', 'desc')),
            ('manual_systems', ('name', 'short', 'desc')),
            ('shrouded_lens', ('sModDesc',)),
        )
        for field in fields
    ),
    ExportKeySpec(
        path=WEAPONS_PATH,
        key='weapon_data.csv#heavymg$customPrimary',
        output_file=WEAPONS_OUTPUT,
        group='weapon_custom_primary',
    ),
    ExportKeySpec(
        path=WEAPONS_PATH,
        key='weapon_data.csv#taclaser$customPrimary',
        output_file=WEAPONS_OUTPUT,
        group='weapon_custom_primary',
    ),
    ExportKeySpec(
        path=DESCRIPTIONS_PATH,
        key="descriptions.csv#('parts', 'RESOURCE')$text1",
        output_file=DESCRIPTIONS_OUTPUT,
        group='description_resource_parts',
    ),
    ExportKeySpec(
        path=DESCRIPTIONS_PATH,
        key="descriptions.csv#('asteroid_base', 'CUSTOM')$text1",
        output_file=DESCRIPTIONS_OUTPUT,
        group='description_custom_asteroid_base',
    ),
    ExportKeySpec(
        path=DESCRIPTIONS_PATH,
        key="descriptions.csv#('diktat_hector', 'FACTION')$text1",
        output_file=DESCRIPTIONS_OUTPUT,
        group='description_diktat_factions',
    ),
    ExportKeySpec(
        path=DESCRIPTIONS_PATH,
        key="descriptions.csv#('diktat_achilles', 'FACTION')$text1",
        output_file=DESCRIPTIONS_OUTPUT,
        group='description_diktat_factions',
    ),
    *(
        ExportKeySpec(
            path=DESCRIPTIONS_PATH,
            key=f"descriptions.csv#('{planet_id}', 'CUSTOM')${field}",
            output_file=DESCRIPTIONS_OUTPUT,
            group='description_askonia_planets',
        )
        for planet_id, fields in PLANET_NEW_TEXT_PAIRS.items()
        for field in fields
    ),
    *(
        ExportKeySpec(
            path=DESCRIPTIONS_PATH,
            key=f"descriptions.csv#('{gallery_id}', 'GALLERY')${field}",
            output_file=DESCRIPTIONS_OUTPUT,
            group='description_gallery',
        )
        for gallery_id in GALLERY_NEW_IDS
        for field in ('text1', 'text2')
    ),
    *(
        ExportKeySpec(
            path=DESCRIPTIONS_PATH,
            key=f"descriptions.csv#('{custom_id}', 'CUSTOM')${field}",
            output_file=DESCRIPTIONS_OUTPUT,
            group='description_seven_sons',
        )
        for custom_id, fields in SD7S_CUSTOM_FIELDS.items()
        for field in fields
    ),
    *(
        ExportKeySpec(
            path=CUSTOM_ENTITIES_PATH,
            key=f'{CUSTOM_ENTITIES_PATH}$.asteroid_base.{field}',
            output_file=CUSTOM_ENTITIES_OUTPUT,
            group='custom_entity_asteroid_base',
        )
        for field in ('defaultName', 'nameInText', 'shortName')
    ),
    *(
        ExportKeySpec(
            path=DEFAULT_RANKS_PATH,
            key=f'{DEFAULT_RANKS_PATH}${json_path}',
            output_file=DEFAULT_RANKS_OUTPUT,
            group='default_ranks_new',
        )
        for json_path in (
            '.ranks.artificialIntelligence.name',
            '.ranks.fugitive.name',
            '.posts.personnelOfficer.name',
            '.posts.underworldBoss.name',
            '.posts.associate_academician.name',
            '.posts.assistant_academician.name',
            '.posts.exile.name',
        )
    ),
    *(
        ExportKeySpec(
            path=rel_path,
            key=f'{rel_path}$.displayName',
            output_file=VARIANTS_OUTPUT,
            group='variant_new_display_names',
        )
        for rel_path in (
            'data/variants/afflictor_Mercenary.variant',
            'data/variants/aurora/aurora_Advanced.variant',
            'data/variants/aurora/aurora_Classified.variant',
            'data/variants/aurora/aurora_Restricted.variant',
            'data/variants/eagle/eagle_LG_Mercenary.variant',
            'data/variants/heron_Mercenary.variant',
            'data/variants/kite/kite_s_Command.variant',
            'data/variants/medusa_Advanced.variant',
            'data/variants/paragon/paragon_Executive.variant',
            'data/variants/remnant/lumen_Mercenary.variant',
            'data/variants/remnant/radiant_Advanced.variant',
            'data/variants/remnant/radiant_Restricted.variant',
        )
    ),
)


def expected_discovered_pairs() -> set[tuple[str, str]]:
    """Return all 138 (path, key) pairs covered by the classification manifest."""
    groups = (
        ALREADY_HANDLED,
        NON_TRANSLATABLE,
        REUSABLE_SAME_SOURCE,
        NEW_VISIBLE_EXPORTS,
    )
    pairs: set[tuple[str, str]] = set()
    for group in groups:
        for item in group:
            pair = (item.path, item.key)
            if pair in pairs:
                raise ValueError(f'重复清单条目：{pair}')
            pairs.add(pair)
    return pairs


def validate_manifest_counts() -> None:
    """Assert exact partition counts across all four groups."""
    if len(ALREADY_HANDLED) != 2:
        raise AssertionError(f'已处理条数异常：{len(ALREADY_HANDLED)}')
    if len(NON_TRANSLATABLE) != 2:
        raise AssertionError(f'不可译/占位条数异常：{len(NON_TRANSLATABLE)}')
    if len(REUSABLE_SAME_SOURCE) != 29:
        raise AssertionError(f'可复用条数异常：{len(REUSABLE_SAME_SOURCE)}')
    if len(NEW_VISIBLE_EXPORTS) != 105:
        raise AssertionError(f'待译导出条数异常：{len(NEW_VISIBLE_EXPORTS)}')
    if len(expected_discovered_pairs()) != 138:
        raise AssertionError('清单总条数不是 138')


validate_manifest_counts()

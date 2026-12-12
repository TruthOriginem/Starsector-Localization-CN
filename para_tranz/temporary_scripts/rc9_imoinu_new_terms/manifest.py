"""Audited manifest for the RC9 Imoinu Kato dialogue cluster."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

FieldName = Literal['text', 'options', 'script']
ScriptDisplayKind = Literal['tooltip', 'add_text_small', 'highlight', 'sdr_unrest']


@dataclass(frozen=True)
class TargetSpec:
    """Verified RC9 visible field specification inside the Imoinu cluster."""

    rule_id: str
    field: FieldName
    trigger: str
    required_conditions: tuple[str, ...]
    expected_option_ids: tuple[str, ...] = ()
    script_kind: ScriptDisplayKind | None = None
    expected_or_parts: int = 1
    from_rc8_control: bool = False
    context_note: str = ''

    @property
    def key(self) -> str:
        return f'rules.csv#{self.rule_id}${self.field}'


@dataclass(frozen=True)
class ReusableSpec:
    """Reachable RC9 field whose exact English display text already exists in RC8."""

    rule_id: str
    field: FieldName
    trigger: str
    rc8_source_rule_id: str
    rc8_source_field: FieldName
    option_id: str = ''
    note: str = ''

    @property
    def key(self) -> str:
        return f'rules.csv#{self.rule_id}${self.field}'


@dataclass(frozen=True)
class ShadowedGreetingSpec:
    """ImoinuGreeting entry permanently outscored by Again(2) or PostSDR(10)."""

    rule_id: str
    conditions: str
    same_as_rc8_id: str | None
    reason: str

    @property
    def key(self) -> str:
        return f'rules.csv#{self.rule_id}$text'


CLUSTER_FIRST_RULE_ID = 'ImoinuUmbraGreeting'
CLUSTER_LAST_RULE_ID = 'imoinuUmbraOfferHelpAllDone3b'
COMMENTED_CLUSTER_RULES = ('#ImoinuUmbraGoOptB',)

# Exact bucket membership in RC9 stock rules.csv for Imoinu sub-triggers.
SUBTRIGGER_BUCKETS: dict[str, tuple[str, ...]] = {
    'ImoinuGreeting': (
        'ImoinuGreetDefault',
        'ImoinuGreetDefaultNice',
        'ImoinuGreetDefaultLiar',
        'ImoinuGreetDefaultAgain',
        'ImoinuGreetDefaultAgainNice',
        'ImoinuGreetDefaultSDR',
        'ImoinuGreetPostSDR',
        'ImoinuGreetPostSDRsad',
        'ImoinuGreetPostSDRhappy',
        'ImoinuGreetPostSDRblowup',
    ),
    'ARCsupportedFirstChecks': (
        'ImoinuKatoUmbraSupportedCheckA',
        'ImoinuKatoUmbraSupportedCheckB',
        'ImoinuKatoUmbraSupportedCheckC',
    ),
    'imoinuUmbraOfferHelpBopts': (
        'imoinuUmbraOfferHelpBoptsA',
        'imoinuUmbraOfferHelpBoptsB',
        'imoinuUmbraOfferHelpBoptsC',
        'imoinuUmbraOfferHelpBoptsD',
        'imoinuUmbraOfferHelpBoptsNope',
    ),
    'ImoinuOfferAcknowledge': (
        'imoinuARCacknowledgeFuel',
        'imoinuARCacknowledgeWeapons',
        'imoinuARCacknowledgeWeaponsB',
        'imoinuARCacknowledgeSupplies',
    ),
    'ImoinuKatoOfferCheck': (
        'imoinuARCofferWeapons',
        'imoinuARCofferFuel',
        'imoinuARCofferSupplies',
        'imoinuARCofferWeaponsDone',
        'imoinuARCofferFuelDone',
        'imoinuARCofferSuppliesDone',
        'imoinuARCofferWeaponsCheck',
        'imoinuARCofferCreditsCheck',
        'imoinuARCofferSuppliesCheck',
        'imoinuARCofferBack',
    ),
    'ARCduringStandoffUnrest': ('ARCduringStandoffUnrest',),
}

# RC8 stage:5 control-only scripts that gained display/highlight commands in RC9.
OLD_CONTROL_SOURCES: dict[str, str] = {
    'imoinuUmbraOfferHelpTooSoon': (
        '$explainedSupportDelay = true\nFireAll PopulateOptions'
    ),
    'imoinuUmbraOfferHelpSupplies': (
        'AddCommodity supplies -100\n'
        '$player.helpedUmbraARC = true\n'
        '$global.suppliedARC++\n'
        '$gaveSupportRecently = true 30\n'
        'AdjustRepActivePerson FRIENDLY 1\n'
        'FireAll PopulateOptions'
    ),
    'imoinuUmbraOfferHelpWeapons': (
        'AddCommodity hand_weapons -10\n'
        '$player.helpedUmbraARC = true\n'
        '$global.suppliedARC++\n'
        '$gaveSupportRecently = true 30\n'
        'AdjustRepActivePerson FRIENDLY 1\n'
        'FireAll PopulateOptions'
    ),
}

# 57 confirmed visible RC9 fields to export as stage:0 empty translations.
NEW_VISIBLE_SPECS: tuple[TargetSpec, ...] = (
    # ImoinuGreeting (4 text)
    TargetSpec(
        'ImoinuGreetDefaultLiar',
        'text',
        'ImoinuGreeting',
        ('$player.sdtu_liedToImoinuAboutAgent', '!$player.helpedUmbraARC'),
        expected_or_parts=2,
        context_note=(
            'Imoinu 拆为独立问候桶，保留 2 个随机分支及独立 OR 行；'
            '系 RC8 ImoinuUmbraGreetingsLiar/Again 改词合并。'
        ),
    ),
    TargetSpec(
        'ImoinuGreetDefaultSDR',
        'text',
        'ImoinuGreeting',
        ('$global.sdse_achillesDeclared', '!$global.askoniaStandoffCompleted'),
    ),
    TargetSpec(
        'ImoinuGreetPostSDR',
        'text',
        'ImoinuGreeting',
        ('$global.askoniaStandoffCompleted score:10',),
        context_note='原版正文首段缺少结尾双引号，翻译按正常引语处理，勿改动控制字段。',
    ),
    TargetSpec(
        'ImoinuGreetPostSDRsad',
        'text',
        'ImoinuGreeting',
        ('$global.askoniaStandoffCompleted score:10', '$player.helpedUmbraARC'),
    ),
    # Supported / AnnoyedSupport / Checks (1 options, 2 script)
    TargetSpec(
        'ImoinuKatoUmbraAnnoyedSupport',
        'options',
        'PopulateOptions',
        (
            '$id == imoinu_kato',
            '$judged',
            '!$expressedSupport',
            '!$global.askoniaStandoffCompleted',
            '!$player.imoinuCalledComrade',
        ),
        expected_option_ids=('imoinuUmbra_offerHelp',),
        context_note=(
            '保留选项 ID imoinuUmbra_offerHelp 与英文冒号，仅翻译引号内选项标签。'
        ),
    ),
    TargetSpec(
        'ImoinuKatoUmbraSupportedCheckA',
        'script',
        'ARCsupportedFirstChecks',
        (
            '$id == imoinu_kato',
            '!$player.imoinuCalledComrade',
            '$explainedSupportDelay',
            '!$global.askoniaStandoff',
        ),
        script_kind='tooltip',
        context_note=(
            '仅翻译 SetTooltip imoinuUmbra_offerHelp 后引号内文本，'
            '保留 SetEnabled 与选项 ID。'
        ),
    ),
    TargetSpec(
        'ImoinuKatoUmbraSupportedCheckB',
        'script',
        'ARCsupportedFirstChecks',
        (
            '$id == imoinu_kato',
            '!$player.imoinuCalledComrade',
            '$explainedSupportDelay',
            '$global.askoniaStandoff',
        ),
        script_kind='tooltip',
        context_note=(
            '仅翻译 SetTooltip imoinuUmbra_offerHelp 后引号内文本，'
            '保留 SetEnabled 与选项 ID。'
        ),
    ),
    # AskWhat2liar (1 text)
    TargetSpec(
        'ImoinuKatoUmbraAskWhat2liar',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuKato_askWhatUmbra', '$liedAboutSDTUagent'),
        context_note=(
            '留审线索：$liedAboutSDTUagent 仅由 '
            'sdtuUmbraTrickVIPwarned2 写入 local 内存。'
        ),
    ),
    # TooSoon / FirstTime (3 text, 2 script)
    TargetSpec(
        'imoinuUmbraOfferHelpTooSoon',
        'script',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '$gaveSupportRecently',
            '$expressedSupport',
        ),
        script_kind='highlight',
        from_rc8_control=True,
        context_note=(
            'RC8 为纯控制脚本（stage:5），RC9 新增 Highlight "month"；'
            '需与同规则译文高亮词对齐。'
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpTooSoonSDR',
        'text',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '$gaveSupportRecently',
            '$global.askoniaStandoff',
            '$expressedSupport',
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpTooSoonSDR',
        'script',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '$gaveSupportRecently',
            '$global.askoniaStandoff',
            '$expressedSupport',
        ),
        script_kind='highlight',
        context_note=(
            '保留控制命令；仅调整 Highlight "two days" 以匹配同规则译文中的高亮词。'
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpFirstTime',
        'text',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '!$player.offeredHelpUmbraARC',
            '$expressedSupport',
        ),
    ),
    TargetSpec(
        'imoinuUmbOfferHelpFirstTimeDuring',
        'text',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '!$player.offeredHelpUmbraARC',
            '$global.askoniaStandoff',
            '$expressedSupport',
        ),
    ),
    # OfferHelpB & Bopts (6 text, 9 options)
    TargetSpec(
        'imoinuUmbraOfferHelpB',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelp', '!$expressedSupport'),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsA',
        'options',
        'imoinuUmbraOfferHelpBopts',
        ('$global.sdse_reynardDoneFirstTalk',),
        expected_option_ids=('imoinu_umbraOfferHelpBoptsAsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsB',
        'options',
        'imoinuUmbraOfferHelpBopts',
        ('$player.sdse_itsIdealistic',),
        expected_option_ids=('imoinu_umbraOfferHelpBoptsBsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsC',
        'options',
        'imoinuUmbraOfferHelpBopts',
        ('$player.sdse_itsPersonal',),
        expected_option_ids=('imoinu_umbraOfferHelpBoptsCsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsD',
        'options',
        'imoinuUmbraOfferHelpBopts',
        ('$global.sdse_agreedToHelpRao',),
        expected_option_ids=('imoinu_umbraOfferHelpBoptsDsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsNope',
        'options',
        'imoinuUmbraOfferHelpBopts',
        (),
        expected_option_ids=('defaultBackConv',),
        context_note=(
            '保留动作 ID defaultBackConv，整行翻译选项标签（含末尾返回提示）。'
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsAsel',
        'text',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsAsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsAsel',
        'options',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsAsel',),
        expected_option_ids=('imoinu_umbraOfferHelpAccepted',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsBsel',
        'text',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsBsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsBsel',
        'options',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsBsel',),
        expected_option_ids=('imoinu_umbraOfferHelpAccepted',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsCsel',
        'text',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsCsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsCsel',
        'options',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsCsel',),
        expected_option_ids=('imoinu_umbraOfferHelpAccepted',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsDsel',
        'text',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsDsel',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpBoptsDsel',
        'options',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpBoptsDsel',),
        expected_option_ids=('imoinu_umbraOfferHelpAccepted',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAccepted',
        'text',
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpAccepted',),
    ),
    # ARCacknowledge (4 text)
    TargetSpec(
        'imoinuARCacknowledgeFuel',
        'text',
        'ImoinuOfferAcknowledge',
        ('$global.sdse_playerGaveFuelARC', '!$didFuelAcknowledgement'),
    ),
    TargetSpec(
        'imoinuARCacknowledgeWeapons',
        'text',
        'ImoinuOfferAcknowledge',
        (
            '$global.sdse_playerGaveWeaponsARC',
            '!$didWeaponsAcknowledgement',
            '!$global.askoniaStandoff',
        ),
    ),
    TargetSpec(
        'imoinuARCacknowledgeWeaponsB',
        'text',
        'ImoinuOfferAcknowledge',
        (
            '$global.sdse_playerGaveWeaponsARC',
            '!$didWeaponsAcknowledgement',
            '$global.askoniaStandoff',
        ),
    ),
    TargetSpec(
        'imoinuARCacknowledgeSupplies',
        'text',
        'ImoinuOfferAcknowledge',
        ('$global.sdse_playerGaveSuppliesARC', '!$didSuppliesAcknowledgement'),
    ),
    # ARCoffer (3 options, 6 script)
    TargetSpec(
        'imoinuARCofferWeapons',
        'options',
        'ImoinuKatoOfferCheck',
        (),
        expected_option_ids=('imoinuUmbra_offerHelpWeapons',),
    ),
    TargetSpec(
        'imoinuARCofferWeapons',
        'script',
        'ImoinuKatoOfferCheck',
        (),
        script_kind='tooltip',
        context_note=(
            '仅翻译 SetTooltip 引号内文本；保留 SetEnabled 与 SetTooltipHighlights 40。'
        ),
    ),
    TargetSpec(
        'imoinuARCofferFuel',
        'options',
        'ImoinuKatoOfferCheck',
        (),
        expected_option_ids=('imoinuUmbra_offerHelpFuel',),
    ),
    TargetSpec(
        'imoinuARCofferFuel',
        'script',
        'ImoinuKatoOfferCheck',
        (),
        script_kind='tooltip',
        context_note=(
            '仅翻译 SetTooltip 引号内文本；'
            '保留 SetEnabled 与 SetTooltipHighlights 250。'
        ),
    ),
    TargetSpec(
        'imoinuARCofferSupplies',
        'options',
        'ImoinuKatoOfferCheck',
        (),
        expected_option_ids=('imoinuUmbra_offerHelpSupplies',),
    ),
    TargetSpec(
        'imoinuARCofferSupplies',
        'script',
        'ImoinuKatoOfferCheck',
        (),
        script_kind='tooltip',
        context_note=(
            '仅翻译 SetTooltip 引号内文本；'
            '保留 SetEnabled 与 SetTooltipHighlights 200。'
        ),
    ),
    TargetSpec(
        'imoinuARCofferWeaponsDone',
        'script',
        'ImoinuKatoOfferCheck',
        ('$global.sdse_playerGaveWeaponsARC',),
        script_kind='tooltip',
        context_note='原版存在拼写 armamements，仅翻译 SetTooltip 引号内文本。',
    ),
    TargetSpec(
        'imoinuARCofferFuelDone',
        'script',
        'ImoinuKatoOfferCheck',
        ('$global.sdse_playerGaveFuelARC',),
        script_kind='tooltip',
        context_note='仅翻译 SetTooltip 引号内文本；保留 SetEnabled 与选项 ID。',
    ),
    TargetSpec(
        'imoinuARCofferSuppliesDone',
        'script',
        'ImoinuKatoOfferCheck',
        ('$global.sdse_playerGaveSuppliesARC',),
        script_kind='tooltip',
        context_note='仅翻译 SetTooltip 引号内文本；保留 SetEnabled 与选项 ID。',
    ),
    # ARCduringStandoffUnrest (1 script)
    TargetSpec(
        'ARCduringStandoffUnrest',
        'script',
        'ARCduringStandoffUnrest',
        ('$global.askoniaStandoff',),
        script_kind='sdr_unrest',
        context_note=(
            'SDR_CMD addSDInsurgentActivity 将第 3 参数写入 RecentUnrest 动荡原因，'
            '仅翻译引号内 "ARC insurgent activity"，严禁改动 SDR_CMD 命令与参数 1。'
        ),
    ),
    # OfferHelpFuel / Supplies / Weapons (2 text, 3 script)
    TargetSpec(
        'imoinuUmbraOfferHelpFuel',
        'script',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpFuel',),
        script_kind='add_text_small',
        context_note=(
            '仅翻译 AddTextSmall 首个引号内小字，保留 highlight 与其他控制命令。'
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpFuel2',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpFuel2',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpFuel2b',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpFuel2', '$global.askoniaStandoff'),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpSupplies',
        'script',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpSupplies',),
        script_kind='add_text_small',
        from_rc8_control=True,
        context_note=(
            'RC8 为纯控制脚本（stage:5），RC9 新增 AddTextSmall；仅翻译小字引号文本。'
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpWeapons',
        'script',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpWeapons',),
        script_kind='add_text_small',
        from_rc8_control=True,
        context_note=(
            'RC8 为纯控制脚本（stage:5），RC9 新增 AddTextSmall；仅翻译小字引号文本。'
        ),
    ),
    # OfferHelpDoneCheck / AllDone (8 text, 2 options)
    TargetSpec(
        'imoinuUmbraOfferHelpDoneCheckB',
        'text',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelpDoneCheck',
            '$global.sdse_playerGaveWeaponsARC',
            '$global.sdse_playerGaveFuelARC',
            '$global.sdse_playerGaveSuppliesARC',
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpDoneCheckD',
        'text',
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelpDoneCheck',
            '$global.sdse_playerGaveWeaponsARC',
            '$global.sdse_playerGaveFuelARC',
            '$global.sdse_playerGaveSuppliesARC',
            '$global.askoniaStandoff',
        ),
    ),
    TargetSpec(
        'ImoinuUmbraOfferHelpDoneCheck2',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDoneCheck2',),
        context_note=(
            '原版第 3 段漏写前引号（She looks grimly determined...），'
            '翻译按正常引语处理。'
        ),
    ),
    TargetSpec(
        'ImoinuUmbOfferHelpDoneCheck2during',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDoneCheck2', '$global.sdse_hectorDeclared'),
        context_note='原版第 3 段漏写前引号且存在拼写 tyrrany，翻译按正常引语处理。',
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAllDone2',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDone2',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAllDone2',
        'options',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDone2',),
        expected_option_ids=(
            'imoinuUmbra_offerHelpDone3a',
            'imoinuUmbra_offerHelpDone3b',
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAllDone2during',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDone2', '$global.askoniaStandoff'),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAllDone2during',
        'options',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDone2', '$global.askoniaStandoff'),
        expected_option_ids=(
            'imoinuUmbra_offerHelpDone3a',
            'imoinuUmbra_offerHelpDone3b',
        ),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAllDone3a',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDone3a',),
    ),
    TargetSpec(
        'imoinuUmbraOfferHelpAllDone3b',
        'text',
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpDone3b',),
    ),
)

# 11 reachable fields whose exact display content matches RC8 translations.
REUSABLE_LEGACY_SPECS: tuple[ReusableSpec, ...] = (
    ReusableSpec(
        'ImoinuKantoUmbraSaluteLiarB',
        'text',
        'DialogOptionSelected',
        'ImoinuKantoUmbraSaluteLiar',
        'text',
        note=(
            '与 RC8 ImoinuKantoUmbraSaluteLiar$text 及 '
            'ImoinuKatoUmbraOptBackOffSelLiar$text 完全同源。'
        ),
    ),
    ReusableSpec(
        'ImoinuKantoUmbraSaluteLiarB',
        'options',
        'DialogOptionSelected',
        'ImoinuKantoUmbraSaluteLiar',
        'options',
        note='两行选项 ID 与标签均与 RC8 ImoinuKantoUmbraSaluteLiar$options 完全同源。',
    ),
    ReusableSpec(
        'imoinuARCofferBack',
        'options',
        'ImoinuKatoOfferCheck',
        'imoinuUmbraOfferHelp',
        'options',
        option_id='imoinuUmbra_offerHelpBack',
        note=(
            '选项标签 "Maybe another time." 同 RC8 imoinuUmbraOfferHelp$options 末行'
            '（动作 ID 改为 imoinuUmbra_offerHelpDoneCheck）。'
        ),
    ),
    ReusableSpec(
        'imoinuUmbraOfferHelpDoneCheckA',
        'text',
        'DialogOptionSelected',
        'imoinuUmbraGoBackB',
        'text',
        note='与 RC8 imoinuUmbraGoBackB$text（She nods.）完全同源。',
    ),
    ReusableSpec(
        'imoinuUmbraOfferHelpDoneCheckC',
        'text',
        'DialogOptionSelected',
        'imoinuUmbraGoBackB',
        'text',
        note='与 RC8 imoinuUmbraGoBackB$text（She nods.）完全同源。',
    ),
    ReusableSpec(
        'imoinuUmbraOfferHelpDoneCheckB',
        'options',
        'DialogOptionSelected',
        'ImoinuUmbraMacarioHubSelA',
        'options',
        option_id='imoinuUmbra_sayAndrada4b',
        note='单行 Continue 通用选项，对应既定译文「继续」。',
    ),
    ReusableSpec(
        'imoinuUmbraOfferHelpDoneCheckD',
        'options',
        'DialogOptionSelected',
        'ImoinuUmbraMacarioHubSelA',
        'options',
        option_id='imoinuUmbra_sayAndrada4b',
        note='单行 Continue 通用选项，对应既定译文「继续」。',
    ),
    ReusableSpec(
        'ImoinuUmbraOfferHelpDoneCheck2',
        'options',
        'DialogOptionSelected',
        'ImoinuUmbraMacarioHubSelA',
        'options',
        option_id='imoinuUmbra_sayAndrada4b',
        note='单行 Continue 通用选项，对应既定译文「继续」。',
    ),
    ReusableSpec(
        'ImoinuUmbOfferHelpDoneCheck2during',
        'options',
        'DialogOptionSelected',
        'ImoinuUmbraMacarioHubSelA',
        'options',
        option_id='imoinuUmbra_sayAndrada4b',
        note='单行 Continue 通用选项，对应既定译文「继续」。',
    ),
    ReusableSpec(
        'imoinuUmbraOfferHelpAllDone3a',
        'options',
        'DialogOptionSelected',
        'convOptionLeave',
        'options',
        option_id='cutCommLink',
        note=(
            '单行 cutCommLink:Cut the comm link 通用选项，'
            '对应既定译文「切断通讯链接」。'
        ),
    ),
    ReusableSpec(
        'imoinuUmbraOfferHelpAllDone3b',
        'options',
        'DialogOptionSelected',
        'convOptionLeave',
        'options',
        option_id='cutCommLink',
        note=(
            '单行 cutCommLink:Cut the comm link 通用选项，'
            '对应既定译文「切断通讯链接」。'
        ),
    ),
)

# 4 shadowed ImoinuGreeting entries (score 1 < Again score 2 / PostSDR score 10).
SHADOWED_GREETING_SPECS: tuple[ShadowedGreetingSpec, ...] = (
    ShadowedGreetingSpec(
        'ImoinuGreetDefault',
        '!$global.askoniaStandoffCompleted',
        'ImoinuUmbraGreeting',
        (
            'ImoinuUmbraGreeting 先行置位 $contact_printedFirstReturnGreeting，'
            'score:1 恒低于 Again(score:2)。'
        ),
    ),
    ShadowedGreetingSpec(
        'ImoinuGreetDefaultNice',
        '$player.helpedUmbraARC',
        'ImoinuUmbraGreetingSupplied',
        'score:1 恒低于 AgainNice(score:3) 与 Again(score:2)。',
    ),
    ShadowedGreetingSpec(
        'ImoinuGreetPostSDRhappy',
        '$global.sindrianDiktatCollapsed',
        None,
        (
            '无 score 加权（总分 1），恒低于 Again(2) 与 PostSDR(10)；'
            '留审疑为上游漏加高分。'
        ),
    ),
    ShadowedGreetingSpec(
        'ImoinuGreetPostSDRblowup',
        '$global.cadenBlowsUpSindria',
        None,
        (
            '无 score 加权（总分 1），恒低于 Again(2) 与 PostSDR(10)；'
            '留审疑为上游漏加高分。'
        ),
    ),
)

# 4 dev-mode rules ($global.isDevMode) -> 5 display fields + 3 control scripts.
DEV_DISPLAY_KEYS: frozenset[str] = frozenset(
    {
        'rules.csv#DEVimoinuARCoffersReset$options',
        'rules.csv#DEVimoinuARCoffersReset2$text',
        'rules.csv#DEVimoinuFulfillAllARCoffers$options',
        'rules.csv#DEVimoinuFulfillAllARCoffers2$text',
        'rules.csv#DEVimoinuFulfillAllARCoffers2$script',
    }
)
DEV_RULE_IDS: tuple[str, ...] = (
    'DEVimoinuARCoffersReset',
    'DEVimoinuARCoffersReset2',
    'DEVimoinuFulfillAllARCoffers',
    'DEVimoinuFulfillAllARCoffers2',
)

# 2 new RC9 greetings already migrated in verified-mapped.json.
ALREADY_COVERED_KEYS: frozenset[str] = frozenset(
    {
        'rules.csv#ImoinuGreetDefaultAgain$text',
        'rules.csv#ImoinuGreetDefaultAgainNice$text',
    }
)

# 35 pure-control / non-display script keys in the cluster (32 non-dev + 3 dev).
NON_DISPLAY_CONTROL_KEYS: frozenset[str] = frozenset(
    {
        'rules.csv#ImoinuUmbraGreeting$script',
        'rules.csv#ImoinuKatoSDcomConfront2$script',
        'rules.csv#ImoinuKatoUmbraSupported$script',
        'rules.csv#ImoinuKatoUmbraAnnoyedSupport$script',
        'rules.csv#ImoinuKatoUmbraSupportedCheckC$script',
        'rules.csv#ImoinuKatoUmbraAskWhat2liar$script',
        'rules.csv#ImoinuKatoUmbraOptThrowAwaySel$script',
        'rules.csv#ImoinuKantoUmbraSaluteLiarB$script',
        'rules.csv#imoinuUmbraOfferHelpFirstTime$script',
        'rules.csv#imoinuUmbOfferHelpFirstTimeDuring$script',
        'rules.csv#imoinuUmbraOfferHelpB$script',
        'rules.csv#imoinuUmbraOfferHelpAccepted$script',
        'rules.csv#DEVimoinuARCoffersReset$script',
        'rules.csv#DEVimoinuARCoffersReset2$script',
        'rules.csv#DEVimoinuFulfillAllARCoffers$script',
        'rules.csv#imoinuARCacknowledgeFuel$script',
        'rules.csv#imoinuARCacknowledgeWeapons$script',
        'rules.csv#imoinuARCacknowledgeWeaponsB$script',
        'rules.csv#imoinuARCacknowledgeSupplies$script',
        'rules.csv#imoinuARCofferWeaponsCheck$script',
        'rules.csv#imoinuARCofferCreditsCheck$script',
        'rules.csv#imoinuARCofferSuppliesCheck$script',
        'rules.csv#imoinuUmbraOfferHelpFuel2$script',
        'rules.csv#imoinuUmbraOfferHelpFuel2b$script',
        'rules.csv#imoinuUmbraOfferHelpSupplies2$script',
        'rules.csv#imoinuUmbraOfferHelpSupplies2b$script',
        'rules.csv#imoinuUmbraOfferHelpWeapons2$script',
        'rules.csv#imoinuUmbraOfferHelpWeapons2b$script',
        'rules.csv#imoinuUmbraOfferHelpDoneCheckA$script',
        'rules.csv#imoinuUmbraOfferHelpDoneCheckC$script',
        'rules.csv#imoinuUmbraOfferHelpDoneCheckD$script',
        'rules.csv#imoinuUmbraOfferHelpAllDone2$script',
        'rules.csv#imoinuUmbraOfferHelpAllDone2during$script',
        'rules.csv#imoinuUmbraOfferHelpAllDone3a$script',
        'rules.csv#imoinuUmbraOfferHelpAllDone3b$script',
    }
)

# Adjacent rules outside # # Umbra - Imoinu Kato (left for separate/other batches).
OUT_OF_CLUSTER_CLUES: dict[str, str] = {
    'sdtuUmbraImoinuCheck': 'SDTU 任务段纯控制路由规则（无显示字段）',
    'umbraWarbossHelpFight1b': (
        'Umbra 海盗头目对话（# # Umbra ANTIs and Pirates），非 Imoinu 本人对话'
    ),
    'greetingsPirateAskoniaARC': (
        'Askonia 海盗舰队 OpenCommLink 招呼（# ARC-aligned pirate fleet lines）'
    ),
    'greetingsPirateAskoniaARC2': (
        'Askonia 海盗舰队 OpenCommLink 后续应答（# ARC-aligned pirate fleet lines）'
    ),
}

# Upstream dispatch rules whose control routing must stay intact on stock & candidate.
DISPATCH_CONTROLS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    'ImoinuUmbraGreeting': (
        'PickGreeting',
        ('$id == imoinu_kato score:1000', '!$ignorePlayerCommRequests'),
        (
            '$contact_printedFirstReturnGreeting = true 0',
            'ShowPersonVisual',
            'FireBest ImoinuGreeting',
            'FireAll PopulateOptions',
        ),
    ),
    'ImoinuKatoUmbraSupported': (
        'PopulateOptions',
        (
            '$id == imoinu_kato',
            '!$player.imoinuCalledComrade',
            '$expressedSupport',
            '!$wasOffended',
            '!$global.askoniaStandoffCompleted',
        ),
        ('FireAll ARCsupportedFirstChecks',),
    ),
    'ImoinuKatoUmbraAnnoyedSupport': (
        'PopulateOptions',
        (
            '$id == imoinu_kato',
            '$judged',
            '!$expressedSupport',
            '!$global.askoniaStandoffCompleted',
            '!$player.imoinuCalledComrade',
        ),
        ('FireAll ARCsupportedFirstChecks',),
    ),
    'imoinuUmbraOfferHelpFirstTime': (
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '!$player.offeredHelpUmbraARC',
            '$expressedSupport',
        ),
        ('$player.offeredHelpUmbraARC = true', 'FireAll ImoinuKatoOfferCheck'),
    ),
    'imoinuUmbOfferHelpFirstTimeDuring': (
        'DialogOptionSelected',
        (
            '$option == imoinuUmbra_offerHelp',
            '!$player.offeredHelpUmbraARC',
            '$global.askoniaStandoff',
            '$expressedSupport',
        ),
        ('$player.offeredHelpUmbraARC = true', 'FireAll ImoinuKatoOfferCheck'),
    ),
    'imoinuUmbraOfferHelp': (
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelp', '$expressedSupport'),
        ('FireAll ImoinuOfferAcknowledge', 'FireAll ImoinuKatoOfferCheck'),
    ),
    'imoinuUmbraOfferHelpB': (
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelp', '!$expressedSupport'),
        ('FireAll imoinuUmbraOfferHelpBopts',),
    ),
    'imoinuUmbraOfferHelpAccepted': (
        'DialogOptionSelected',
        ('$option == imoinu_umbraOfferHelpAccepted',),
        ('$expressedSupport = true', 'FireAll ImoinuKatoOfferCheck'),
    ),
    'imoinuUmbraOfferHelpFuel': (
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpFuel',),
        (
            'FireBest ARCduringStandoffUnrest',
            '$option = imoinuUmbra_offerHelpFuel2 0',
            'FireBest DialogOptionSelected',
        ),
    ),
    'imoinuUmbraOfferHelpSupplies': (
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpSupplies',),
        (
            'FireBest ARCduringStandoffUnrest',
            '$option = imoinuUmbra_offerHelpSupplies2 0',
            'FireBest DialogOptionSelected',
        ),
    ),
    'imoinuUmbraOfferHelpWeapons': (
        'DialogOptionSelected',
        ('$option == imoinuUmbra_offerHelpWeapons',),
        (
            'FireBest ARCduringStandoffUnrest',
            '$option = imoinuUmbra_offerHelpWeapons2 0',
            'FireBest DialogOptionSelected',
        ),
    ),
}

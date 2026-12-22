"""Strict guards for the 10 reusable RC8 Imoinu cluster extensions and 1 held item."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    OPTION_ID,
    check_options,
    check_rule_text,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]
RuleField = Literal['text', 'options']


@dataclass(frozen=True)
class ExtensionSpec:
    """One approved RC9 target field paired with its verified RC8 donor."""

    source_rule_id: str
    target_rule_id: str
    field: RuleField
    inventory_index: int
    inventory_status: str
    donor_source: str
    donor_translation: str
    target_source: str
    target_translation: str
    expected_option_ids: tuple[str, ...] = ()

    @property
    def source_key_str(self) -> str:
        return f'rules.csv#{self.source_rule_id}${self.field}'

    @property
    def target_key_str(self) -> str:
        return f'rules.csv#{self.target_rule_id}${self.field}'

    @property
    def source_key(self) -> Key:
        return 'csv', RULES, self.source_key_str

    @property
    def target_key(self) -> Key:
        return 'csv', RULES, self.target_key_str

    def approval(self) -> Approval:
        return Approval(
            key=self.target_key_str,
            rule_id=self.target_rule_id,
            source=self.target_source,
            translation=self.target_translation,
        )


@dataclass(frozen=True)
class HeldReusableSpec:
    """Candidate from reusable_legacy_terms.json rejected for unsafe reuse."""

    target_rule_id: str
    field: RuleField
    claimed_source_rule_id: str
    inventory_index: int
    inventory_status: str
    target_source: str
    reason: str

    @property
    def target_key(self) -> Key:
        return 'csv', RULES, f'rules.csv#{self.target_rule_id}${self.field}'

    @property
    def claimed_source_key(self) -> Key:
        return 'csv', RULES, f'rules.csv#{self.claimed_source_rule_id}${self.field}'


SALUTE_TEXT_EN = (
    '"A pathetic attempt to ingratiate yourself after your previous blunder. '
    'Your ruse wouldn\'t work on a child." Her eyes narrow.\n\n'
    '"Tell me, are you another freelancer hired by my grandmother to come '
    'admonish me? Tell her she\'s wasted her credits."'
)
SALUTE_TEXT_ZH = (
    '"在搞砸了之后，现在又想讨好我，真是可悲的尝试。你这套把戏连小孩子都骗不了。" '
    '她眯起了眼睛。\n\n'
    '"告诉我，你也是我祖母雇来训诫我的自由佣兵吗？转告她，她的星币白花了。"'
)
SALUTE_OPTS_EN = (
    'imoinuKato_sayMother:"I truly have no idea what you\'re talking about."\n'
    'imoinuKato_sayMotherB:"Are you telling me I could have been paid for this?"'
)
SALUTE_OPTS_ZH = (
    'imoinuKato_sayMother:"我真的不明白你在说什么。"\n'
    'imoinuKato_sayMotherB:"你是说我本可以为此拿到报酬？"'
)

NODS_EN = 'She nods.'
NODS_ZH = '她点了点头。'

CONTINUE_DONOR_ID = 'ImoinuUmbraMacarioHubSelA'
CONTINUE_DONOR_EN = 'imoinuUmbra_sayAndrada4b:Continue'
CONTINUE_DONOR_ZH = 'imoinuUmbra_sayAndrada4b:继续'

CUT_DONOR_ID = 'sdtuUmbraImoinu3b'
CUT_EN = 'cutCommLink:Cut the comm link'
CUT_ZH = 'cutCommLink:切断通讯链接'

# Note: convOptionLeave$options carries "100:cutCommLink:Cut the comm link" with
# PopulateOptions + SetShortcut; sdtuUmbraImoinu3b$options is the exact byte-for-byte
# DialogOptionSelected cell in the Imoinu/Umbra cluster.
CONV_OPTION_LEAVE_EN = '100:cutCommLink:Cut the comm link'
CONV_OPTION_LEAVE_ZH = '100:cutCommLink:切断通讯链接'

SPECS: tuple[ExtensionSpec, ...] = (
    ExtensionSpec(
        source_rule_id='ImoinuKantoUmbraSaluteLiar',
        target_rule_id='ImoinuKantoUmbraSaluteLiarB',
        field='text',
        inventory_index=11309,
        inventory_status='same_key_same_source_candidate',
        donor_source=SALUTE_TEXT_EN,
        donor_translation=SALUTE_TEXT_ZH,
        target_source=SALUTE_TEXT_EN,
        target_translation=SALUTE_TEXT_ZH,
    ),
    ExtensionSpec(
        source_rule_id='ImoinuKantoUmbraSaluteLiar',
        target_rule_id='ImoinuKantoUmbraSaluteLiarB',
        field='options',
        inventory_index=11310,
        inventory_status='review_rule_action_or_markup',
        donor_source=SALUTE_OPTS_EN,
        donor_translation=SALUTE_OPTS_ZH,
        target_source=SALUTE_OPTS_EN,
        target_translation=SALUTE_OPTS_ZH,
        expected_option_ids=('imoinuKato_sayMother', 'imoinuKato_sayMotherB'),
    ),
    ExtensionSpec(
        source_rule_id='imoinuUmbraGoBackB',
        target_rule_id='imoinuUmbraOfferHelpDoneCheckA',
        field='text',
        inventory_index=11357,
        inventory_status='same_key_same_source_candidate',
        donor_source=NODS_EN,
        donor_translation=NODS_ZH,
        target_source=NODS_EN,
        target_translation=NODS_ZH,
    ),
    ExtensionSpec(
        source_rule_id='imoinuUmbraGoBackB',
        target_rule_id='imoinuUmbraOfferHelpDoneCheckC',
        field='text',
        inventory_index=11357,
        inventory_status='same_key_same_source_candidate',
        donor_source=NODS_EN,
        donor_translation=NODS_ZH,
        target_source=NODS_EN,
        target_translation=NODS_ZH,
    ),
    ExtensionSpec(
        source_rule_id=CONTINUE_DONOR_ID,
        target_rule_id='imoinuUmbraOfferHelpDoneCheckB',
        field='options',
        inventory_index=11270,
        inventory_status='review_rule_action_or_markup',
        donor_source=CONTINUE_DONOR_EN,
        donor_translation=CONTINUE_DONOR_ZH,
        target_source='imoinuUmbra_offerHelpDoneCheck2:Continue',
        target_translation='imoinuUmbra_offerHelpDoneCheck2:继续',
        expected_option_ids=('imoinuUmbra_offerHelpDoneCheck2',),
    ),
    ExtensionSpec(
        source_rule_id=CONTINUE_DONOR_ID,
        target_rule_id='imoinuUmbraOfferHelpDoneCheckD',
        field='options',
        inventory_index=11270,
        inventory_status='review_rule_action_or_markup',
        donor_source=CONTINUE_DONOR_EN,
        donor_translation=CONTINUE_DONOR_ZH,
        target_source='imoinuUmbra_offerHelpDoneCheck2:Continue',
        target_translation='imoinuUmbra_offerHelpDoneCheck2:继续',
        expected_option_ids=('imoinuUmbra_offerHelpDoneCheck2',),
    ),
    ExtensionSpec(
        source_rule_id=CONTINUE_DONOR_ID,
        target_rule_id='ImoinuUmbraOfferHelpDoneCheck2',
        field='options',
        inventory_index=11270,
        inventory_status='review_rule_action_or_markup',
        donor_source=CONTINUE_DONOR_EN,
        donor_translation=CONTINUE_DONOR_ZH,
        target_source='imoinuUmbra_offerHelpDone2:Continue',
        target_translation='imoinuUmbra_offerHelpDone2:继续',
        expected_option_ids=('imoinuUmbra_offerHelpDone2',),
    ),
    ExtensionSpec(
        source_rule_id=CONTINUE_DONOR_ID,
        target_rule_id='ImoinuUmbOfferHelpDoneCheck2during',
        field='options',
        inventory_index=11270,
        inventory_status='review_rule_action_or_markup',
        donor_source=CONTINUE_DONOR_EN,
        donor_translation=CONTINUE_DONOR_ZH,
        target_source='imoinuUmbra_offerHelpDone2:Continue',
        target_translation='imoinuUmbra_offerHelpDone2:继续',
        expected_option_ids=('imoinuUmbra_offerHelpDone2',),
    ),
    ExtensionSpec(
        source_rule_id=CUT_DONOR_ID,
        target_rule_id='imoinuUmbraOfferHelpAllDone3a',
        field='options',
        inventory_index=10842,
        inventory_status='review_rule_action_or_markup',
        donor_source=CUT_EN,
        donor_translation=CUT_ZH,
        target_source=CUT_EN,
        target_translation=CUT_ZH,
        expected_option_ids=('cutCommLink',),
    ),
    ExtensionSpec(
        source_rule_id=CUT_DONOR_ID,
        target_rule_id='imoinuUmbraOfferHelpAllDone3b',
        field='options',
        inventory_index=10842,
        inventory_status='review_rule_action_or_markup',
        donor_source=CUT_EN,
        donor_translation=CUT_ZH,
        target_source=CUT_EN,
        target_translation=CUT_ZH,
        expected_option_ids=('cutCommLink',),
    ),
)

HELD_REUSABLE_ITEM = HeldReusableSpec(
    target_rule_id='imoinuARCofferBack',
    field='options',
    claimed_source_rule_id='imoinuUmbraOfferHelp',
    inventory_index=11365,
    inventory_status='changed_source',
    target_source='imoinuUmbra_offerHelpDoneCheck:"Maybe another time."',
    reason=(
        '声明源键 rules.csv#imoinuUmbraOfferHelp$options 在 RC9 已清空'
        '（changed_source）且未持 verified_write 回执（pending），'
        'RC8 原 4 行选项已拆分并变更动作 ID'
        '（imoinuUmbra_offerHelpBack -> imoinuUmbra_offerHelpDoneCheck），'
        '禁止无回执复用；保留英文供主线程另送审。'
    ),
)

HELD_KEYS: tuple[Key, ...] = (HELD_REUSABLE_ITEM.target_key,)


def _build_extended() -> dict[Key, tuple[Key, ...]]:
    grouped: dict[Key, list[Key]] = defaultdict(list)
    for spec in SPECS:
        grouped[spec.source_key].append(spec.target_key)
    return {source: tuple(targets) for source, targets in grouped.items()}


EXTENDED: dict[Key, tuple[Key, ...]] = _build_extended()
SOURCE_KEYS: tuple[Key, ...] = tuple(EXTENDED)
TARGET_KEYS: tuple[Key, ...] = tuple(spec.target_key for spec in SPECS)

CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')

OFFER_CHECK_BUCKET: tuple[str, ...] = (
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
)

OPTION_BUCKETS: dict[str, tuple[str, ...]] = {
    'imoinuKato_saySalute': (
        'ImoinuKantoUmbraSaluteLiar',
        'ImoinuKantoUmbraSaluteLiarB',
        'ImoinuKatoUmbraSalute1',
    ),
    'imoinuKato_sayMother': (
        'ImoinuKantoUmbraMother1liar',
        'ImoinuKantoUmbraMother1',
    ),
    'imoinuKato_sayMotherB': ('ImoinuKantoUmbraMother1b',),
    'imoinuUmbra_offerHelpDoneCheck': (
        'imoinuUmbraOfferHelpDoneCheckA',
        'imoinuUmbraOfferHelpDoneCheckB',
        'imoinuUmbraOfferHelpDoneCheckC',
        'imoinuUmbraOfferHelpDoneCheckD',
    ),
    'imoinuUmbra_offerHelpDoneCheck2': (
        'ImoinuUmbraOfferHelpDoneCheck2',
        'ImoinuUmbOfferHelpDoneCheck2during',
    ),
    'imoinuUmbra_offerHelpDone2': (
        'imoinuUmbraOfferHelpAllDone2',
        'imoinuUmbraOfferHelpAllDone2during',
    ),
    'imoinuUmbra_offerHelpDone3a': ('imoinuUmbraOfferHelpAllDone3a',),
    'imoinuUmbra_offerHelpDone3b': ('imoinuUmbraOfferHelpAllDone3b',),
}

# Target rules' non-target display fields (must stay untouched RC9 English here).
UNTOUCHED_TARGET_SIBLING_FIELDS: dict[tuple[str, str], str] = {
    ('imoinuUmbraOfferHelpDoneCheckB', 'text'): (
        'She pauses for a moment, self-conscious.'
    ),
    ('imoinuUmbraOfferHelpDoneCheckD', 'text'): (
        'She pauses for a moment, self-conscious.'
    ),
    ('ImoinuUmbraOfferHelpDoneCheck2', 'text'): (
        '"You\'ve been an invaluable help to the resistance," she says, '
        '"but there\'s not much more you can do for us on Umbra."\n\n'
        '"If you can use any of your influence, your abilities, to advance the cause '
        'through other contacts, organizations..."\n\n'
        '"As for me, I\'ve got work to do. She looks grimly determined, despite her '
        'youth. "The general uprising of the United Front isn\'t going to launch '
        'itself!"'
    ),
    ('ImoinuUmbOfferHelpDoneCheck2during', 'text'): (
        '"You\'re an invaluable help to the resistance," she says, '
        '"but there\'s not much more you can do for us on Umbra."\n\n'
        '"If you can use any of your influence, your abilities, to fight for the '
        'uprising through other contacts, organizations..."\n\n'
        '"As for me, I\'ve got work to do. She looks grimly determined, despite her '
        'youth. "This war for liberation from the tyrrany of Andradas isn\'t going '
        'to fight itself."'
    ),
    ('imoinuUmbraOfferHelpAllDone3a', 'text'): 'She nods.\n\n"Until then."',
    ('imoinuUmbraOfferHelpAllDone3b', 'text'): 'She smiles.\n\n"Death to Andradas!"',
}

WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'ImoinuKantoUmbraSaluteLiar': {
        'id': 'ImoinuKantoUmbraSaluteLiar',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == imoinuKato_saySalute\n$player.sdtu_liedToImoinuAboutAgent'
        ),
        'script': '$judged = true\nAdjustRepActivePerson INHOSPITABLE -1',
    },
    'ImoinuKantoUmbraSaluteLiarB': {
        'id': 'ImoinuKantoUmbraSaluteLiarB',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuKato_saySalute\n$liedAboutSDTUagent',
        'script': '$judged = true\nAdjustRepActivePerson INHOSPITABLE -1',
        'notes': '',
    },
    'ImoinuKatoUmbraSalute1': {
        'id': 'ImoinuKatoUmbraSalute1',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuKato_saySalute',
        'script': (
            '$judged = true\n'
            '$expressedSupport = true\n'
            'AdjustRepActivePerson COOPERATIVE 3'
        ),
    },
    'ImoinuKantoUmbraMother1b': {
        'id': 'ImoinuKantoUmbraMother1b',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuKato_sayMotherB',
        'script': '$option = imoinuKato_sayMother 0\nFireBest DialogOptionSelected',
    },
    'sdtuUmbraTrickVIPwarned2': {
        'id': 'sdtuUmbraTrickVIPwarned2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_umbraTrickVIPwarned2',
        'script': (
            '$liedAboutSDTUagent = true\n'
            'AdjustRepActivePerson INHOSPITABLE -10\n'
            '$ignorePlayerCommRequests = true 3\n'
            'EndConversation\n'
            'ShowDefaultVisual'
        ),
    },
    'imoinuUmbraGoBackB': {
        'id': 'imoinuUmbraGoBackB',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_goBack\n$player.offeredHelpUmbraARC',
        'script': 'FireAll PopulateOptions',
        'options': '',
    },
    'ImoinuUmbraMacarioHubSelA': {
        'id': 'ImoinuUmbraMacarioHubSelA',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_macarioHubSelA',
        'script': '',
    },
    'sdtuUmbraImoinu3b': {
        'id': 'sdtuUmbraImoinu3b',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtuUmbra_imoinu3b',
        'script': '',
    },
    'imoinuUmbraOfferHelp': {
        'id': 'imoinuUmbraOfferHelp',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelp\n$expressedSupport',
        'script': 'FireAll ImoinuOfferAcknowledge\nFireAll ImoinuKatoOfferCheck',
        'options': '',
    },
    'imoinuARCofferBack': {
        'id': 'imoinuARCofferBack',
        'trigger': 'ImoinuKatoOfferCheck',
        'conditions': '',
        'script': '',
        'text': '',
        'options': HELD_REUSABLE_ITEM.target_source,
        'notes': '',
    },
    'imoinuUmbraOfferHelpDoneCheckA': {
        'id': 'imoinuUmbraOfferHelpDoneCheckA',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelpDoneCheck',
        'script': 'FireAll PopulateOptions',
        'options': '',
        'notes': '',
    },
    'imoinuUmbraOfferHelpDoneCheckB': {
        'id': 'imoinuUmbraOfferHelpDoneCheckB',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == imoinuUmbra_offerHelpDoneCheck\n'
            '$global.sdse_playerGaveWeaponsARC\n'
            '$global.sdse_playerGaveFuelARC\n'
            '$global.sdse_playerGaveSuppliesARC'
        ),
        'script': '',
        'notes': '',
    },
    'imoinuUmbraOfferHelpDoneCheckC': {
        'id': 'imoinuUmbraOfferHelpDoneCheckC',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == imoinuUmbra_offerHelpDoneCheck\n$global.askoniaStandoff'
        ),
        'script': 'SDR_CMD updateARCeffects\nFireAll PopulateOptions',
        'options': '',
        'notes': '',
    },
    'imoinuUmbraOfferHelpDoneCheckD': {
        'id': 'imoinuUmbraOfferHelpDoneCheckD',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == imoinuUmbra_offerHelpDoneCheck\n'
            '$global.sdse_playerGaveWeaponsARC\n'
            '$global.sdse_playerGaveFuelARC\n'
            '$global.sdse_playerGaveSuppliesARC\n'
            '$global.askoniaStandoff'
        ),
        'script': 'SDR_CMD updateARCeffect\n',
        'notes': '',
    },
    'ImoinuUmbraOfferHelpDoneCheck2': {
        'id': 'ImoinuUmbraOfferHelpDoneCheck2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelpDoneCheck2',
        'script': '',
        'notes': '',
    },
    'ImoinuUmbOfferHelpDoneCheck2during': {
        'id': 'ImoinuUmbOfferHelpDoneCheck2during',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == imoinuUmbra_offerHelpDoneCheck2\n$global.sdse_hectorDeclared'
        ),
        'script': '',
        'notes': '',
    },
    'imoinuUmbraOfferHelpAllDone2': {
        'id': 'imoinuUmbraOfferHelpAllDone2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelpDone2',
        'script': '$player.imoinuCalledComrade = true',
        'options': (
            "imoinuUmbra_offerHelpDone3a:\"You're welcome. I'll be watching for "
            'those fireworks."\n'
            'imoinuUmbra_offerHelpDone3b:"Death to Andrada, comrade."'
        ),
    },
    'imoinuUmbraOfferHelpAllDone2during': {
        'id': 'imoinuUmbraOfferHelpAllDone2during',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelpDone2\n$global.askoniaStandoff',
        'script': '$player.imoinuCalledComrade = true',
        'options': (
            "imoinuUmbra_offerHelpDone3a:\"You're welcome. I'll be watching for "
            'those fireworks."\n'
            'imoinuUmbra_offerHelpDone3b:"Death to Andradas, comrade."'
        ),
    },
    'imoinuUmbraOfferHelpAllDone3a': {
        'id': 'imoinuUmbraOfferHelpAllDone3a',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelpDone3a',
        'script': 'AdjustRepActivePerson FRIENDLY 1',
        'notes': '',
    },
    'imoinuUmbraOfferHelpAllDone3b': {
        'id': 'imoinuUmbraOfferHelpAllDone3b',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == imoinuUmbra_offerHelpDone3b',
        'script': 'AdjustRepActivePerson FRIENDLY 3',
        'notes': '',
    },
    'convEnd': {
        'id': 'convEnd',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == cutCommLink',
        'script': 'ShowDefaultVisual\nEndConversation',
        'options': '',
    },
    'convOptionLeave': {
        'id': 'convOptionLeave',
        'trigger': 'PopulateOptions',
        'conditions': '$isPerson\n!$cutCommLinkPolite',
        'script': 'SetShortcut cutCommLink "ESCAPE"',
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def approvals_by_column() -> dict[RuleField, list[Approval]]:
    grouped: dict[RuleField, list[Approval]] = {'text': [], 'options': []}
    for spec in SPECS:
        grouped[spec.field].append(spec.approval())
    return grouped


def _check_translated_value(spec: ExtensionSpec, value: str) -> None:
    if spec.field == 'text':
        require(
            not check_rule_text(spec.target_source, value),
            f'{spec.target_key_str}: 正文未通过标记/变量守卫',
        )
        return
    require(
        not check_options(spec.target_source, value),
        f'{spec.target_key_str}: 选项未通过 ID/优先级/结构守卫',
    )
    lines = value.splitlines()
    parsed = tuple(line.split(':', 1)[0] for line in lines)
    require(
        len(lines) == len(spec.expected_option_ids)
        and parsed == spec.expected_option_ids
        and len(set(parsed)) == len(parsed)
        and all(OPTION_ID.fullmatch(oid) for oid in parsed),
        f'{spec.target_key_str}: 选项存在重复 ID、前缀漂移或行数不符',
    )


def _verify_witness_and_buckets(
    label: str, rows: Mapping[str, Mapping[str, str]]
) -> None:
    offer_bucket = tuple(
        rid for rid, row in rows.items() if row.get('trigger') == 'ImoinuKatoOfferCheck'
    )
    require(
        offer_bucket == OFFER_CHECK_BUCKET,
        f'{label}: ImoinuKatoOfferCheck 触发桶成员或顺序漂移：{offer_bucket}',
    )
    for opt_id, expected_bucket in OPTION_BUCKETS.items():
        actual = tuple(
            rid
            for rid, row in rows.items()
            if row.get('trigger') == 'DialogOptionSelected'
            and f'$option == {opt_id}' in row.get('conditions', '').splitlines()
        )
        require(
            actual == expected_bucket,
            f'{label}: $option == {opt_id} 派发桶偏离预期：{actual}',
        )

    for rid, expected in WITNESS_CONTROLS.items():
        row = rows.get(rid)
        require(row is not None, f'{label}: 缺少见证规则 {rid}')
        assert row is not None
        for field, value in expected.items():
            require(
                row.get(field) == value,
                f'{label}: {rid}.{field} 见证字段发生漂移',
            )

    for (rid, field), expected in UNTOUCHED_TARGET_SIBLING_FIELDS.items():
        require(
            rows[rid].get(field) == expected,
            f'{label}: 目标规则相邻显示字段 {rid}.{field} 意外变化',
        )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Confirm exact RC8 donor sources/translations, held item, and RC9 controls."""
    for target_rid in {spec.target_rule_id for spec in SPECS} | {
        HELD_REUSABLE_ITEM.target_rule_id
    }:
        require(
            target_rid not in original and target_rid not in localization,
            f'{target_rid} 不得在 RC8 原版或旧译中存在',
        )

    for spec in SPECS:
        src_rid, tgt_rid, field = (
            spec.source_rule_id,
            spec.target_rule_id,
            spec.field,
        )
        require(
            src_rid in original and src_rid in localization and src_rid in stock,
            f'缺少源规则 {src_rid}',
        )
        require(tgt_rid in stock, f'RC9 原版缺少目标规则 {tgt_rid}')
        require(
            original[src_rid].get(field) == spec.donor_source
            and localization[src_rid].get(field) == spec.donor_translation
            and stock[src_rid].get(field) == spec.donor_source
            and stock[tgt_rid].get(field) == spec.target_source,
            f'{spec.source_key_str} -> {spec.target_key_str} 原文或旧译与见证不符',
        )
        if field == 'text':
            require(
                spec.donor_source == spec.target_source
                and spec.donor_translation == spec.target_translation,
                f'{spec.target_key_str}: 正文扩展不允许改词',
            )
        else:
            src_labels = [
                line.rsplit(':', 1)[1] for line in spec.donor_source.splitlines()
            ]
            tgt_labels = [
                line.rsplit(':', 1)[1] for line in spec.target_source.splitlines()
            ]
            zh_src_labels = [
                line.rsplit(':', 1)[1] for line in spec.donor_translation.splitlines()
            ]
            zh_tgt_labels = [
                line.rsplit(':', 1)[1] for line in spec.target_translation.splitlines()
            ]
            require(
                src_labels == tgt_labels and zh_src_labels == zh_tgt_labels,
                f'{spec.target_key_str}: 选项标签与 RC8 源译不一致',
            )
        _check_translated_value(spec, spec.target_translation)

    # Confirm the held item's claimed RC8 source was emptied/changed in RC9.
    held_src = HELD_REUSABLE_ITEM.claimed_source_rule_id
    require(
        held_src in original
        and held_src in localization
        and stock.get(held_src, {}).get('options') == ''
        and original[held_src]
        .get('options', '')
        .endswith('imoinuUmbra_offerHelpBack:"Maybe another time."'),
        f'{held_src}$options 现状与留审见证不符',
    )

    _verify_witness_and_buckets('RC9 原版', stock)

    same_nods = tuple(rid for rid, row in stock.items() if row.get('text') == NODS_EN)
    require(
        same_nods
        == (
            'imoinuUmbraGoBackB',
            'imoinuUmbraOfferHelpDoneCheckA',
            'imoinuUmbraOfferHelpDoneCheckC',
        ),
        f'RC9 原版同文 "She nods." 规则集合偏离预期：{same_nods}',
    )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Audit hook for the 10 approved Imoinu extensions and 1 held item."""
    present = receipts.intersection(TARGET_KEYS)
    require(
        len(present) in (0, len(TARGET_KEYS)),
        'Imoinu 扩展目标十个回执必须同时存在或同时缺席',
    )
    require(
        not (receipts & set(HELD_KEYS))
        and HELD_REUSABLE_ITEM.claimed_source_key not in receipts,
        'imoinuARCofferBack$options 与无回执源 imoinuUmbraOfferHelp$options '
        '不得持有写入回执',
    )

    ordered_keys = list(inventory)
    held_entry = inventory.get(HELD_REUSABLE_ITEM.claimed_source_key)
    require(
        held_entry is not None
        and ordered_keys[HELD_REUSABLE_ITEM.inventory_index]
        == HELD_REUSABLE_ITEM.claimed_source_key
        and held_entry.status == HELD_REUSABLE_ITEM.inventory_status
        and (held_entry.target or '') == '',
        'imoinuUmbraOfferHelp$options 盘点记录不再为无目标 changed_source',
    )
    require(
        HELD_REUSABLE_ITEM.target_key not in inventory,
        f'{HELD_REUSABLE_ITEM.target_key} 不得出现在旧版盘点中',
    )

    for spec in SPECS:
        entry = inventory.get(spec.source_key)
        require(entry is not None, f'盘点缺少旧键：{spec.source_key}')
        assert entry is not None
        require(
            ordered_keys[spec.inventory_index] == spec.source_key,
            f'盘点索引 #{spec.inventory_index} 与源键 {spec.source_key_str} 不匹配',
        )
        require(
            entry.status == spec.inventory_status
            and normalize(entry.source) == spec.donor_source
            and normalize(entry.translation) == spec.donor_translation
            and normalize(entry.target or '') == spec.donor_source,
            f'{spec.source_key_str}: 盘点记录与原值/旧译不符',
        )
        require(
            spec.target_key not in inventory,
            f'{spec.target_key_str} 不得直接出现在旧版盘点中',
        )
        require(
            spec.source_key in receipts,
            f'旧键 {spec.source_key_str} 缺少既有写入回执',
        )

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        _verify_witness_and_buckets(label, rows)
    require(
        stock['convOptionLeave'].get('options') == CONV_OPTION_LEAVE_EN
        and overlay['convOptionLeave'].get('options') == CONV_OPTION_LEAVE_ZH,
        'convOptionLeave.options 在原版或隔离层发生漂移',
    )

    for spec in SPECS:
        src_rid, tgt_rid, field = (
            spec.source_rule_id,
            spec.target_rule_id,
            spec.field,
        )
        require(
            stock[src_rid].get(field) == spec.donor_source
            and overlay[src_rid].get(field) == spec.donor_translation,
            f'{spec.source_key_str} 原文或隔离层译文漂移',
        )
        require(
            stock[tgt_rid].get(field) == spec.target_source,
            f'{spec.target_key_str} 原版字段偏离见证',
        )
        expected_overlay = (
            spec.target_translation
            if spec.target_key in receipts
            else spec.target_source
        )
        require(
            overlay[tgt_rid].get(field) == expected_overlay,
            f'{spec.target_key_str} 隔离层内容与回执状态不符',
        )
        if spec.target_key in receipts:
            _check_translated_value(spec, expected_overlay)

    target_rids = {spec.target_rule_id for spec in SPECS} | {
        HELD_REUSABLE_ITEM.target_rule_id
    }
    for rid in target_rids:
        s_row, o_row = stock[rid], overlay[rid]
        require(s_row.keys() == o_row.keys(), f'{rid} 列集合发生漂移')
        allowed_fields = {spec.field for spec in SPECS if spec.target_rule_id == rid}
        for field in s_row:
            if field not in allowed_fields:
                require(
                    s_row.get(field) == o_row.get(field),
                    f'{rid}.{field} 非目标字段发生变化',
                )

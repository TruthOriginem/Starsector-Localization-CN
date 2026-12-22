"""Hold guards and mechanical-substitution witnesses for #7370/#7373."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
)

Key = tuple[str, str, str]

RULE_FIELDS: tuple[str, ...] = (
    'id',
    'trigger',
    'conditions',
    'script',
    'text',
    'options',
    'notes',
)
CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'script')

PITCH_RULE_ID = 'asebScholarshipPitch'
PITCH_AGAIN_RULE_ID = 'asebScholarshipPitchAgainSel'
PITCH_OPTION_ID = 'aseb_scholarShipPitch'
CRED_CHECK_TRIGGER = 'ASEBscholarshipCredCheck'

ENTRY_OPTION_RULES: tuple[str, ...] = (
    'asebScholarshipHeardAbout',
    'asebScholarshipNotHeardYet',
    'asebScholarshipPitchAgain',
)
OUTCOME_RULES: tuple[str, ...] = (
    'asebScholarship100k',
    'asebScholarship200k',
    'asebScholarship500k',
    'asebScholarshipBack',
)
CRED_CHECK_RULES: tuple[str, ...] = (
    'asebScholarshipCredCheck1',
    'asebScholarshipCredCheck2',
    'asebScholarshipCredCheck3',
)

HOLD_REASON = (
    'RC9 将 $player.credits credits 改为 $player.creditsStrC（正式 Jar 实测返回 '
    'DGS+"¢"），且同行 Highlight 改为 Highlight "100,000" "$player.creditsStrC"；'
    '仅作机械变量/单位替换（$player.credits 星币 -> $player.creditsStrC）会得到 '
    '“你目前持有 $player.creditsStrC。”，经正式 Jar 原生 oO0o 渲染器实测，紧邻'
    '中文句号导致高亮丢失（仅命中 ["100,000"]，丢失余额高亮），加花括号触犯 '
    'MARKUP 守卫、句号前加空格违背格式规范、改写为“你有 $player.creditsStrC 可用。”'
    '属新译；故 #7370/#7373 连同 #7369/#7372/#7371/#7374 保持 pending 留审。'
)


@dataclass(frozen=True)
class HeldTextSpec:
    index: int
    rule_id: str
    script_index: int
    options_index: int
    rc8_source: str
    rc8_translation: str
    rc9_target: str
    mechanical_preview: str
    rc8_script: str
    rc8_script_translation: str
    rc9_script: str

    @property
    def text_key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def text_key(self) -> Key:
        return ('csv', RULES, self.text_key_str)

    @property
    def script_key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$script'

    @property
    def script_key(self) -> Key:
        return ('csv', RULES, self.script_key_str)

    @property
    def options_key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$options'

    @property
    def options_key(self) -> Key:
        return ('csv', RULES, self.options_key_str)


SHARED_RC8_OPTIONS = (
    'aseb_scholarship100k:"I\'ll give 100,000 credits. For our future."\n'
    'aseb_scholarship200k:"Double it, 200,000 credits."\n'
    'aseb_scholarship500k:"Can you do 500,000 credits?"\n'
    'aseb_scholarshipBack:"Ah, interesting. Perhaps another time?"'
)
SHARED_RC8_OPTIONS_ZH = (
    'aseb_scholarship100k:"我将捐赠 100,000 星币}，为了我们的未来。"\n'
    'aseb_scholarship200k:"翻一倍吧，200,000 星币}。"\n'
    'aseb_scholarship500k:"500,000 星币 可以吗？"\n'
    'aseb_scholarshipBack:"啊，有意思，也许下次吧？"'
)

HELD_TEXT_SPECS: tuple[HeldTextSpec, ...] = (
    HeldTextSpec(
        index=7370,
        rule_id=PITCH_RULE_ID,
        script_index=7369,
        options_index=7371,
        rc8_source=(
            '"What a wonderful idea, captain!" Sebestyen starts tapping away at his '
            'terminal, pulling up forms.\n\n'
            '"I feel, um, personally," he says, "that giving a chance to the '
            'brilliant up-and-coming minds of the next generation is perhaps the '
            'noblest thing someone of means can do to contribute to, to you know. '
            'Our future?"\n\n'
            'He clears his throat.\n\n'
            '"So, it\'s only really worth doing if we can put at least 100,000 '
            'credits into a trust..." He watches through the link to see how you '
            'react.\n\n'
            'You have $player.credits credits available.'
        ),
        rc8_translation=(
            '"绝妙的主意，舰长！" Sebestyen 开始敲击终端以调取表格。\n\n'
            '"我个人，呃，认为，" 他说道，"给予下一代杰出的新锐人才以机会，'
            '或许是富有者能为，你知道的，我们的未来所作的最高尚的贡献？"\n\n'
            '他清了清嗓子。\n\n'
            '"所以，只有当我们能向信托基金注入至少 100,000 星币时，'
            '这件事才真正值得做..." 他透过通讯链接观察着你的反应。\n\n'
            '你目前持有 $player.credits 星币。'
        ),
        rc9_target=(
            '"What a wonderful idea, captain!" Sebestyen starts tapping away at his '
            'terminal, pulling up forms.\n\n'
            '"I feel, um, personally," he says, "that giving a chance to the '
            'brilliant up-and-coming minds of the next generation is perhaps the '
            'noblest thing someone of means can do to contribute to, to you know. '
            'Our future?"\n\n'
            'He clears his throat.\n\n'
            '"So, it\'s only really worth doing if we can put at least 100,000 '
            'credits into a trust..." He watches through the link to see how you '
            'react.\n\n'
            'You have $player.creditsStrC available.'
        ),
        mechanical_preview=(
            '"绝妙的主意，舰长！" Sebestyen 开始敲击终端以调取表格。\n\n'
            '"我个人，呃，认为，" 他说道，"给予下一代杰出的新锐人才以机会，'
            '或许是富有者能为，你知道的，我们的未来所作的最高尚的贡献？"\n\n'
            '他清了清嗓子。\n\n'
            '"所以，只有当我们能向信托基金注入至少 100,000 星币时，'
            '这件事才真正值得做..." 他透过通讯链接观察着你的反应。\n\n'
            '你目前持有 $player.creditsStrC。'
        ),
        rc8_script=(
            '$gotFirstScholarshipPitch = true\n'
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.credits credits"'
        ),
        rc8_script_translation=(
            '$gotFirstScholarshipPitch = true\n'
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.credits 星币"'
        ),
        rc9_script=(
            '$gotFirstScholarshipPitch = true\n'
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.creditsStrC"'
        ),
    ),
    HeldTextSpec(
        index=7373,
        rule_id=PITCH_AGAIN_RULE_ID,
        script_index=7372,
        options_index=7374,
        rc8_source=(
            '"Of course, I\'m more than happy to discuss a scholarship." Sebestyen '
            'starts tapping away at his terminal, pulling up the required forms.\n\n'
            '"You have the chance to provide real opportunities to the up-and-coming '
            'minds of the next generation, a truly noble cause!"\n\n'
            'He clears his throat. "So, um. It\'s only really worth doing if we can '
            'put at least 100,000 credits into a trust..."\n\n'
            'You have $player.credits credits available.'
        ),
        rc8_translation=(
            '"当然，我非常乐意讨论奖学金的事宜。" Sebestyen 开始敲击终端以调取所需'
            '的表格。\n\n'
            '"你有机会为下一代的新锐人才提供真正的机遇，这实在是崇高的事业！"\n\n'
            '他清了清嗓子。"那么，呃，这值得做的前提是我们至少能将 100,000 星币'
            '投入基金..."\n\n'
            '你目前持有 $player.credits 星币。'
        ),
        rc9_target=(
            '"Of course, I\'m more than happy to discuss a scholarship." Sebestyen '
            'starts tapping away at his terminal, pulling up the required forms.\n\n'
            '"You have the chance to provide real opportunities to the up-and-coming '
            'minds of the next generation, a truly noble cause!"\n\n'
            'He clears his throat. "So, um. It\'s only really worth doing if we can '
            'put at least 100,000 credits into a trust..."\n\n'
            'You have $player.creditsStrC available.'
        ),
        mechanical_preview=(
            '"当然，我非常乐意讨论奖学金的事宜。" Sebestyen 开始敲击终端以调取所需'
            '的表格。\n\n'
            '"你有机会为下一代的新锐人才提供真正的机遇，这实在是崇高的事业！"\n\n'
            '他清了清嗓子。"那么，呃，这值得做的前提是我们至少能将 100,000 星币'
            '投入基金..."\n\n'
            '你目前持有 $player.creditsStrC。'
        ),
        rc8_script=(
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.credits credits"'
        ),
        rc8_script_translation=(
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.credits 星币"'
        ),
        rc9_script=(
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.creditsStrC"'
        ),
    ),
)

FORBIDDEN_UNREVIEWED_TEXTS: dict[str, tuple[str, ...]] = {
    spec.rule_id: (
        spec.mechanical_preview,
        spec.mechanical_preview.replace(
            '$player.creditsStrC。', '{$player.creditsStrC}。'
        ),
        spec.mechanical_preview.replace(
            '$player.creditsStrC。', '$player.creditsStrC 。'
        ),
        spec.mechanical_preview.replace(
            '你目前持有 $player.creditsStrC。', '你有 $player.creditsStrC 可用。'
        ),
    )
    for spec in HELD_TEXT_SPECS
}

CRED_CHECK_WITNESSES: dict[str, dict[str, str]] = {
    'asebScholarshipCredCheck1': {
        'id': 'asebScholarshipCredCheck1',
        'trigger': CRED_CHECK_TRIGGER,
        'conditions': '$player.credits < 100000',
        'script': (
            'SetEnabled aseb_scholarship100k false\n'
            'SetTooltip bffi_mmBornBuyerColony "Requires at least 100,000 credits."\n'
            'SetTooltipHighlights "100,000"'
        ),
        'text': '',
        'options': '',
        'notes': '',
    },
    'asebScholarshipCredCheck2': {
        'id': 'asebScholarshipCredCheck2',
        'trigger': CRED_CHECK_TRIGGER,
        'conditions': '$player.credits < 200000',
        'script': (
            'SetEnabled aseb_scholarship200k false\n'
            'SetTooltip bffi_mmBornBuyerColony "Requires at least 200,000 credits."\n'
            'SetTooltipHighlights "200,000 credits"'
        ),
        'text': '',
        'options': '',
        'notes': '',
    },
    'asebScholarshipCredCheck3': {
        'id': 'asebScholarshipCredCheck3',
        'trigger': CRED_CHECK_TRIGGER,
        'conditions': '$player.credits < 500000',
        'script': (
            'SetEnabled aseb_scholarship500k false\n'
            'SetTooltip bffi_mmBornBuyerColony "Requires at least 500,000 credits."\n'
            'SetTooltipHighlights "500,000 credits"'
        ),
        'text': '',
        'options': '',
        'notes': '',
    },
}

CRED_CHECK_ZH_SCRIPTS: dict[str, str] = {
    'asebScholarshipCredCheck1': (
        'SetEnabled aseb_scholarship100k false\n'
        'SetTooltip bffi_mmBornBuyerColony "需要至少 100,000 星币。"\n'
        'SetTooltipHighlights "100,000 星币"'
    ),
    'asebScholarshipCredCheck2': (
        'SetEnabled aseb_scholarship200k false\n'
        'SetTooltip bffi_mmBornBuyerColony "需要至少 200,000 星币。"\n'
        'SetTooltipHighlights "200,000 星币"'
    ),
    'asebScholarshipCredCheck3': (
        'SetEnabled aseb_scholarship500k false\n'
        'SetTooltip bffi_mmBornBuyerColony "需要至少 500,000 星币。"\n'
        'SetTooltipHighlights "500,000 星币"'
    ),
}

ENTRY_CONTROLS: dict[str, dict[str, str]] = {
    'asebScholarshipHeardAbout': {
        'id': 'asebScholarshipHeardAbout',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == sebestyen\n'
            '!$player.askedScholarship\n'
            '!$gotFirstScholarshipPitch\n'
            '!$player.setUpGAscholarship'
        ),
        'script': '',
        'text': '',
        'notes': '',
    },
    'asebScholarshipNotHeardYet': {
        'id': 'asebScholarshipNotHeardYet',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == sebestyen\n'
            '$player.askedScholarship\n'
            '!$gotFirstScholarshipPitch\n'
            '!$player.setUpGAscholarship'
        ),
        'script': '',
        'text': '',
        'notes': '',
    },
    'asebScholarshipPitchAgain': {
        'id': 'asebScholarshipPitchAgain',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == sebestyen\n$gotFirstScholarshipPitch\n!$player.setUpGAscholarship'
        ),
        'script': '',
        'text': '',
        'notes': '',
    },
}

PITCH_CONTROLS: dict[str, dict[str, str]] = {
    PITCH_RULE_ID: {
        'id': PITCH_RULE_ID,
        'trigger': 'DialogOptionSelected',
        'conditions': f'$option == {PITCH_OPTION_ID}',
        'notes': '',
    },
    PITCH_AGAIN_RULE_ID: {
        'id': PITCH_AGAIN_RULE_ID,
        'trigger': 'DialogOptionSelected',
        'conditions': f'$option == {PITCH_OPTION_ID}\n$gotFirstScholarshipPitch',
        'notes': '',
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def mechanical_substitute_text(spec: HeldTextSpec) -> str:
    """Replace `$player.credits 星币` with `$player.creditsStrC`."""
    old_token = '$player.credits 星币'
    new_token = '$player.creditsStrC'
    require(
        spec.rc8_translation.count(old_token) == 1,
        f'#{spec.index} {spec.rule_id}$text: RC8 旧译缺少唯一“{old_token}”',
    )
    candidate = spec.rc8_translation.replace(old_token, new_token, 1)
    require(
        candidate == spec.mechanical_preview,
        f'#{spec.index} {spec.rule_id}$text: 机械替换结果偏离预期预览',
    )
    require(
        check_rule_text(spec.rc9_target, candidate) is None
        and VARIABLE.findall(spec.rc9_target)
        == VARIABLE.findall(candidate)
        == ['$player.creditsStrC'],
        f'#{spec.index} {spec.rule_id}$text: 机械替换未通过正文/变量守卫',
    )
    return candidate


def _option_pitch_bucket(rows: Mapping[str, Mapping[str, str]]) -> tuple[str, ...]:
    return tuple(
        rid
        for rid, row in rows.items()
        if row.get('trigger') == 'DialogOptionSelected'
        and any(
            line.strip() == f'$option == {PITCH_OPTION_ID}'
            for line in row.get('conditions', '').splitlines()
        )
    )


def _cred_check_bucket(rows: Mapping[str, Mapping[str, str]]) -> tuple[str, ...]:
    return tuple(
        rid for rid, row in rows.items() if row.get('trigger') == CRED_CHECK_TRIGGER
    )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Confirm RC8 orig/loc, RC9 stock, controls, buckets, and mechanical previews."""
    all_rules = (
        *ENTRY_OPTION_RULES,
        PITCH_RULE_ID,
        PITCH_AGAIN_RULE_ID,
        *CRED_CHECK_RULES,
        *OUTCOME_RULES,
    )
    for label, rows in (
        ('RC8 原文', original),
        ('RC8 旧译', localization),
        ('RC9 原版', stock),
    ):
        for rid in all_rules:
            require(rid in rows, f'{label}: 缺少规则 {rid}')
        require(
            _option_pitch_bucket(rows) == (PITCH_RULE_ID, PITCH_AGAIN_RULE_ID),
            f'{label}: $option == {PITCH_OPTION_ID} 触发桶成员或顺序漂移',
        )
        require(
            _cred_check_bucket(rows) == CRED_CHECK_RULES,
            f'{label}: {CRED_CHECK_TRIGGER} 触发桶成员或顺序漂移',
        )

    for rid, expected in ENTRY_CONTROLS.items():
        for label, rows in (
            ('RC8 原文', original),
            ('RC8 旧译', localization),
            ('RC9 原版', stock),
        ):
            for field, value in expected.items():
                require(
                    rows[rid].get(field) == value,
                    f'{label}: {rid}.{field} 入口控制偏离见证',
                )
        require(
            original[rid].get('options') == stock[rid].get('options'),
            f'RC8/RC9 {rid}.options 原文变化',
        )

    for spec in HELD_TEXT_SPECS:
        o_row = original[spec.rule_id]
        l_row = localization[spec.rule_id]
        s_row = stock[spec.rule_id]
        for field, value in PITCH_CONTROLS[spec.rule_id].items():
            require(
                o_row.get(field) == value
                and l_row.get(field) == value
                and s_row.get(field) == value,
                f'{spec.rule_id}.{field} 触发/条件/备注偏离见证',
            )
        require(
            o_row.get('script') == spec.rc8_script
            and l_row.get('script') == spec.rc8_script_translation
            and s_row.get('script') == spec.rc9_script,
            f'{spec.rule_id}.script 与 RC8/RC9 见证不符',
        )
        require(
            o_row.get('text') == spec.rc8_source
            and l_row.get('text') == spec.rc8_translation
            and s_row.get('text') == spec.rc9_target,
            f'{spec.rule_id}.text 与 RC8/RC9 见证不符',
        )
        require(
            o_row.get('options') == SHARED_RC8_OPTIONS
            and l_row.get('options') == SHARED_RC8_OPTIONS_ZH
            and s_row.get('options') == SHARED_RC8_OPTIONS,
            f'{spec.rule_id}.options 与 RC8/RC9 见证不符',
        )
        mechanical_substitute_text(spec)

    for rid, expected in CRED_CHECK_WITNESSES.items():
        for label, rows in (('RC8 原文', original), ('RC9 原版', stock)):
            for field, value in expected.items():
                require(
                    rows[rid].get(field) == value,
                    f'{label}: {rid}.{field} 余额门槛见证偏离',
                )
        for field in ('id', 'trigger', 'conditions', 'text', 'options', 'notes'):
            require(
                localization[rid].get(field) == expected[field],
                f'RC8 旧译: {rid}.{field} 余额门槛控制偏离',
            )
        require(
            localization[rid].get('script') == CRED_CHECK_ZH_SCRIPTS[rid],
            f'RC8 旧译: {rid}.script 偏离见证',
        )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Shared-audit guard keeping #7370/#7373 and siblings pending."""
    for spec in HELD_TEXT_SPECS:
        text_entry = inventory.get(spec.text_key)
        require(text_entry is not None, f'盘点缺少目标键：{spec.text_key}')
        assert text_entry is not None
        require(
            text_entry.status == 'changed_source'
            and normalize(text_entry.source) == spec.rc8_source
            and normalize(text_entry.translation) == spec.rc8_translation
            and normalize(text_entry.target or '') == spec.rc9_target,
            f'#{spec.index} {spec.text_key_str}: 盘点记录偏离见证',
        )
        script_entry = inventory.get(spec.script_key)
        require(script_entry is not None, f'盘点缺少脚本键：{spec.script_key}')
        assert script_entry is not None
        require(
            script_entry.status == 'changed_source'
            and normalize(script_entry.source) == spec.rc8_script
            and normalize(script_entry.translation) == spec.rc8_script_translation
            and normalize(script_entry.target or '') == spec.rc9_script,
            f'#{spec.script_index} {spec.script_key_str}: 盘点记录偏离见证',
        )
        opt_entry = inventory.get(spec.options_key)
        require(opt_entry is not None, f'盘点缺少选项键：{spec.options_key}')
        assert opt_entry is not None
        require(
            opt_entry.status == 'review_rule_action_or_markup'
            and normalize(opt_entry.source) == SHARED_RC8_OPTIONS
            and normalize(opt_entry.translation) == SHARED_RC8_OPTIONS_ZH
            and normalize(opt_entry.target or '') == SHARED_RC8_OPTIONS,
            f'#{spec.options_index} {spec.options_key_str}: 盘点记录偏离见证',
        )
        for held_key in (spec.text_key, spec.script_key, spec.options_key):
            require(
                held_key not in receipts,
                f'{held_key[2]} 必须保持 pending 留审，禁止写入回执（{HOLD_REASON}）',
            )

    for rid, expected in CRED_CHECK_WITNESSES.items():
        key: Key = ('csv', RULES, f'rules.csv#{rid}$script')
        entry = inventory.get(key)
        require(entry is not None, f'盘点缺少余额检查键：{key}')
        assert entry is not None
        require(
            entry.status == 'review_rule_action_or_markup'
            and normalize(entry.source) == expected['script']
            and normalize(entry.translation) == CRED_CHECK_ZH_SCRIPTS[rid]
            and normalize(entry.target or '') == expected['script'],
            f'{key[2]}: 盘点记录偏离见证',
        )
        require(
            key not in receipts,
            f'{key[2]} 必须保持 pending 留审，不得写入未核准回执',
        )

    for rid in ENTRY_OPTION_RULES:
        entry_key: Key = ('csv', RULES, f'rules.csv#{rid}$options')
        require(entry_key in receipts, f'入口选项缺少既有回执：{entry_key[2]}')
    for rid in OUTCOME_RULES:
        out_key: Key = ('csv', RULES, f'rules.csv#{rid}$text')
        require(out_key in receipts, f'后继正文缺少既有回执：{out_key[2]}')

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        require(
            _option_pitch_bucket(rows) == (PITCH_RULE_ID, PITCH_AGAIN_RULE_ID),
            f'{label}: $option == {PITCH_OPTION_ID} 触发桶成员或顺序偏离预期',
        )
        require(
            _cred_check_bucket(rows) == CRED_CHECK_RULES,
            f'{label}: {CRED_CHECK_TRIGGER} 触发桶成员或顺序偏离预期',
        )
        for rid, expected in ENTRY_CONTROLS.items():
            row = rows.get(rid)
            require(row is not None, f'{label}: 缺少入口规则 {rid}')
            assert row is not None
            for field, value in expected.items():
                require(
                    row.get(field) == value,
                    f'{label}: {rid}.{field} 控制字段发生漂移',
                )
        for rid, expected in CRED_CHECK_WITNESSES.items():
            row = rows.get(rid)
            require(row is not None, f'{label}: 缺少余额检查规则 {rid}')
            assert row is not None
            for field, value in expected.items():
                require(
                    row.get(field) == value,
                    f'{label}: {rid}.{field} 与 RC9 原版见证不符',
                )

    for spec in HELD_TEXT_SPECS:
        s_row = stock.get(spec.rule_id)
        o_row = overlay.get(spec.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'缺少目标规则：{spec.rule_id}',
        )
        assert s_row is not None and o_row is not None
        require(
            s_row.keys() == o_row.keys(),
            f'{spec.rule_id}: 列集合与 RC9 原版不一致',
        )
        for forbidden in FORBIDDEN_UNREVIEWED_TEXTS[spec.rule_id]:
            require(
                o_row.get('text') != forbidden,
                f'#{spec.index} {spec.rule_id}$text 不得提前写入未过高亮或改写文本',
            )
        for field in RULE_FIELDS:
            require(
                s_row.get(field) == o_row.get(field),
                f'{spec.rule_id}.{field}: 隔离层偏离 RC9 原版（须保持 pending 原样）',
            )

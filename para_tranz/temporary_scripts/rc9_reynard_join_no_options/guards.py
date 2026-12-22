"""Exact source, relocation, held-field, and control guards for Reynard join-no."""

from __future__ import annotations

import zipfile
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import check_options
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

OLD_NO_RULE = 'plReynardHannanJoinSelNo'
OLD_DEV_RULE = 'plReynardHannanJoinSelNoDev'
NEW_NO_MORE_RULE = 'plReynardHannanJoinSelNoMore'
NEW_NO_MORE_DEV_RULE = 'plReynardHannanJoinSelNoMoreDEV'

OLD_NO_OPT_KEY_STR = f'rules.csv#{OLD_NO_RULE}$options'
OLD_DEV_OPT_KEY_STR = f'rules.csv#{OLD_DEV_RULE}$options'
NEW_NO_MORE_OPT_KEY_STR = f'rules.csv#{NEW_NO_MORE_RULE}$options'
NEW_NO_MORE_DEV_OPT_KEY_STR = f'rules.csv#{NEW_NO_MORE_DEV_RULE}$options'

OLD_NO_OPT_KEY: Key = ('csv', RULES, OLD_NO_OPT_KEY_STR)
OLD_DEV_OPT_KEY: Key = ('csv', RULES, OLD_DEV_OPT_KEY_STR)
NEW_NO_MORE_OPT_KEY: Key = ('csv', RULES, NEW_NO_MORE_OPT_KEY_STR)
NEW_NO_MORE_DEV_OPT_KEY: Key = ('csv', RULES, NEW_NO_MORE_DEV_OPT_KEY_STR)

TARGET_KEYS: tuple[Key, Key] = (NEW_NO_MORE_OPT_KEY, NEW_NO_MORE_DEV_OPT_KEY)
OLD_OPTION_KEYS: tuple[Key, Key] = (OLD_NO_OPT_KEY, OLD_DEV_OPT_KEY)

INDEX_NO_OPTIONS = 11581
INDEX_DEV_OPTIONS = 11584

# Four held old keys (#11579..#11583) plus Continue on plReynardHannanJoinSelNo.
HELD_INVENTORY_SPECS: tuple[tuple[int, str, str, str], ...] = (
    (
        11579,
        f'rules.csv#{OLD_NO_RULE}$script',
        'changed_source',
        'RC8 旧译将 "at least 3 colonies total" 误译为 '
        '"同时拥有一个4级与一个3级殖民地" 且多出句号，语义不合格',
    ),
    (
        11580,
        f'rules.csv#{OLD_NO_RULE}$text',
        'changed_source',
        'RC9 将 "And pauses." 独立成段并将第 3 段迁出，'
        'RC8 旧译首段连写且整格不可原样拆分复用',
    ),
    (
        11582,
        f'rules.csv#{OLD_DEV_RULE}$script',
        'missing_key',
        'RC8 Dev 原文与旧译均为 "size 4 and a size 3 colony"（4级与3级），'
        '且 RC9 新增 SetOptionColor，语义不合格',
    ),
    (
        11583,
        f'rules.csv#{OLD_DEV_RULE}$text',
        'missing_key',
        'RC8 3 段正文与 RC9 第 3 段存在词序差异且仅能整格对账，'
        '不得切出第 3 段而留空前两段',
    ),
)

HELD_SCRIPT_AND_TEXT_TARGETS: tuple[tuple[str, str], ...] = (
    (OLD_NO_RULE, 'script'),
    (OLD_NO_RULE, 'text'),
    (OLD_NO_RULE, 'options'),
    (NEW_NO_MORE_RULE, 'script'),
    (NEW_NO_MORE_RULE, 'text'),
    (NEW_NO_MORE_DEV_RULE, 'script'),
    (NEW_NO_MORE_DEV_RULE, 'text'),
)

STOCK_NO_MORE_OPTIONS = (
    'cutCommLinkNoText2:Slam the comms off\ncutCommLinkNoText:Cut the comm link'
)
ZH_NO_MORE_OPTIONS = 'cutCommLinkNoText2:猛然切断通讯\ncutCommLinkNoText:切断通讯链接'

RC8_DEV_OPTIONS_EN = (
    'devReynardUseBrainWave:DEV Use mind powers to make him let you into the League\n'
    'cutCommLinkNoText2:Slam the comms off\n'
    'cutCommLinkNoText:Cut the comm link'
)
RC8_DEV_OPTIONS_ZH = (
    'devReynardUseBrainWave:DEV 使用灵能操纵他允许你加入联盟\n'
    'cutCommLinkNoText2:猛然切断通讯\n'
    'cutCommLinkNoText:切断通讯链接'
)
DEV_PRIORITY_PREFIX = '80:'
STOCK_NO_MORE_DEV_OPTIONS = DEV_PRIORITY_PREFIX + RC8_DEV_OPTIONS_EN
ZH_NO_MORE_DEV_OPTIONS = DEV_PRIORITY_PREFIX + RC8_DEV_OPTIONS_ZH

RC8_NO_SCRIPT_EN = (
    'ShowDefaultVisual\n'
    'AddTextSmall "Joining the Persean League requires at least a size 5 colony, '
    'or a size 4 colony and at least 3 colonies total, and also requires never '
    'having committed any atrocities against the Persean League" highlight'
)
RC8_NO_SCRIPT_ZH = (
    'ShowDefaultVisual\n'
    'AddTextSmall "加入 英仙座联盟 需要治下至少有一个5级殖民地，'
    '或是同时拥有一个4级与一个3级殖民地，'
    '同时也需要未对 英仙座联盟 犯下任何罪行。" highlight'
)
RC8_DEV_SCRIPT_EN = (
    'ShowDefaultVisual\n'
    'AddTextSmall "Joining the Persean League requires at least a size 5 colony, '
    'or a size 4 and a size 3 colony, and also requires never having committed '
    'any atrocities against the Persean League" highlight'
)
RC8_DEV_SCRIPT_ZH = (
    'ShowDefaultVisual\n'
    'AddTextSmall "加入 英仙座联盟 需要治下至少有一个 5 级殖民地，'
    '或是同时拥有一个 4 级与一个 3 级殖民地，'
    '同时也需要未对 英仙座联盟 犯下任何罪行" highlight'
)
RC9_NO_MORE_SCRIPT = RC8_NO_SCRIPT_EN
RC9_NO_MORE_DEV_SCRIPT = (
    RC9_NO_MORE_SCRIPT + '\nSetOptionColor devReynardUseBrainWave gray'
)

RC8_NO_TEXT_P1 = (
    'He laughs as if at some private joke then moves to close the comm link. '
    'And pauses.'
)
RC8_NO_TEXT_P2 = (
    '"Oh, you were serious?" He starts to shake his head, suppressing a smile. '
    'But not quite succeeding, because he wants you to see it. "That\'s even better."'
)
RC8_DEV_TEXT_P2 = (
    '"Oh, you were serious?" He starts to shake his head, suppressing a smile. '
    'But not quite succeeding; and only because he wants you to see it. '
    '"That\'s even better."'
)
RC8_NO_TEXT_P3 = (
    'He completes the motion, leaving you to contemplate the choices which led '
    'you to this moment with the crest of Gens Hannan wrapped in the sigil of '
    'the office of Prime Demarchon.'
)
RC8_DEV_TEXT_P3 = (
    'He completes the motion, leaving you with the crest of Gens Hannan wrapped '
    'in the sigil of the office of Prime Demarchon to contemplate the choices '
    'which led you to this moment.'
)
RC8_NO_TEXT_EN = f'{RC8_NO_TEXT_P1}\n\n{RC8_NO_TEXT_P2}\n\n{RC8_NO_TEXT_P3}'
RC8_DEV_TEXT_EN = f'{RC8_NO_TEXT_P1}\n\n{RC8_DEV_TEXT_P2}\n\n{RC8_DEV_TEXT_P3}'
RC8_TEXT_ZH = (
    '他大笑起来，仿佛听到了某个只有当事人才懂的笑话，'
    '然后准备关闭通讯链接，却又停了下来。\n\n'
    '"哦，你是认真的？" 他开始摇头，试图忍住笑意，但并未完全成功；'
    '而他之所以没有完全忍住，只是因为他想让你看到这一点。"那就更好了。"\n\n'
    '他关闭了通讯，留下你一个人，面对着 Hannan 氏族的徽标和大统领的标志，'
    '思考着将你带到这一刻的种种选择。'
)
RC9_NO_TEXT = (
    'He laughs as if at some private joke then moves to close the comm link.\n\n'
    'And pauses.\n\n'
    f'{RC8_NO_TEXT_P2}'
)
RC9_NO_MORE_TEXT = RC8_NO_TEXT_P3

CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')

WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'plReynardHannanJoinLeague': {
        'id': 'plReynardHannanJoinLeague',
        'trigger': 'PopulateOptions',
        'conditions': '$isPerson\n$id == reynard_hannan\n!$player.isLeagueMember',
        'script': '',
        'text': '',
        'notes': '',
    },
    'RHannanMsgFollowJoinLeague': {
        'id': 'RHannanMsgFollowJoinLeague',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == RHannan_msgFollowJoinLeague',
        'script': (
            '$followedUpOnAnyMessage = true\n'
            '$option = rh_joinLeague 0\n'
            'FireBest DialogOptionSelected'
        ),
    },
    OLD_NO_RULE: {
        'id': OLD_NO_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rh_joinLeague\n!HA_CMD canJoinLeague',
        'script': '',
        'text': RC9_NO_TEXT,
        'options': 'rh_joinLeagueNoMore:Continue',
        'notes': '',
    },
    NEW_NO_MORE_RULE: {
        'id': NEW_NO_MORE_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rh_joinLeagueNoMore\n!HA_CMD canJoinLeague',
        'script': RC9_NO_MORE_SCRIPT,
        'text': RC9_NO_MORE_TEXT,
        'notes': '',
    },
    NEW_NO_MORE_DEV_RULE: {
        'id': NEW_NO_MORE_DEV_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == rh_joinLeagueNoMore\n!HA_CMD canJoinLeague\n$global.isDevMode'
        ),
        'script': RC9_NO_MORE_DEV_SCRIPT,
        'text': RC9_NO_MORE_TEXT,
        'notes': '',
    },
    'plReynardHannanJoinSelYesDev': {
        'id': 'plReynardHannanJoinSelYesDev',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == devReynardUseBrainWave',
        'script': 'BeginConversation reynard_hannan\nHA_CMD updateLeagueData',
        'notes': '',
    },
    'convEndNoText2': {
        'id': 'convEndNoText2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == cutCommLinkNoText2',
        'script': '$option = cutCommLinkNoText 0\nFireBest DialogOptionSelected',
        'text': '',
        'options': '',
        'notes': '',
    },
    'convEndNoText': {
        'id': 'convEndNoText',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == cutCommLinkNoText',
        'script': 'ShowDefaultVisual\nEndConversation NO_CONTINUE',
        'text': '',
        'options': '',
        'notes': '',
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def approvals() -> list[Approval]:
    """Return the two approved RC9 Reynard Hannan join-rejection option relocations."""
    items = [
        Approval(
            key=NEW_NO_MORE_OPT_KEY_STR,
            rule_id=NEW_NO_MORE_RULE,
            source=STOCK_NO_MORE_OPTIONS,
            translation=ZH_NO_MORE_OPTIONS,
        ),
        Approval(
            key=NEW_NO_MORE_DEV_OPT_KEY_STR,
            rule_id=NEW_NO_MORE_DEV_RULE,
            source=STOCK_NO_MORE_DEV_OPTIONS,
            translation=ZH_NO_MORE_DEV_OPTIONS,
        ),
    ]
    for item in items:
        error = check_options(item.source, item.translation)
        require(error is None, f'{item.key}：选项守卫失败：{error}')
        require(
            item.source != item.translation,
            f'{item.key}：译文不能与原文相同',
        )
    return items


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> None:
    """Confirm exact RC8 source/translation rows, RC9 deletion/split, and HA_CMD."""
    for label, rows in (('RC8 原文', original), ('RC8 旧译', localization)):
        require(
            OLD_NO_RULE in rows and OLD_DEV_RULE in rows,
            f'{label} 缺少 {OLD_NO_RULE} 或 {OLD_DEV_RULE}',
        )
        require(
            NEW_NO_MORE_RULE not in rows and NEW_NO_MORE_DEV_RULE not in rows,
            f'{label} 不应存在 RC9 拆分目标规则',
        )
    require(OLD_DEV_RULE not in stock, f'RC9 原版不应再加载 {OLD_DEV_RULE}')

    no_orig, no_loc = original[OLD_NO_RULE], localization[OLD_NO_RULE]
    dev_orig, dev_loc = original[OLD_DEV_RULE], localization[OLD_DEV_RULE]
    require(
        no_orig.get('trigger') == no_loc.get('trigger') == 'DialogOptionSelected'
        and no_orig.get('conditions')
        == no_loc.get('conditions')
        == '$option == rh_joinLeague\n!HA_CMD canJoinLeague'
        and no_orig.get('script') == RC8_NO_SCRIPT_EN
        and no_loc.get('script') == RC8_NO_SCRIPT_ZH
        and no_orig.get('text') == RC8_NO_TEXT_EN
        and no_loc.get('text') == RC8_TEXT_ZH
        and no_orig.get('options') == STOCK_NO_MORE_OPTIONS
        and no_loc.get('options') == ZH_NO_MORE_OPTIONS,
        f'{OLD_NO_RULE} 的 RC8 原文或旧译与预期见证不符',
    )
    require(
        dev_orig.get('trigger') == dev_loc.get('trigger') == 'DialogOptionSelected'
        and dev_orig.get('conditions')
        == dev_loc.get('conditions')
        == '$option == rh_joinLeague\n!HA_CMD canJoinLeague\n$global.isDevMode'
        and dev_orig.get('script') == RC8_DEV_SCRIPT_EN
        and dev_loc.get('script') == RC8_DEV_SCRIPT_ZH
        and dev_orig.get('text') == RC8_DEV_TEXT_EN
        and dev_loc.get('text') == RC8_TEXT_ZH
        and dev_orig.get('options') == RC8_DEV_OPTIONS_EN
        and dev_loc.get('options') == RC8_DEV_OPTIONS_ZH,
        f'{OLD_DEV_RULE} 的 RC8 原文或旧译与预期见证不符',
    )

    for rid, expected in WITNESS_CONTROLS.items():
        row = stock.get(rid)
        require(row is not None, f'RC9 原版缺少控制见证规则：{rid}')
        assert row is not None
        for field, value in expected.items():
            require(
                row.get(field) == value,
                f'RC9 原版 {rid}.{field} 与预期见证不符',
            )
    require(
        stock[NEW_NO_MORE_RULE].get('options') == STOCK_NO_MORE_OPTIONS
        and stock[NEW_NO_MORE_DEV_RULE].get('options') == STOCK_NO_MORE_DEV_OPTIONS,
        'RC9 原版 Reynard 拒绝加入选项格与预期见证不符',
    )

    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            ha_cmd = zf.read('com/fs/starfarer/api/impl/campaign/rulecmd/HA_CMD.class')
            for symbol in (
                b'canJoinLeague',
                b'canPlayerJoinTheLeague',
                b'LARGE_COLONY',
                b'MEDIUM_COLONY',
                b'COUNT_IF_MEDIUM',
            ):
                require(
                    symbol in ha_cmd,
                    f'RC9 HA_CMD.class 缺少符号 {symbol.decode("ascii")}',
                )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    core_dir: Path | None = None,
) -> None:
    """Audit guard for Reynard Hannan join-rejection option relocations and holds."""
    require(
        OLD_DEV_RULE not in stock and OLD_DEV_RULE not in overlay,
        f'{OLD_DEV_RULE} 不得在 RC9 出现',
    )

    # Verify inventory entries for the 2 relocated option keys and 4 held keys.
    inv_no_opt = inventory.get(OLD_NO_OPT_KEY)
    inv_dev_opt = inventory.get(OLD_DEV_OPT_KEY)
    require(
        inv_no_opt is not None
        and inv_no_opt.status == 'changed_source'
        and normalize(inv_no_opt.source) == STOCK_NO_MORE_OPTIONS
        and normalize(inv_no_opt.translation) == ZH_NO_MORE_OPTIONS
        and normalize(inv_no_opt.target or '') == 'rh_joinLeagueNoMore:Continue',
        f'{OLD_NO_OPT_KEY_STR}: 盘点记录与预期不符',
    )
    require(
        inv_dev_opt is not None
        and inv_dev_opt.status == 'missing_key'
        and normalize(inv_dev_opt.source) == RC8_DEV_OPTIONS_EN
        and normalize(inv_dev_opt.translation) == RC8_DEV_OPTIONS_ZH
        and inv_dev_opt.target is None,
        f'{OLD_DEV_OPT_KEY_STR}: 盘点记录与预期不符',
    )

    ordered_keys = list(inventory)
    for idx, key_str, status, reason in HELD_INVENTORY_SPECS:
        key: Key = ('csv', RULES, key_str)
        require(
            0 <= idx < len(ordered_keys) and ordered_keys[idx] == key,
            f'#{idx} 与预期键 {key_str} 不符',
        )
        entry = inventory.get(key)
        require(
            entry is not None and entry.status == status,
            f'#{idx} {key_str}: 盘点状态偏离 {status}',
        )
        require(key not in receipts, f'#{idx} {key_str} 不得写入回执：{reason}')

    for key in OLD_OPTION_KEYS:
        require(
            key not in receipts, f'迁位旧键 {key[2]} 不得写入回执（禁止源/目标双写）'
        )
    for key in TARGET_KEYS:
        require(key not in inventory, f'RC9 新增目标键 {key[2]} 不得出现在 RC8 盘点中')

    present = set(TARGET_KEYS) & receipts
    require(
        len(present) in (0, len(TARGET_KEYS)),
        f'Reynard 拒绝加入两项选项回执必须成对存在或同时留空，实际：{sorted(present)}',
    )

    # Verify RC9 controls and untouched fields on both stock and overlay.
    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        for rid, expected in WITNESS_CONTROLS.items():
            row = rows.get(rid)
            require(row is not None, f'{label}: 缺少见证规则 {rid}')
            assert row is not None
            for field, value in expected.items():
                require(
                    row.get(field) == value,
                    f'{label}: {rid}.{field} 控制或留审内容发生漂移',
                )

    for rid, field in HELD_SCRIPT_AND_TEXT_TARGETS:
        require(
            overlay[rid].get(field) == stock[rid].get(field),
            f'留审/无旧译字段 {rid}.{field} 必须保持 RC9 原版不变',
        )

    expected_by_rule = {
        NEW_NO_MORE_RULE: (
            NEW_NO_MORE_OPT_KEY,
            STOCK_NO_MORE_OPTIONS,
            ZH_NO_MORE_OPTIONS,
        ),
        NEW_NO_MORE_DEV_RULE: (
            NEW_NO_MORE_DEV_OPT_KEY,
            STOCK_NO_MORE_DEV_OPTIONS,
            ZH_NO_MORE_DEV_OPTIONS,
        ),
    }
    for rid, (key, stock_opt, zh_opt) in expected_by_rule.items():
        require(
            stock[rid].get('options') == stock_opt,
            f'{rid}.options 原版值偏离预期',
        )
        expected = zh_opt if key in receipts else stock_opt
        actual = overlay[rid].get('options')
        require(
            actual == expected,
            f'{rid}.options 隔离层内容与回执状态不符',
        )
        if key in receipts:
            error = check_options(stock_opt, expected)
            require(error is None, f'{rid}.options 未通过选项守卫：{error}')

    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            ha_cmd = zf.read('com/fs/starfarer/api/impl/campaign/rulecmd/HA_CMD.class')
            require(
                b'canPlayerJoinTheLeague' in ha_cmd and b'COUNT_IF_MEDIUM' in ha_cmd,
                'RC9 HA_CMD.class 缺少 canPlayerJoinTheLeague / COUNT_IF_MEDIUM',
            )

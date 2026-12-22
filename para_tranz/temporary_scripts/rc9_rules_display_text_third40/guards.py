"""Single-purpose audit and live guards for the third 40-item rules.csv $text slice."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.rc9_rule_options_review20.guards import (
    PENDING_RESOLUTION,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.guards import CONTROL_FIELDS
from para_tranz.temporary_scripts.rc9_rules_display_text40.guards import (
    verify_approved_text_overlay,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import require
from para_tranz.temporary_scripts.rule_data_guards import (
    check_rule_text,
    fire_all_option_layout,
    repair_person_token_case,
)

from .manifest import Third40Manifest, load_third40_manifest

Key = tuple[str, str, str]
FIELDS = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')

EXPECTED_HOPS: dict[str, tuple[str, tuple[str, ...]]] = {
    'LKEpatherFleetServeFaithB1': (
        '$player.ethosRuthless++\n'
        '$player.ethosOrder++\n'
        '$option = lke_patherFleetEndFight 0\n'
        'FireBest DialogOptionSelected',
        ('LKEpatherFleetEndFight2', 'lkePatherFleetEndFight'),
    ),
    'LKEpatherFleetSPOpt3': (
        'AdjustRepActivePerson WELCOMING 1\n'
        'AdjustRep luddic_path WELCOMING 1\n'
        '$option = lke_patherFleetEndPeace 0\n'
        'FireBest DialogOptionSelected',
        ('lkePatherFleetEndPeace',),
    ),
    'LKEjethroAngelsTalkTellGates': (
        '$player.toldBornanewGatesMusic = true\n'
        '$option = lke_jethroAngelsTalkTellGates2 0\n'
        'FireBest DialogOptionSelected',
        (
            'LKEjethroAngelsTalkTellGatesA',
            'LKEjethroAngelsTalkTellGatesA2',
            'LKEjethroAngelsTalkTellGatesB',
        ),
    ),
    'LKEjethroA': (
        '$didIntro = true 0\n'
        '$saidStuff++\n'
        '$option = lke_jethroIntro 0\n'
        'FireBest DialogOptionSelected',
        ('LKEjethroIntroA', 'LKEjethroIntroB'),
    ),
    'BFINstart5': (
        'SetTextHighlights 50,000 50,000\nFireAll BFINconvOpts',
        ('BFINconvOptRemindReward', 'BFINconvOptFactions', 'BFINconvOptAccept'),
    ),
    'BFFIonBoardPlanOptsBuy': (
        '$global.bffi_preproposedBuyerOption = true\n'
        '$option = BFFI_onBoardEnd 0\n'
        'FireBest DialogOptionSelected',
        ('BFFIonBoardEnd', 'BFFIonBoardEndHostilePL1', 'BFFIonBoardEndHostilePL2'),
    ),
    'BFFIonBoardEndHostilePL2': (
        '$option = bffi_onBoardEndPLhostile4 0\nFireBest DialogOptionSelected',
        ('BFFIonBoardEndHostilePL4',),
    ),
    'BFFIattendParty3a': (
        '$option = BFFI_attendParty3 0\nFireBest DialogOptionSelected',
        ('BFFIattendParty3', 'BFFIattendParty3b'),
    ),
    'BFFIstationBuyer1': (
        '$saidBuyer = true 0\n$madeCase = 0\nFireAll BFFIstationTalkHub',
        (
            'BFFIstationTalkHubBuyer',
            'BFFIstationTalkHubConfront',
            'BFFIstationTalkHubConcerns',
        ),
    ),
    'BFFIstationConfront1': (
        '$saidConfront = true 0\n$madeCase = 0\nFireAll BFFIstationTalkHub',
        ('BFFIstationTalkHubBuyer', 'BFFIstationTalkHubConfront'),
    ),
    'BFFIstationConcerns1': (
        '$saidConcerns = true 0\n$madeCase = 0\nFireAll BFFIstationTalkHub',
        ('BFFIstationTalkHubBuyer', 'BFFIstationTalkHubConcerns'),
    ),
    'BFFIstationTalk1sin': (
        '$saidSin = true 0\n$madeCase++\nFireAll BFFIstationTalkHub',
        ('BFFIstationTalkHubOutA', 'BFFIstationTalkHubOutB'),
    ),
}


def verify_canonical_binding(
    manifest: Third40Manifest,
    canonical: Sequence[Sequence[Any]],
    mapped: Sequence[Mapping[str, Any]],
    *,
    require_pending: bool = True,
) -> None:
    """Bind all 40 items against canonical 7-column inventory and audit rows."""
    for item in (*manifest.approved, *manifest.held):
        expected_seven = [
            'csv',
            RULES,
            item.key,
            'same_key_same_source_candidate',
            item.rc9_target,
            item.old_translation,
            item.rc9_target,
        ]
        canon_row = [
            normalize(v) if isinstance(v, str) else v for v in canonical[item.index]
        ]
        require(
            canon_row == expected_seven,
            f'#{item.index} {item.key}: canonical 七字段与第三组 40 证据不一致',
        )
        mapped_row = mapped[item.index]
        mapped_seven = [
            normalize(val) if isinstance(val := mapped_row.get(f), str) else val
            for f in FIELDS
        ]
        require(
            mapped_seven == expected_seven,
            f'#{item.index} {item.key}: mapped-dispositions 七字段漂移',
        )
        if require_pending:
            require(
                mapped_row.get('resolution') == PENDING_RESOLUTION,
                f'#{item.index} {item.key}: 基线审计状态非 pending',
            )


def verify_live_candidate_rows(
    manifest: Third40Manifest,
    stock_rows: Mapping[str, Mapping[str, str]],
    live_rows: Mapping[str, Mapping[str, str]],
    old_rows: Mapping[str, Mapping[str, str]],
    loc_rows: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify baseline live rows for the 12 approved and 28 held $text entries."""
    for item in manifest.approved:
        stock_row = stock_rows.get(item.rule_id)
        live_row = live_rows.get(item.rule_id)
        old_row = old_rows.get(item.rule_id)
        loc_row = loc_rows.get(item.rule_id)
        require(
            stock_row is not None
            and live_row is not None
            and old_row is not None
            and loc_row is not None,
            f'#{item.index} {item.key}: 缺少 RC8/RC9/live 规则行',
        )
        assert (
            stock_row is not None
            and live_row is not None
            and old_row is not None
            and loc_row is not None
        )
        require(
            old_row.get('text') == item.old_source
            and loc_row.get('text') == item.old_translation
            and stock_row.get('text') == item.rc9_target
            and live_row.get('text') == item.rc9_target
            and live_row.get('text') != item.approved_value,
            f'#{item.index} {item.key}: 原文、旧译、RC9 目标或 live 未占用前提不符',
        )
        for ctrl in (*CONTROL_FIELDS, 'options', 'notes'):
            require(
                old_row.get(ctrl) == stock_row.get(ctrl),
                f'#{item.index} {item.key}: RC8 与 RC9 字段 {ctrl} 发生非预期变更',
            )
        for ctrl in (*CONTROL_FIELDS, 'notes'):
            require(
                stock_row.get(ctrl) == live_row.get(ctrl),
                f'#{item.index} {item.key}: '
                f'控制或备注字段 {ctrl} 在 live 与 stock 间不一致',
            )

    for hold in manifest.held:
        stock_row = stock_rows.get(hold.rule_id)
        live_row = live_rows.get(hold.rule_id)
        require(
            stock_row is not None
            and live_row is not None
            and stock_row.get('text') == hold.rc9_target
            and live_row.get('text') == hold.rc9_target,
            f'#{hold.index} {hold.key}: 留审规则 text 不得被修改或偏离 RC9 原文',
        )


def _verify_narrow_rule_witnesses(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
) -> None:
    """Enforce script/highlight/dispatch/options invariants on the 12 approved rules."""
    for rid, (expected_script, hops) in EXPECTED_HOPS.items():
        s_row, o_row = stock[rid], overlay[rid]
        require(
            s_row['script'] == o_row['script'] == expected_script,
            f'{rid}: 规则派发或高亮脚本偏离审定见证',
        )
        if rid == 'BFFIonBoardEndHostilePL2':
            require(
                fire_all_option_layout(o_row.get('options', ''))
                == fire_all_option_layout(s_row.get('options', ''))
                == [
                    ('bffi_onBoardEndPLhostile3a', ''),
                    ('bffi_onBoardEndPLhostile3b', ''),
                    ('bffi_onBoardEndPLhostile3c', ''),
                ],
                'BFFIonBoardEndHostilePL2: 下游选项 ID 结构偏离审定见证',
            )
        else:
            require(
                s_row.get('options') == o_row.get('options') == '',
                f'{rid}: 本批仅允许修改 $text，不得修改 $options',
            )
        for hop in hops:
            require(
                hop in stock
                and hop in overlay
                and all(
                    stock[hop].get(ctrl) == overlay[hop].get(ctrl)
                    for ctrl in CONTROL_FIELDS
                ),
                f'{rid}: 下游多跳规则 {hop} 缺失或控制字段漂移',
            )

    r3150 = overlay['BFINstart5']
    require(
        r3150['text'].count(' 50,000 ') == 2,
        'BFINstart5: 中文译文必须保留两处带前后空格的 50,000（否则 oO0o 高亮失效）',
    )

    require(
        '$hisOrHer' not in overlay['BFFIstationBuyer1']['text']
        and '$HisOrHer' in overlay['BFFIstationBuyer1']['text'],
        'BFFIstationBuyer1: 称谓大小写修复后应仅含 $HisOrHer',
    )
    for rid in ('BFFIstationConfront1', 'BFFIstationConcerns1'):
        txt = overlay[rid]['text']
        require(
            '$heOrShe' not in txt and '$HeOrShe' in txt,
            f'{rid}: 称谓大小写修复后应仅含 $HeOrShe',
        )
    t4070 = overlay['BFFIstationTalk1sin']['text']
    require(
        '$heOrShe' not in t4070
        and '$HisOrHer' not in t4070
        and t4070.count('$hisOrHer') == 1
        and t4070.count('$HeOrShe') == 2,
        'BFFIstationTalk1sin: 称谓修复后应保留 1 处 $hisOrHer 与 2 处 $HeOrShe',
    )


def verify_third40_text_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: Third40Manifest | None = None,
) -> None:
    """Enforce 12 writes and keep holds intact except for verified B6 handoffs."""
    loaded = manifest if manifest is not None else load_third40_manifest()
    # The later B6 pass can account for mixed token case at specific positions.
    transferred = {
        hold.canonical_key
        for hold in loaded.mixed_case_held
        if hold.index in (4074, 4076) and hold.canonical_key in receipts
    }
    if transferred:
        from para_tranz.temporary_scripts.rc9_text_reorder import guards as b6

        require(transferred <= set(b6.TARGET_KEYS), '第三组移交键不在 B6 核准范围内')
        b6.verify_overlay(inventory, stock, overlay, receipts)
    held_receipts = (loaded.held_keys & receipts) - transferred
    require(
        not held_receipts,
        f'第三组 40 项留审条目不得写入回执：{sorted(held_receipts)[:3]}',
    )
    active = verify_approved_text_overlay(
        inventory,
        stock,
        overlay,
        receipts,
        approved=loaded.approved,
        batch_label='第三组 40 项同源正文 12 写入批次',
    )
    if not active:
        return

    for item in loaded.approved:
        require(
            stock[item.rule_id].get('notes') == overlay[item.rule_id].get('notes'),
            f'{item.key}: overlay notes 偏离 stock',
        )
    for hold in loaded.held:
        if hold.canonical_key in transferred:
            continue
        stock_row = stock.get(hold.rule_id)
        overlay_row = overlay.get(hold.rule_id)
        require(
            stock_row is not None and overlay_row is not None,
            f'{hold.key}: stock 或 overlay 缺少留审规则 {hold.rule_id}',
        )
        assert stock_row is not None and overlay_row is not None
        require(
            overlay_row.get('text') == stock_row.get('text') == hold.rc9_target,
            f'{hold.key}: 留审规则正文被修改',
        )
    for cn_hold in loaded.cn_omission_held:
        require(
            check_rule_text(cn_hold.rc9_target, cn_hold.old_translation) is not None,
            f'{cn_hold.key}: check_rule_text 不得对省译留审条目全局放宽',
        )
    for mixed_hold in loaded.mixed_case_held:
        require(
            check_rule_text(mixed_hold.rc9_target, mixed_hold.old_translation)
            is not None
            and repair_person_token_case(
                mixed_hold.rc9_target, mixed_hold.old_translation, ''
            )
            is None,
            f'{mixed_hold.key}: 混用变量大小写/拼写留审条目不得绕过守卫',
        )
    _verify_narrow_rule_witnesses(stock, overlay)

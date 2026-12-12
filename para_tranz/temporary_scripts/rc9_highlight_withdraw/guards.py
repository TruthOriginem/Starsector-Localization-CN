"""Manifest, guards, incremental audit, and shared hook for rc9_highlight_withdraw."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Resolution,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

Key = tuple[str, str, str]

CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')
SIBLING_DISPLAY_FIELDS: tuple[str, ...] = ('script', 'options')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')


@dataclass(frozen=True)
class WithdrawSpec:
    """Target rules.csv $text cell withdrawn back to RC9 stock pending."""

    index: int
    rule_id: str
    category: str
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[WithdrawSpec, ...] = (
    WithdrawSpec(
        index=3950,
        rule_id='BFFIulmusSedge8',
        category='highlight_literal_suffix_and_dup_noun',
        reason=(
            'RC9 script 为 SetTextHighlights "$bffi_patherStationSystem."，'
            '旧译结尾作 "就在 $bffi_patherStationSystem 星系。"，既与 '
            'StarSystem.getName() 自带的 "星系" 重复，又导致正式 Jar 原生高亮 '
            '0/1 命中（ZERO）；撤回 $text 与回执至 RC9 原版 pending。'
        ),
    ),
    WithdrawSpec(
        index=8537,
        rule_id='cpmOfferTextBarUW2',
        category='highlight_arg_order_inversion',
        reason=(
            'RC9 script 按 $cpm_needed $cpm_missionCycles $cpm_monthlyPayment '
            '$cpm_contractCycles $cpm_totalPayment 顺序匹配，旧译将 '
            '$cpm_contractCycles 置于 $cpm_monthlyPayment 之前，正式 Jar 原生高亮'
            '回退为 4/5（PARTIAL）；撤回 $text 与回执至 RC9 原版 pending，保留同规则 '
            '$options 已验证译文不动。'
        ),
    ),
    WithdrawSpec(
        index=9165,
        rule_id='RSOMofferTextContact',
        category='highlight_arg_order_inversion_with_homonym_edge',
        reason=(
            'RC9 script 按 $rsom_planetName $rsom_systemName $rsom_dist '
            '$rsom_marinesReq 顺序匹配，旧译将 $rsom_systemName 置于 '
            '$rsom_planetName 之前，正式 Jar 原生高亮回退为 3/4（PARTIAL），'
            '且行星与星系基名同名边界下会误高亮星系名内子串；撤回 $text 与回执至 '
            'RC9 原版 pending，保留同规则 $script（showMap 目标标题）及 $options 不动。'
        ),
    ),
)

TARGET_KEYS: tuple[Key, ...] = tuple(spec.canonical_key for spec in SPECS)
TARGET_KEY_SET: frozenset[Key] = frozenset(TARGET_KEYS)
EXPECTED_SITES: tuple[tuple[str, str], ...] = tuple(
    (spec.rule_id, 'text') for spec in SPECS
)

STOCK_WITNESSES: dict[str, dict[str, str]] = {
    'BFFIulmusSedge8': {
        'id': 'BFFIulmusSedge8',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == bffi_ulmusSedge8',
        'script': (
            'SetTextHighlights "$bffi_patherStationSystem."\n'
            'ShowDefaultVisual\n'
            'unset $global.bffi_followUlmusPond\n'
            'Call $global.bffi_ref spawnPatherBase\n'
            '$global.bffi_investigatePatherStation = true\n'
            'Call $global.bffi_ref updateStage\n'
            'FireAll PopulateOptions'
        ),
        'options': '',
        'notes': '',
    },
    'cpmOfferTextBarUW2': {
        'id': 'cpmOfferTextBarUW2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == cpm_startBar2\n$cpm_underworld',
        'script': (
            'SetTextHighlights $cpm_needed $cpm_missionCycles '
            '$cpm_monthlyPayment $cpm_contractCycles $cpm_totalPayment'
        ),
        'options': 'contact_acceptBar:Accept\ncontact_declineBarNoContinue:Decline',
        'notes': '',
    },
    'RSOMofferTextContact': {
        'id': 'RSOMofferTextContact',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rsom_start',
        'script': (
            '$missionId = rsom\n'
            'SetTextHighlights $rsom_planetName $rsom_systemName '
            '$rsom_dist $rsom_marinesReq\n'
            'Call $global.rsom_ref showMap "Target: $rsom_planetName"'
        ),
        'options': (
            'rsom_offerAsk2:"Any hostile fleets to look out for? Ground batteries?"\n'
            'contact_decline:Decline'
        ),
        'notes': '',
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def _check_spec_invariants() -> None:
    indices = [s.index for s in SPECS]
    rule_ids = [s.rule_id for s in SPECS]
    require(len(SPECS) == 3, f'撤回清单总数须为 3，实际 {len(SPECS)}')
    require(
        len(set(indices)) == 3 and indices == sorted(indices),
        '撤回清单索引须严格递增且无重复',
    )
    require(len(set(rule_ids)) == 3, '撤回清单规则 ID 不得重复')
    require(
        set(STOCK_WITNESSES) == set(rule_ids),
        'RC9 原版见证表必须与撤回规则集合精确一致',
    )


_check_spec_invariants()


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify RC8 original/translation and RC9 stock witnesses for the 3 rules."""
    for spec in SPECS:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'#{spec.index} {spec.key_str}: 缺少 RC8 原文、旧译或 RC9 原版规则',
        )
        o_row, l_row, s_row = original[rid], localization[rid], stock[rid]
        witness = STOCK_WITNESSES[rid]
        for field, expected in witness.items():
            require(
                s_row.get(field) == expected and o_row.get(field) == expected,
                f'#{spec.index} {spec.key_str}.{field}: RC8/RC9 原版控制或脚本见证不符',
            )
        for ctrl in CONTROL_FIELDS:
            require(
                l_row.get(ctrl) == witness[ctrl],
                f'#{spec.index} {spec.key_str}.{ctrl}: 旧译文件控制字段发生漂移',
            )
        o_text = o_row.get('text', '')
        s_text = s_row.get('text', '')
        l_text = normalize(l_row.get('text', ''))
        require(
            bool(o_text) and bool(s_text) and bool(l_text),
            f'#{spec.index} {spec.key_str}: 原文或旧译为空',
        )
        require(
            o_text == s_text and l_text != s_text,
            f'#{spec.index} {spec.key_str}: 须属于同源旧译且旧译不同于原版',
        )
        for label, raw in (
            ('RC8 原文', o_text),
            ('RC8 旧译', l_row.get('text', '')),
            ('RC9 原版', s_text),
        ):
            require(
                not NON_UTF8_ESCAPE_RE.search(raw),
                f'#{spec.index} {spec.key_str}: {label} 存在意外非 UTF-8 字节',
            )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    original: Mapping[str, Mapping[str, str]] | None = None,
    localization: Mapping[str, Mapping[str, str]] | None = None,
    base_overlay: Mapping[str, Mapping[str, str]] | None = None,
    base_receipts: set[Key] | None = None,
) -> bool:
    """Shared tunable audit hook: returns True when all 3 cells are withdrawn.

    Supports both historical layers (all 3 receipts present and all 3 $text cells
    holding legacy RC8 translations -> False) and withdrawn layers (0/3 receipts
    present and all 3 $text cells restored to RC9 stock -> True). Rejects mixed
    receipts, mixed cell states, unreceipted sibling edits, or accidental
    deletions.
    """
    if original is not None and localization is not None:
        verify_legacy_sources(original, localization, stock)

    ordered_keys = list(inventory)
    present = TARGET_KEY_SET & receipts
    if present and present != TARGET_KEY_SET:
        present_list = sorted(k[2] for k in present)
        missing_list = sorted(k[2] for k in (TARGET_KEY_SET - present))
        require(
            False,
            f'3 格撤回回执不得部分混合：仍存 {present_list}，已撤 {missing_list}',
        )
    withdrawn = not present

    if base_receipts is not None:
        require(
            TARGET_KEY_SET <= base_receipts,
            '撤回基准回执表必须完整包含目标 3 键',
        )
        if withdrawn:
            missing_others = (base_receipts - TARGET_KEY_SET) - receipts
            extra_others = receipts - base_receipts
            require(
                not missing_others and not extra_others,
                f'仅允许撤回目标 3 格回执，检测到其余回执误删/新增：'
                f'缺失 {sorted(k[2] for k in missing_others)[:5]}，'
                f'新增 {sorted(k[2] for k in extra_others)[:5]}',
            )
        else:
            require(
                receipts == base_receipts,
                '历史基准状态下回执集合不得增删',
            )

    for spec in SPECS:
        key = spec.canonical_key
        rid = spec.rule_id
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} {spec.key_str}: 盘点索引位置偏离',
        )
        entry = inventory.get(key)
        require(entry is not None, f'#{spec.index} {spec.key_str}: 盘点缺失')
        assert entry is not None
        require(
            entry.status == 'same_key_same_source_candidate',
            f'#{spec.index} {spec.key_str}: '
            '盘点状态偏离 same_key_same_source_candidate',
        )

        s_row = stock.get(rid)
        o_row = overlay.get(rid)
        require(
            s_row is not None and o_row is not None,
            f'#{spec.index} {spec.key_str}: stock 或 overlay 缺失规则（禁止误删）',
        )
        assert s_row is not None and o_row is not None
        require(
            s_row.keys() == o_row.keys(),
            f'#{spec.index} {spec.key_str}: 规则列集合发生变化',
        )

        witness = STOCK_WITNESSES[rid]
        for field, expected_val in witness.items():
            require(
                s_row.get(field) == expected_val,
                f'#{spec.index} {spec.key_str}.{field}: RC9 原版见证不符',
            )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}.{ctrl}: 控制字段偏离 RC9 原版',
            )

        stock_text = s_row.get('text', '')
        canonical_zh = normalize(entry.translation)
        require(
            normalize(entry.source) == normalize(entry.target or '') == stock_text
            and bool(canonical_zh)
            and canonical_zh != stock_text,
            f'#{spec.index} {spec.key_str}: 盘点源值或旧译与 RC9 原版不一致',
        )
        if original is not None and localization is not None:
            require(
                original[rid].get('text') == stock_text
                and normalize(localization[rid].get('text', '')) == canonical_zh,
                f'#{spec.index} {spec.key_str}: 盘点源值/旧译与工作区源文件不符',
            )

        actual_text = o_row.get('text')
        expected_text = stock_text if withdrawn else canonical_zh
        require(
            actual_text == expected_text,
            f'#{spec.index} {spec.key_str}: overlay 正文与回执状态不符'
            f'（期望 {"RC9 原版" if withdrawn else "RC8 旧译"}）',
        )

        for sibling in SIBLING_DISPLAY_FIELDS:
            sib_key: Key = ('csv', RULES, f'rules.csv#{rid}${sibling}')
            s_val = s_row.get(sibling, '')
            o_val = o_row.get(sibling, '')
            if sib_key in receipts:
                require(
                    o_val != s_val and (not s_val or bool(o_val)),
                    f'#{spec.index} {spec.key_str}: '
                    f'旁列 {sibling} 持回执但内容被清空或误撤',
                )
            else:
                require(
                    o_val == s_val,
                    f'#{spec.index} {spec.key_str}: '
                    f'旁列 {sibling} 无回执却偏离 RC9 原版',
                )

    if base_overlay is not None:
        require(
            list(base_overlay) == list(overlay),
            '撤回前后规则 ID 集合或行顺序发生变化',
        )
        changed_targets = {(s.rule_id, 'text') for s in SPECS} if withdrawn else set()
        for rid, b_row in base_overlay.items():
            o_row = overlay[rid]
            require(b_row.keys() == o_row.keys(), f'{rid}: 列集合发生变化')
            for col in b_row:
                if (rid, col) in changed_targets:
                    continue
                require(
                    o_row.get(col) == b_row.get(col),
                    f'{rid}.{col}: 窄范围撤回外发生意外变更或误删',
                )

    return withdrawn


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> bool:
    """Four-argument shared audit hook compatible with audit_rc9_data_dispositions."""
    return verify_overlay(inventory, stock, overlay, receipts)


def verify_terms_draft_clean(terms_dir: Path) -> None:
    """Verify terms/draft excludes the 3 keys and terms/recheck only holds stage=0."""
    target_strs = {spec.key_str for spec in SPECS}
    draft_path = terms_dir / 'draft/data/campaign/rules.json'
    require(draft_path.is_file(), f'缺少只读术语草稿文件：{draft_path}')
    draft_entries = json.loads(draft_path.read_text(encoding='utf-8'))
    draft_overlap = target_strs & {str(e.get('key', '')) for e in draft_entries}
    require(
        not draft_overlap,
        f'同源撤回项不得混入 changed_source 草稿 terms/draft：{sorted(draft_overlap)}',
    )

    recheck_path = terms_dir / 'recheck/data/campaign/rules.json'
    require(recheck_path.is_file(), f'缺少只读复审草稿文件：{recheck_path}')
    recheck_entries = json.loads(recheck_path.read_text(encoding='utf-8'))
    for entry in recheck_entries:
        key_str = str(entry.get('key', ''))
        if key_str in target_strs:
            require(
                entry.get('stage') == 0 and entry.get('translation', '') == '',
                f'terms/recheck 中的撤回复审项 {key_str} 须保持 stage=0 且空译',
            )


def audit_incremental(
    *,
    inventory_path: Path,
    base_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    output: Path,
    base_audit_dir: Path | None = None,
    terms_dir: Path | None = None,
) -> Path:
    """Verify exact -3 verified_write / +3 pending delta and zero collateral loss."""
    output = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '审计输出必须为尚不存在的 TEMP 目录',
    )
    if terms_dir is not None:
        verify_terms_draft_clean(terms_dir.resolve())

    inventory = read_inventory(inventory_path)
    base_ledger, _ = read_base(base_dir, expected_counts=None)
    cand_ledger, _ = read_base(candidate_dir, expected_counts=None)
    base_receipts = {(k, p, key) for k, p, key, _ in base_ledger}
    cand_receipts = {(k, p, key) for k, p, key, _ in cand_ledger}

    stock_table = rule_rows(read_rules_file(stock_path))
    base_table = rule_rows(read_rules_file(base_dir / 'overlay' / RULES))
    cand_table = rule_rows(read_rules_file(candidate_dir / 'overlay' / RULES))
    verify_rule_receipts(stock_table, base_table, base_receipts)
    verify_rule_receipts(stock_table, cand_table, cand_receipts)

    base_withdrawn = verify_overlay(inventory, stock_table, base_table, base_receipts)
    require(not base_withdrawn, '基底已处于撤回状态，不能重复作为待撤历史层')
    cand_withdrawn = verify_overlay(
        inventory,
        stock_table,
        cand_table,
        cand_receipts,
        base_overlay=base_table,
        base_receipts=base_receipts,
    )
    require(cand_withdrawn, '候选层未完成 3 格撤回')

    closures = known_closures()
    base_res = reconcile(inventory, base_receipts, RELOCATED, closures, EXTENDED)
    cand_res = reconcile(inventory, cand_receipts, RELOCATED, closures, EXTENDED)

    if base_audit_dir is not None:
        base_summary = json.loads(
            (base_audit_dir / 'summary.json').read_text(encoding='utf-8')
        )
        base_disps = json.loads(
            (base_audit_dir / 'mapped-dispositions.json').read_text(encoding='utf-8')
        )
        require(
            base_summary['write_receipts'] == len(base_receipts)
            and len(base_disps) == len(inventory),
            '基底审计快照与 verified-mapped.json 不一致',
        )

    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in cand_res.values())
    require(
        after_counts['verified_write'] == before_counts['verified_write'] - 3
        and after_counts['pending'] == before_counts['pending'] + 3
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置总数变化不符合 -3 verified_write / +3 pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != cand_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果变化键集合偏离目标 3 键：{changed_keys}',
    )
    for key in TARGET_KEYS:
        require(
            base_res[key] == Resolution('verified_write', key)
            and cand_res[key] == Resolution('pending'),
            f'{key[2]}: 对账状态未从 verified_write 撤回至 pending',
        )

    pending_by_status = Counter(
        inventory[k].status for k, r in cand_res.items() if r.status == 'pending'
    )
    summary = {
        'total': len(inventory),
        'write_receipts': len(cand_receipts),
        'dispositions': dict(after_counts),
        'pending_inventory_status': dict(pending_by_status),
        'withdrawn_keys': [spec.key_str for spec in SPECS],
    }
    output.mkdir(parents=True)
    (output / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (output / 'mapped-dispositions.json').write_text(
        json.dumps(
            [
                asdict(inventory[key]) | {'resolution': asdict(res)}
                for key, res in cand_res.items()
            ],
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--base-audit', type=Path, default=None)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--terms', type=Path, default=None)
    args = parser.parse_args()
    try:
        out = audit_incremental(
            inventory_path=args.inventory,
            base_dir=args.base,
            base_audit_dir=args.base_audit,
            candidate_dir=args.candidate,
            stock_path=args.stock,
            output=args.output,
            terms_dir=args.terms,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()

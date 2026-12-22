"""Exact source, receipt and script guards for AddTextSmall 9-key isolated batches."""

import json
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

INDICES = {
    4174,
    4272,
    4295,
    4413,
    5107,
    5379,
    5483,
    5496,
    5639,
}
HELD_RULE_ID = 'zig_encounterDesc1'
HELD_KEY: Key = ('csv', RULES, f'rules.csv#{HELD_RULE_ID}$script')


def load_approvals(
    manifest_path: Path, indices: set[int], label: str
) -> list[Approval]:
    """Load and validate an AddTextSmall batch manifest against expected indices."""
    rows = json.loads(manifest_path.read_text(encoding='utf-8'))
    if len(rows) != len(indices) or {r['index'] for r in rows} != indices:
        raise ReviewRequired(f'{label}清单索引不符')
    result = [Approval(r['key'], r['id'], r['source'], r['translation']) for r in rows]
    if len({a.key for a in result}) != len(indices) or any(
        a.key != f'rules.csv#{a.rule_id}$script'
        or not a.source
        or not a.translation
        or a.source == a.translation
        for a in result
    ):
        raise ReviewRequired(f'{label}清单键或内容不符')
    return result


def verify_batch_legacy_sources(
    batch: list[Approval],
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify RC8 source, RC8 translation, and RC9 non-display control fields."""
    for a in batch:
        old_row = original.get(a.rule_id, {})
        zh_row = translated.get(a.rule_id, {})
        rc9_row = stock.get(a.rule_id, {})
        if (
            old_row.get('script') != a.source
            or rc9_row.get('script') != a.source
            or zh_row.get('script') != a.translation
            or any(
                old_row.get(field) != rc9_row.get(field)
                for field in ('id', 'trigger', 'conditions', 'notes')
            )
        ):
            raise ReviewRequired(f'{a.key}：RC8 原文、旧译或 RC9 控制字段不符')


def verify_batch_overlay(
    batch: list[Approval],
    held_rule_id: str,
    held_key: Key,
    held_reason: str,
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Verify exact stock/overlay script state and keep the held rule pending."""
    for a in batch:
        key: Key = ('csv', RULES, a.key)
        if stock[a.rule_id]['script'] != a.source:
            raise ReviewRequired(f'{a.key}：原文不符')
        expected = a.translation if key in receipts else a.source
        if overlay[a.rule_id]['script'] != expected:
            raise ReviewRequired(f'{a.key}：译文或回执不符')
    if held_key in receipts or (
        held_rule_id in stock
        and held_rule_id in overlay
        and overlay[held_rule_id]['script'] != stock[held_rule_id]['script']
    ):
        raise ReviewRequired(f'{held_key[2]}：{held_reason}')


def approvals() -> list[Approval]:
    """Load and validate the 9 approved AddTextSmall batch3 entries."""
    return load_approvals(
        Path(__file__).with_name('manifest.json'), INDICES, 'AddTextSmall 第三批'
    )


def verify_legacy_sources(
    original: dict[str, dict[str, str]],
    translated: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
) -> None:
    """Verify RC8 source, RC8 translation, and RC9 non-display control fields."""
    verify_batch_legacy_sources(approvals(), original, translated, stock)


def verify_overlay(stock, overlay, receipts) -> None:
    """Verify exact stock/overlay script state and keep #4899 held pending."""
    verify_batch_overlay(
        approvals(),
        HELD_RULE_ID,
        HELD_KEY,
        '受 display_batch 守卫冻结，不得写入或写回执',
        stock,
        overlay,
        receipts,
    )

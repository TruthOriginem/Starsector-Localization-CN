"""Exact source, receipt and script guards for the isolated 5-key batch8."""

from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_addtextsmall9.guards import (
    Key,
    load_approvals,
    verify_batch_legacy_sources,
    verify_batch_overlay,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

INDICES = {
    11214,
    11929,
    11940,
    11950,
    12785,
}
HELD_RULE_ID = 'lcMakeDealSelAgainReview'
HELD_KEY: Key = ('csv', RULES, f'rules.csv#{HELD_RULE_ID}$script')
EXTRA_HELD_RULES: tuple[tuple[str, Key, str], ...] = (
    (
        'lcMakeDealProposal2',
        ('csv', RULES, 'rules.csv#lcMakeDealProposal2$script'),
        'RC8 旧译同时修改 SetTooltip 与 SetTooltipHighlights 显示参数，'
        '超出仅替换 AddTextSmall 范围，不得写入或写回执',
    ),
    (
        'mk1_explore7',
        ('csv', RULES, 'rules.csv#mk1_explore7$script'),
        'RC8 旧译同时修改 L4 AddText 显示参数，'
        '超出仅替换 AddTextSmall 范围，不得写入或写回执',
    ),
)
ALL_HELD_RULE_IDS: tuple[str, ...] = (
    HELD_RULE_ID,
    *(rid for rid, _, _ in EXTRA_HELD_RULES),
)


def approvals() -> list[Approval]:
    """Load and validate the 5 approved AddTextSmall batch8 entries."""
    return load_approvals(
        Path(__file__).with_name('manifest.json'), INDICES, 'AddTextSmall 第八批'
    )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify RC8 source, RC8 translation, and RC9 non-display control fields."""
    verify_batch_legacy_sources(approvals(), original, translated, stock)


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Verify exact stock/overlay script state and keep #11823/#11853/#12782 held."""
    verify_batch_overlay(
        approvals(),
        HELD_RULE_ID,
        HELD_KEY,
        'RC8 旧译同时修改 SetTooltip 与 SetTooltipHighlights 显示参数，'
        '超出仅替换 AddTextSmall 范围，不得写入或写回执',
        stock,
        overlay,
        receipts,
    )
    for rid, key, reason in EXTRA_HELD_RULES:
        if key in receipts or (
            rid in stock
            and rid in overlay
            and overlay[rid]['script'] != stock[rid]['script']
        ):
            raise ReviewRequired(f'{key[2]}：{reason}')

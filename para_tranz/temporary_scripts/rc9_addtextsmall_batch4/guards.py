"""Exact source, receipt and script guards for the isolated 9-key batch4."""

from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.rc9_addtextsmall9.guards import (
    Key,
    load_approvals,
    verify_batch_legacy_sources,
    verify_batch_overlay,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

INDICES = {
    5642,
    6618,
    6732,
    6785,
    6806,
    6945,
    7009,
    7058,
    7087,
}
HELD_RULE_ID = 'gaATGgetScanner5'
HELD_KEY: Key = ('csv', RULES, f'rules.csv#{HELD_RULE_ID}$script')


def approvals() -> list[Approval]:
    """Load and validate the 9 approved AddTextSmall batch4 entries."""
    return load_approvals(
        Path(__file__).with_name('manifest.json'), INDICES, 'AddTextSmall 第四批'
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
    """Verify exact stock/overlay script state and keep #6586 held pending."""
    verify_batch_overlay(
        approvals(),
        HELD_RULE_ID,
        HELD_KEY,
        '含 Highlight 改词且同行 $text (#6587) 仍为 pending，不得写入或写回执',
        stock,
        overlay,
        receipts,
    )

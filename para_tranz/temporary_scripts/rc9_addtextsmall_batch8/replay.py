"""Rebuild the reviewed 5-key AddTextSmall batch8 slice only in a fresh TEMP dir."""

import argparse
from pathlib import Path

from para_tranz.temporary_scripts.rc9_addtextsmall5.guards import (
    approvals as batch2_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall5.guards import (
    verify_overlay as verify_batch2_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall9.guards import (
    approvals as batch3_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall9.guards import (
    verify_overlay as verify_batch3_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall9.replay import replay_batch
from para_tranz.temporary_scripts.rc9_addtextsmall18.guards import (
    approvals as batch1_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall18.guards import (
    verify_overlay as verify_batch1_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch4.guards import (
    approvals as batch4_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch4.guards import (
    verify_overlay as verify_batch4_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch5.guards import (
    approvals as batch5_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch5.guards import (
    verify_overlay as verify_batch5_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch6.guards import (
    approvals as batch6_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch6.guards import (
    verify_overlay as verify_batch6_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch7.guards import (
    approvals as batch7_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall_batch7.guards import (
    verify_overlay as verify_batch7_overlay,
)

from .guards import approvals, verify_legacy_sources, verify_overlay


def replay(base: Path, stock_path: Path, output: Path) -> Path:
    """Replay the 5 approved batch8 script writes onto base in a new TEMP dir."""
    return replay_batch(
        base,
        stock_path,
        output,
        prior_approvals=[
            *batch1_approvals(),
            *batch2_approvals(),
            *batch3_approvals(),
            *batch4_approvals(),
            *batch5_approvals(),
            *batch6_approvals(),
            *batch7_approvals(),
        ],
        prior_verifiers=[
            verify_batch1_overlay,
            verify_batch2_overlay,
            verify_batch3_overlay,
            verify_batch4_overlay,
            verify_batch5_overlay,
            verify_batch6_overlay,
            verify_batch7_overlay,
        ],
        prior_label='前七批 67 条 AddTextSmall ',
        batch=approvals(),
        verify_legacy=verify_legacy_sources,
        verify_current=verify_overlay,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(replay(args.base, args.stock, args.output))


if __name__ == '__main__':
    main()

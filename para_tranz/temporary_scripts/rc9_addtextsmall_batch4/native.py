"""Run native readback, VerifyAddTextSmall, and batch4 script probe."""

import argparse
from pathlib import Path

from para_tranz.temporary_scripts.rc9_addtextsmall9.native import run_native_probe

from .guards import HELD_RULE_ID, approvals


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument('--base', required=True, type=Path)
    p.add_argument('--candidate', required=True, type=Path)
    p.add_argument('--stock', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    run_native_probe(
        base=args.base,
        candidate=args.candidate,
        stock=args.stock,
        output=args.output,
        entries=approvals(),
        held_rule_id=HELD_RULE_ID,
        probe_source=Path(__file__).with_name('VerifyScript9Batch4Native.java'),
        probe_class='VerifyScript9Batch4Native',
        expected_cmd_count=9,
        expected_probe_marker='rules=9(+1 held), addTextSmall=9',
        tsv_name='addtextsmall-batch4.tsv',
        probe_log_name='script9-batch4',
    )


if __name__ == '__main__':
    main()

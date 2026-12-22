"""Replay the three coordinate notices or probe the resulting isolated layer."""

import argparse
from pathlib import Path

from para_tranz.temporary_scripts.rc9_addtextsmall9.native import run_native_probe
from para_tranz.temporary_scripts.rc9_addtextsmall9.replay import replay_batch
from para_tranz.temporary_scripts.rc9_addtextsmall_batch8 import guards as batch8

from .guards import approvals, verify_legacy, verify_overlay


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', required=True, type=Path)
    p.add_argument('--stock', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--probe-candidate', type=Path)
    args = p.parse_args()
    if args.probe_candidate is None:
        print(
            replay_batch(
                args.base,
                args.stock,
                args.output,
                prior_approvals=batch8.approvals(),
                prior_verifiers=[batch8.verify_overlay],
                prior_label='第八批 AddTextSmall ',
                batch=approvals(),
                verify_legacy=verify_legacy,
                verify_current=verify_overlay,
            )
        )
        return
    here = Path(__file__).parent
    run_native_probe(
        base=args.base,
        candidate=args.probe_candidate,
        stock=args.stock,
        output=args.output,
        entries=approvals(),
        held_rule_id=batch8.HELD_RULE_ID,
        probe_source=here / 'VerifyDhoArray.java',
        extra_sources=[
            here.parent / 'rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java'
        ],
        probe_class='VerifyDhoArray',
        expected_cmd_count=3,
        expected_probe_marker=(
            'PASS DHO: rules=10627, scripts=3, expressions=9, routes=5, warnings=502'
        ),
        tsv_name='dho.tsv',
        probe_log_name='dho',
    )


if __name__ == '__main__':
    main()

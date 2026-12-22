"""Replay only the two same-source RC9 comm refusal messages."""

import argparse
from pathlib import Path

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_academy import FIELDS
from .rule_body_display_overlay_rc9 import write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, scan_bindings
from .rule_body_greetings_rc9 import Witness, read_witness, require
from .rule_data_guards import check_rule_text
from .rule_options_first_batch import RULES, Approval, read_rules_file, rule_rows
from .rule_options_same_source import Batch, read_batch, verify_controls

TRIGGER = 'PickGreeting'
ACTION = 'cutCommLink'
FLAGS = {
    'defaultGreetingIgnore': '$temporarilyIgnoreYou',
    'defaultGreetingIgnoreB': '$ignorePlayerCommRequests',
}
SOURCE = 'After a short wait, your connection request is denied.'
DONOR = '短暂的等待过后，你的连接请求被拒绝了。'
RC8_SCORE = 10
RC9_SCORE = 10000


def refusal_options(batch: Batch) -> Batch:
    """Reuse only the existing, action-specific option approval and its receivers."""
    receivers = batch.routes[ACTION]
    labels = [a for a in batch.approvals if a.rule_id in FLAGS]
    require(
        {a.rule_id for a in labels} == FLAGS.keys()
        and len(labels) == len(FLAGS)
        and receivers == ['convEnd', 'contactConvEnd'],
        '拒接通讯标签或断线接收规则白名单漂移',
    )
    return Batch(
        labels,
        {rid: batch.controls[rid] for rid in (*FLAGS, *receivers)},
        {ACTION: receivers},
        {},
    )


def validate(
    stock: Rows,
    layer: Rows,
    old: Rows,
    donor: Rows,
    greetings: Witness,
    options: Batch,
) -> list[Approval]:
    require(not check_rule_text(SOURCE, DONOR), '拒接通讯正文含未批准标记')
    for name, rows in (('RC9 原版', stock), ('隔离基底', layer)):
        require(
            [rid for rid, row in rows.items() if row['trigger'] == TRIGGER]
            == greetings['buckets'][TRIGGER],
            f'{name}：PickGreeting 规则集合或顺序漂移',
        )
        publishers, references = scan_bindings(rows, {TRIGGER})
        callers = greetings['refs'][TRIGGER]
        require(
            not publishers[TRIGGER] and references[TRIGGER] == callers,
            f'{name}：PickGreeting 调用者漂移',
        )
        for rid in callers:
            require(
                [rows[rid][field] for field in FIELDS] == greetings['controls'][rid],
                f'{name} {rid}：PickGreeting 调用路径漂移',
            )
        verify_controls(rows, options, stock=rows is stock)
    for rid in greetings['buckets'][TRIGGER]:
        require(
            all(
                stock[rid][field] == layer[rid][field]
                for field in ('conditions', 'script')
            ),
            f'{rid}：PickGreeting 竞争规则的条件或脚本漂移',
        )

    approvals = []
    for label in options.approvals:
        rid = label.rule_id
        flag = FLAGS[rid]
        for name, rows, score, text, choices in (
            ('RC8 原版', old, RC8_SCORE, SOURCE, label.source),
            ('RC8 旧译', donor, RC8_SCORE, DONOR, label.translation),
            ('RC9 原版', stock, RC9_SCORE, SOURCE, label.source),
            ('隔离基底', layer, RC9_SCORE, SOURCE, label.translation),
        ):
            row = rows.get(rid)
            require(
                row is not None
                and [row[field] for field in (*FIELDS, 'text')]
                == [TRIGGER, f'{flag} score:{score}', '', choices, text],
                f'{name} {rid}：拒接标记、分数、无脚本形状、断线选项或正文漂移',
            )
        approvals.append(Approval(rule_key(rid, 'text')[2], rid, SOURCE, DONOR))
    return approvals


def replay(
    baseline: Path, stock: Path, output: Path, structured_jars: Path
) -> tuple[int, int]:
    greetings, options = read_witness(), refusal_options(read_batch())
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    approvals = [
        Approval(rule_key(rid, 'text')[2], rid, SOURCE, DONOR) for rid in FLAGS
    ]

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        original, layer = map(rule_rows, (raw_stock, raw_base))
        require(
            validate(original, layer, old, donor, greetings, options) == approvals,
            '拒接通讯正文白名单漂移',
        )
        require(
            all(rule_key(rid, 'options')[2] in keys for rid in FLAGS),
            '隔离基底缺少已批准的断线选项回执',
        )
        verify_rule_receipts(original, layer, {('csv', RULES, key) for key in keys})
        return {}

    return write_layer(
        baseline, stock, output, approvals, guard, structured_jars=structured_jars
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('baseline', 'stock', 'output', 'structured-jars'):
        parser.add_argument(f'--{flag}', required=True, type=Path)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline, args.stock, args.output, args.structured_jars
        )
    except (OSError, KeyError, ValueError) as error:
        parser.error(str(error))
    print(f'PASS {total - count:,} + {count} = {total:,}; 673 个其他文件逐字节一致')
    print(args.output.resolve())


if __name__ == '__main__':
    main()

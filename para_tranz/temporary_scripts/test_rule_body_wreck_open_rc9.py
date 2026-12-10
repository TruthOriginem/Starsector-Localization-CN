"""Finite rule fixtures for the RC9 ghost wreck opening body replay."""

import csv
import io
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .rule_body_firebest_handoff_rc9 import Rows
from .rule_body_wreck_open_rc9 import (
    BOOM,
    BOOM_SCRIPT,
    EXPLORE_SCRIPT,
    EXTRA_STATE,
    FALLBACKS,
    GATE,
    MANIFEST,
    OPEN,
    OPEN_SCRIPT,
    SELECT,
    patch_rules,
    read_approvals,
)
from .rule_data_guards import rule_rows
from .rule_options_first_batch import ReviewRequired


def rule(trigger: str, conditions: str, script: str, options: str, text: str = ''):
    return dict(
        trigger=trigger,
        conditions=conditions,
        script=script,
        options=options,
        text=text,
    )


def csv_rules(rows: Rows) -> str:
    with io.StringIO(newline='') as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=['id', 'trigger', 'conditions', 'script', 'options', 'text'],
        )
        writer.writeheader()
        writer.writerows({'id': rid, **row} for rid, row in rows.items())
        return stream.getvalue()


class WreckOpenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = read_approvals()
        self.stock: Rows = {}
        for approval in self.approvals:
            rid = approval.rule_id
            kind = rid.removesuffix('_open')
            action = f'{kind}_cont1'
            self.stock[rid] = rule(
                OPEN,
                GATE.format(kind=kind),
                OPEN_SCRIPT,
                f'{action}:Explore\ndefaultLeave:Leave',
                approval.source,
            )
            self.stock[f'{action}Sel'] = rule(
                SELECT,
                f'$option == {action}',
                EXPLORE_SCRIPT + EXTRA_STATE.get(kind, ''),
                f'{kind}_cont2:Continue',
                'Explore is outside the batch.',
            )
        self.stock[BOOM] = rule(
            SELECT,
            '$option == GS_ADVENTURERS_cont1\nRollProbability 0.5',
            BOOM_SCRIPT,
            'GS_ADVENTURERS_contBoom:Continue',
        )
        for rid, fields in FALLBACKS.items():
            self.stock[rid] = rule(OPEN, *fields)
        self.stock['GS_VAMBRACE_open'] = rule(
            OPEN,
            '$id == derelict_vambrace score:1000\n!$explored',
            'ShowDefaultVisual\nFireAll gsVambraceHubOpts',
            '',
            self.approvals[0].source,
        )
        self.current = deepcopy(self.stock)
        self.old = rule_rows(csv_rules(self.stock))
        self.donor = deepcopy(self.stock)
        for a in self.approvals:
            self.donor[a.rule_id]['text'] = a.translation

    def apply(self, receipts: set[str] | None = None):
        return patch_rules(
            csv_rules(self.stock),
            csv_rules(self.current),
            self.old,
            self.donor,
            self.approvals,
            receipts if receipts is not None else set(),
        )

    def test_exact_change_and_idempotence_preserve_existing_labels(self) -> None:
        for a in self.approvals:
            self.current[a.rule_id]['options'] = (
                self.current[a.rule_id]['options']
                .replace(':Explore', ':探索')
                .replace(':Leave', ':离开')
            )
        self.current['GS_ACADEMY_cont1Sel']['text'] = '之前独立迁移的正文。'
        self.current[BOOM]['options'] = 'GS_ADVENTURERS_contBoom:继续'
        output, changes, already = self.apply()
        self.assertEqual((len(changes), already), (7, 0))
        keys = {c.key for c in changes}
        self.assertEqual(keys, {a.key for a in self.approvals})
        for a in self.approvals:
            self.current[a.rule_id]['text'] = a.translation
        self.assertEqual(output, csv_rules(self.current))
        self.assertEqual(self.apply(keys), (output, [], 7))
        with self.assertRaisesRegex(ReviewRequired, '回执'):
            self.apply()

    def test_partial_or_ledger_only_application_rejected(self) -> None:
        a = self.approvals[0]
        with self.assertRaisesRegex(ReviewRequired, '回执'):
            self.apply({a.key})
        self.current[a.rule_id]['text'] = a.translation
        with self.assertRaisesRegex(ReviewRequired, '部分条目'):
            self.apply({a.key})
        self.current[a.rule_id]['text'] = '来自另一个批次的译文。'
        with self.assertRaisesRegex(ReviewRequired, '拒绝覆盖'):
            self.apply()

    def test_donor_and_dual_version_source_drift_rejected(self) -> None:
        a = self.approvals[0]
        self.donor[a.rule_id]['text'] = a.source
        with self.assertRaisesRegex(ReviewRequired, '同源正文'):
            self.apply()
        self.donor[a.rule_id]['text'] = a.translation
        self.old[a.rule_id]['text'] = a.source + '!'
        with self.assertRaisesRegex(ReviewRequired, '同源正文'):
            self.apply()

    def test_gates_scripts_options_and_fallbacks_are_pinned(self) -> None:
        rid = 'GS_ACADEMY_open'
        for name, column, value in (
            (rid, 'conditions', GATE.format(kind='GS_ACADEMY').replace('1000', '12')),
            (rid, 'script', 'PrintWreckDescription'),
            (rid, 'options', '2:GS_ACADEMY_cont1:Explore\ndefaultLeave:Leave'),
            (rid, 'options', 'GS_ACADEMY_cont1:Explore\notherLeave:Leave'),
            (BOOM, 'conditions', '$option == GS_ADVENTURERS_cont1\nRollProbability 1'),
            (BOOM, 'script', BOOM_SCRIPT.replace('crew 1', 'crew 2')),
            ('GS_ZGR_MERC_cont1Sel', 'script', EXPLORE_SCRIPT),
            ('sal_default', 'script', 'ShowDefaultVisual'),
        ):
            with self.subTest(rule=name, column=column, value=value):
                self.current[name][column] = value
                with self.assertRaisesRegex(ReviewRequired, name):
                    self.apply()
                self.current[name][column] = self.stock[name][column]

    def test_added_publisher_receiver_and_selector_competitor_rejected(self) -> None:
        for row, pattern in (
            (
                rule('other', '', '', 'GS_ACADEMY_cont1:Explore'),
                'Explore 发布者',
            ),
            (rule(SELECT, '$option == GS_ACADEMY_cont1-shadow', '', ''), '后继派发'),
            (rule(OPEN, GATE.format(kind='GS_ACADEMY'), '', ''), '唯一入口'),
            (rule(OPEN, '$tag:salvageable score:1001', '', ''), '选择桶'),
        ):
            with self.subTest(row=row):
                self.current['intruder'] = row
                with self.assertRaisesRegex(ReviewRequired, pattern):
                    self.apply()
        self.current.pop('intruder')

    def test_manifest_rejects_token_loss_duplicates_and_unapproved_text(self) -> None:
        source = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as d:
            path = Path(d) / 'manifest.tsv'
            for invalid in (
                source.replace('靠近了 $aOrAn', '靠近了', 1),
                source + source.splitlines()[1] + '\n',
                source.replace('GS_ACADEMY_open', 'GS_VAMBRACE_open', 1),
            ):
                with self.subTest(manifest=invalid.splitlines()[1]):
                    path.write_text(invalid, encoding='utf-8')
                    with self.assertRaises(ReviewRequired):
                        read_approvals(path)

"""Tests for the two guarded comm-refusal bodies, without game or Java."""

import copy
import csv
import io
import unittest

from . import rule_body_comm_refusal_rc9 as batch
from .rule_body_firebest_handoff_rc9 import Rows
from .rule_body_greetings_rc9 import read_witness
from .rule_options_first_batch import ReviewRequired, apply_batch, rule_rows
from .rule_options_same_source import read_batch


def rule(rid: str, trigger: str = batch.TRIGGER) -> dict[str, str]:
    return dict(
        id=rid, trigger=trigger, conditions='', script='', text='', options='', notes=''
    )


def raw_csv(rows: Rows) -> str:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, tuple(rule('').keys()), lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(rows.values())
    return stream.getvalue()


class CommRefusalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.options = batch.refusal_options(read_batch())
        self.witness = read_witness()
        self.witness['buckets'][batch.TRIGGER] = [*batch.FLAGS, 'otherGreeting']
        self.stock: Rows = {}
        for rid in self.witness['buckets'][batch.TRIGGER]:
            self.stock[rid] = rule(rid)
        for rid in self.witness['refs'][batch.TRIGGER]:
            self.stock[rid] = rule(rid) | dict(
                zip(batch.FIELDS, self.witness['controls'][rid], strict=True)
            )
        for rid in self.options.routes[batch.ACTION]:
            witness = self.options.controls[rid]
            self.stock[rid] = rule(rid, witness.trigger) | dict(
                conditions=witness.conditions,
                script=witness.script,
            )
        for label in self.options.approvals:
            rid = label.rule_id
            self.stock[rid] |= dict(
                conditions=f'{batch.FLAGS[rid]} score:10000',
                options=label.source,
                text=batch.SOURCE,
            )
        self.base = copy.deepcopy(self.stock)
        self.old = copy.deepcopy(self.stock)
        self.donor = copy.deepcopy(self.stock)
        for label in self.options.approvals:
            rid = label.rule_id
            self.base[rid]['options'] = label.translation
            self.old[rid]['conditions'] = f'{batch.FLAGS[rid]} score:10'
            self.donor[rid] = self.old[rid] | dict(
                options=label.translation, text=batch.DONOR
            )

    def validate(self):
        return batch.validate(
            self.stock, self.base, self.old, self.donor, self.witness, self.options
        )

    def test_changes_only_two_text_cells_and_retains_rc9_scores(self) -> None:
        approvals = self.validate()
        self.base['otherGreeting']['text'] = '隔离层已有正文。'
        stock, baseline = raw_csv(self.stock), raw_csv(self.base)
        patched, changes, already = apply_batch(
            baseline, stock, approvals, column='text'
        )
        self.assertEqual(len(changes), 2)
        self.assertFalse(already)
        self.assertEqual(
            rule_rows(patched),
            {
                rid: row | {'text': batch.DONOR} if rid in batch.FLAGS else row
                for rid, row in self.base.items()
            },
        )

    def test_refuses_changed_predicate_score_action_script_or_text(self) -> None:
        rid = next(iter(batch.FLAGS))
        for rows, field, value in (
            (self.stock, 'conditions', '$temporarilyIgnoreYou score:10'),
            (self.base, 'conditions', '$ignoreOther score:10000'),
            (self.base, 'script', 'FireAll PopulateOptions'),
            (self.base, 'options', '1:cutCommLink:切断通讯链接'),
            (self.base, 'options', '0:cutCommLinkPolite:切断通讯链接'),
            (self.base, 'text', '已有其他译文'),
            (self.old, 'conditions', '$temporarilyIgnoreYou score:9'),
            (self.old, 'text', 'Your connection was interrupted.'),
            (self.donor, 'text', '未经批准的旧译'),
        ):
            with self.subTest(field=field, value=value):
                prior = rows[rid][field]
                rows[rid][field] = value
                with self.assertRaises(ReviewRequired):
                    self.validate()
                rows[rid][field] = prior

    def test_refuses_competitor_and_order_drift(self) -> None:
        self.base['otherGreeting']['conditions'] = '$anotherFlag score:11000'
        with self.assertRaisesRegex(ReviewRequired, '竞争规则'):
            self.validate()
        self.base['otherGreeting']['conditions'] = ''
        last = self.base.pop('otherGreeting')
        self.base = {'otherGreeting': last, **self.base}
        with self.assertRaisesRegex(ReviewRequired, '集合或顺序'):
            self.validate()

    def test_refuses_caller_or_receiver_drift(self) -> None:
        caller = 'convDefault'
        self.base[caller]['script'] += '\nClearText'
        with self.assertRaisesRegex(ReviewRequired, '调用路径'):
            self.validate()
        self.base[caller] = self.stock[caller].copy()
        self.base['contactConvEnd']['script'] = 'EndConversation NO_CONTINUE'
        with self.assertRaisesRegex(ReviewRequired, 'contactConvEnd'):
            self.validate()
        self.base['contactConvEnd'] = self.stock['contactConvEnd'].copy()
        self.base['newReceiver'] = rule('newReceiver', 'DialogOptionSelected') | {
            'conditions': '$option == cutCommLink',
        }
        with self.assertRaisesRegex(ReviewRequired, '派发候选'):
            self.validate()

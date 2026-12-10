"""Focused replay guards; no installed game, Java, or platform required."""

import copy
import csv
import io
import unittest

from . import rule_body_historian_rc9 as h
from .rule_options_first_batch import ReviewRequired, apply_batch, rule_rows


def raw_csv(rows: h.Rows) -> str:
    columns = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, columns, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(rows.values())
    return buffer.getvalue()


class HistorianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.doc = h.read_manifest()
        self.stock = {
            rid: dict(
                zip(h.FIELDS, controls, strict=True),
                id=rid,
                trigger=h.TRIGGER,
                text='',
                notes='',
            )
            for rid, controls in self.doc['bucket'].items()
        }
        for e in self.doc['entries']:
            self.stock[e['id']]['text'] = e['stock']
        self.layer = copy.deepcopy(self.stock)
        self.old = copy.deepcopy(self.stock)
        self.old[h.TRIGGER + '19']['conditions'] = (
            '!WasHistorianBlurbShown historyBlurb19'
        )
        row07 = self.old[h.TRIGGER + '07']
        row07['text'] = row07['text'].replace(
            'their quotidian moral framing', 'their quotidian morale framing', 1
        )
        self.donor = copy.deepcopy(self.old)
        for e in self.doc['entries']:
            self.donor[e['id']]['text'] = e['donor']

    def check(self):
        return h.validate(self.doc, self.stock, self.layer, self.old, self.donor)

    def test_exact_allowlist_text_only_and_token_replay_is_idempotent(self) -> None:
        approvals = self.check()
        self.assertEqual(len(approvals), 13)
        self.assertEqual({a.rule_id for a in approvals}, h.IDS)
        # Also keep an unrelated approved translation in the incoming overlay.
        self.layer[h.TRIGGER + '02']['text'] = '已核准的其他正文'
        baseline, stock = raw_csv(self.layer), raw_csv(self.stock)
        result, edits, already = apply_batch(baseline, stock, approvals, column='text')
        self.assertEqual(len(edits), 13)
        self.assertFalse(already)
        values = {a.rule_id: a.translation for a in approvals}
        self.assertEqual(
            rule_rows(result),
            {
                rid: row | {'text': values[rid]} if rid in values else row
                for rid, row in self.layer.items()
            },
        )
        again, edits, already = apply_batch(result, stock, approvals, column='text')
        self.assertEqual(again, result)
        self.assertFalse(edits)
        self.assertEqual(set(already), {a.key for a in approvals})

    def test_refuses_timer_gate_or_complete_bucket_drift(self) -> None:
        rid = h.TRIGGER + '19'
        original = self.layer[rid].copy()
        for flag in h.FLAGS19:
            with self.subTest(flag=flag):
                self.layer[rid]['conditions'] = original['conditions'].replace(
                    '\n' + flag, ''
                )
                with self.assertRaisesRegex(ReviewRequired, 'bucket'):
                    self.check()
        self.layer[rid] = original
        other = h.TRIGGER + '05'
        self.layer[other]['script'] = 'SetHistorianBlurbShownAfterDelay historyBlurb06'
        with self.assertRaisesRegex(ReviewRequired, 'bucket'):
            self.check()
        self.layer = copy.deepcopy(self.stock)
        _, row = self.layer.popitem()
        self.layer = {row['id']: row} | self.layer
        with self.assertRaisesRegex(ReviewRequired, 'order'):
            self.check()

    def test_refuses_extra_donor_or_source_edits_and_occupied_target(self) -> None:
        rid = h.TRIGGER + '07'
        previous = self.old[rid]['text']
        self.old[rid]['text'] += ' unaudited change'
        with self.assertRaisesRegex(ReviewRequired, 'RC8 stock'):
            self.check()
        self.old[rid]['text'] = previous
        self.layer[rid]['text'] += ' outside this batch'
        with self.assertRaisesRegex(ReviewRequired, 'baseline'):
            self.check()
        self.layer[rid] = self.stock[rid].copy()
        self.donor[rid]['text'] += ' 未核对的增补'
        with self.assertRaisesRegex(ReviewRequired, 'RC8 donor'):
            self.check()

    def test_refuses_missing_pronoun_and_ambiguous_patch_span(self) -> None:
        entry = copy.deepcopy(self.doc['entries'][0])
        span, _ = entry['spans'][0]
        entry['spans'] = [(span, '未保留代词')]
        with self.assertRaisesRegex(ReviewRequired, 'pronoun delta'):
            h.make_approval(entry)
        entry['donor'] += span
        with self.assertRaisesRegex(ReviewRequired, 'donor span'):
            h.make_approval(entry)

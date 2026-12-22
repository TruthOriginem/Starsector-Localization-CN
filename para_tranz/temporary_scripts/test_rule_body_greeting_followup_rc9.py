import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts import rule_body_greeting_followup_rc9 as followup
from para_tranz.temporary_scripts import rule_body_greetings_rc9 as greetings


class GreetingFollowupTest(unittest.TestCase):
    def test_precise_nonoverlapping_modes_and_alternatives(self) -> None:
        entries = followup.read_entries(followup.MANIFEST, followup.IDS)
        self.assertEqual(
            sum(len(followup.paragraph_shape(e.stock['text'])) for e in entries), 10
        )
        self.assertTrue(
            {e.approval.key for e in entries}.isdisjoint(
                a.key for a in greetings.read_approvals()
            )
        )
        self.assertEqual(sum(e.stock['trigger'] == 'PickGreeting' for e in entries), 5)
        self.assertNotIn('greetingDiktatNeutral', {e.approval.rule_id for e in entries})

    def test_missing_alternative_or_token_is_rejected(self) -> None:
        with followup.MANIFEST.open(encoding='utf-8', newline='') as stream:
            template = list(csv.reader(stream, delimiter='\t'))
        for rid, remove in (
            ('convDefaultGreetingScientist', lambda s: s.split('\nOR\n')[0]),
            ('convDefaultGreetingAristo', lambda s: s.replace('$playerName', '某某')),
        ):
            with self.subTest(rule=rid), tempfile.TemporaryDirectory() as work:
                rows = [row.copy() for row in template]
                row = next(r for r in rows if r[0] == f'rules.csv#{rid}$text')
                row[-1] = json.dumps(remove(json.loads(row[-1])), ensure_ascii=False)
                edited = Path(work) / 'edited.tsv'
                with edited.open('w', encoding='utf-8', newline='') as stream:
                    csv.writer(stream, delimiter='\t').writerows(rows)
                with self.assertRaisesRegex(greetings.ReviewRequired, '备选'):
                    followup.read_entries(edited, followup.IDS)

    def test_changed_rc8_donor_or_rc9_action_is_rejected(self) -> None:
        e = followup.read_entries(followup.MANIFEST, followup.IDS)[1]
        rid = e.approval.rule_id
        stock = {rid: e.stock}
        old = {rid: {**e.stock, 'text': e.old_source}}
        donor = {rid: {**e.stock, 'text': e.old_translation}}
        followup.check_targets([e], stock, stock, old, donor)
        with self.assertRaisesRegex(greetings.ReviewRequired, 'RC8'):
            followup.check_targets([e], stock, stock, old, {rid: e.stock})
        with self.assertRaisesRegex(greetings.ReviewRequired, 'RC9'):
            followup.check_targets(
                [e], stock, {rid: {**e.stock, 'script': 'FireAll Other'}}, old, donor
            )

    def test_previous_body_must_have_receipt(self) -> None:
        first = greetings.read_approvals()
        base = {a.rule_id: {'text': a.translation} for a in first}
        followup.check_previous(base, {a.key for a in first}, first)
        with self.assertRaisesRegex(greetings.ReviewRequired, '31'):
            followup.check_previous(base, {a.key for a in first[:-1]}, first)

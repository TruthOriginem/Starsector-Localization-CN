import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts import rule_body_greeting_followup_rc9 as followup
from para_tranz.temporary_scripts import rule_body_greeting_state_rc9 as state
from para_tranz.temporary_scripts import rule_body_greetings_rc9 as greetings


class GreetingStateTest(unittest.TestCase):
    def test_routes_write_exact_donor_and_do_not_overlap_followup(self) -> None:
        entries = followup.read_entries(state.MANIFEST, state.IDS)
        self.assertEqual(
            sum(len(followup.paragraph_shape(e.stock['text'])) for e in entries), 9
        )
        self.assertTrue(set(state.IDS).isdisjoint(followup.IDS))
        for e in entries:
            self.assertEqual(e.approval.source, e.old_source)
            self.assertEqual(e.approval.translation, e.old_translation)

    def test_scope_drift_rejected_even_if_stock_and_base_agree(self) -> None:
        e = followup.read_entries(state.MANIFEST, state.IDS)[1]
        rid = e.approval.rule_id
        changed = {
            rid: {**e.stock, 'script': e.stock['script'].replace('$entity.', '$local.')}
        }
        with self.assertRaisesRegex(greetings.ReviewRequired, 'RC9'):
            followup.check_targets(
                [e], changed, changed, {rid: e.stock}, {rid: e.stock}
            )

    def test_near_neighbor_gate_drift_rejected(self) -> None:
        controls = json.loads(state.CONTROLS.read_text(encoding='utf-8'))
        state.check_controls(controls)
        rid = 'greetingPirateHostileWeaker'
        controls[rid]['conditions'] = controls[rid]['conditions'].replace('< 0', '<= 0')
        with self.assertRaisesRegex(greetings.ReviewRequired, rid):
            state.check_controls(controls)

    def test_changed_old_source_does_not_use_state_approval(self) -> None:
        entries = followup.read_entries(state.MANIFEST, state.IDS)
        entries[0] = replace(entries[0], old_source='different English body')
        with (
            patch.object(state, 'read_entries', return_value=entries),
            self.assertRaisesRegex(greetings.ReviewRequired, '完全同源'),
        ):
            state.write_layer(Path('unused'), Path('unused'), Path('unused'))

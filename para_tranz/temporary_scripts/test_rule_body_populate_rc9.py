"""Display boundary and control-column guards for menu return bodies."""

import unittest

from . import rule_body_populate_rc9 as batch
from .rule_data_guards import BORNANEW_TRIGGER


def row(
    trigger: str, script: str = '', *, text: str = '', conditions: str = ''
) -> dict[str, str]:
    return dict(
        trigger=trigger, conditions=conditions, script=script, text=text, options=''
    )


class PopulateOptionsTest(unittest.TestCase):
    def test_manifest_has_unique_targets_and_publishers(self) -> None:
        approvals, publishers = batch.read_manifest()
        self.assertEqual(len(approvals), 30)
        self.assertEqual({a.rule_id for a in approvals}, publishers.keys())

    def test_last_paragraph_reader_is_rejected_until_followup_has_own_paragraph(
        self,
    ) -> None:
        rows = {
            'populate': row('PopulateOptions', 'FireBest After'),
            'after': row('After', 'Highlight "last paragraph"'),
        }
        with self.assertRaisesRegex(batch.ReviewRequired, '上一段'):
            batch.preceding_text_scope(rows, {})
        rows['after']['text'] = 'A new paragraph'
        self.assertEqual(batch.preceding_text_scope(rows, {})['After', ''], ['after'])
        rows['after']['conditions'] = 'Highlight "still previous"'
        with self.assertRaisesRegex(batch.ReviewRequired, '上一段'):
            batch.preceding_text_scope(rows, {})

    def test_literal_selected_route_keeps_ambient_rules(self) -> None:
        rows = {
            'populate': row(
                'PopulateOptions',
                '$option = menu_done 0\nFireBest DialogOptionSelected',
            ),
            'expected': row(BORNANEW_TRIGGER),
            'unrelated': row(BORNANEW_TRIGGER, 'SetTextHighlights "other"'),
            batch.LOAN: row(
                BORNANEW_TRIGGER,
                conditions='CallEvent $global.ttli_unpaidEventRef isMajorLoan',
            ),
        }
        direct = {'menu_done': ['expected']}
        scope = batch.preceding_text_scope(rows, direct)
        self.assertEqual(scope[BORNANEW_TRIGGER, 'menu_done'], ['expected', batch.LOAN])
        rows['populate']['script'] = 'FireBest DialogOptionSelected'
        with self.assertRaisesRegex(batch.ReviewRequired, '固定选项'):
            batch.preceding_text_scope(rows, direct)

    def test_only_preexisting_tooltip_or_paragraph_payload_can_differ(self) -> None:
        original = 'SetTooltip test_id "Ship $ship"\nSetEnabled test_id false'
        localized = 'SetTooltip test_id "$ship 级舰船"\nSetEnabled test_id false'
        self.assertTrue(batch.same_script_controls(original, localized))
        for modified in (
            localized.replace('false', 'true'),
            localized.replace('test_id', 'other_id', 1),
            localized.replace('$ship', '$name'),
            localized + '\nClearText',
            localized.replace('SetTooltip', 'Highlight'),
        ):
            with self.subTest(modified=modified):
                self.assertFalse(batch.same_script_controls(original, modified))

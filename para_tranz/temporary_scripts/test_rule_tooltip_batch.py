"""Guard tests for display-only tooltip writes."""

import unittest

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired, Site
from para_tranz.temporary_scripts.rule_tooltip_batch import (
    check_script,
    highlight_targets,
    quote_csv,
    replace_field,
    verify_overlay,
)


class RuleTooltipTest(unittest.TestCase):
    def test_only_labels_change_and_physical_layout_is_preserved(self) -> None:
        old = ' # note\n  SetTooltip foo "Hint"\t\n\nSetEnabled foo false'
        new = old.replace('Hint', '提示')
        commands = check_script(old, new, set())
        self.assertIsNotNone(commands)
        assert commands is not None
        old_field = quote_csv(old.replace('\n', '\r\n'))
        new_field = quote_csv(new.replace('\n', '\r\n'))
        before = 'id,script,text\r\nfoo,' + old_field + ',other\r\nbar,,unchanged\r\n'
        start = before.index(old_field)
        site = Site(start, start + len(old_field), old.replace('\n', '\r\n'))
        replacement = replace_field(before, site, commands)
        self.assertEqual(replacement, new_field)
        self.assertEqual(
            verify_overlay(before, [(site, replacement)], {'foo': new}),
            before.replace(old_field, new_field),
        )
        with self.assertRaises(ReviewRequired):
            verify_overlay(before, [(site, replacement + ',changed')], {'foo': new})

    def test_conditions_and_script_can_both_reference_highlights(self) -> None:
        highlighted = highlight_targets(
            [
                '# SetTooltipHighlights ignored\n SetTooltipHighlights "alpha" color',
                '\t!SetTooltipHighlights beta hi',
            ]
        )
        self.assertEqual(highlighted, {'alpha', 'beta'})
        self.assertIsNone(
            check_script(
                'SetTooltip alpha "Hint"', 'SetTooltip alpha "提示"', highlighted
            )
        )
        with self.assertRaises(ReviewRequired):
            highlight_targets(['SetTooltipHighlights $id hi'])

    def test_rejects_non_display_changes_and_nonliteral_text(self) -> None:
        old = 'SetTooltip foo "Hint"\nSetEnabled foo false'
        for bad in (
            'SetTooltip bar "提示"\nSetEnabled foo false',
            'SetTooltip foo "提示"\nSetEnabled bar false',
            'SetTooltip foo "提示"\nSetEnabled foo true',
            'SetTooltip foo "提示"\nFireAll PopulateOptions',
            'SetTooltip foo "提示 $var"\nSetEnabled foo false',
            'SetTooltip foo "提示 %s"\nSetEnabled foo false',
            'SetTooltip foo "提示 [a]"\nSetEnabled foo false',
            'SetTooltip foo " "\nSetEnabled foo false',
            'SetTooltip foo "提示\\t"\nSetEnabled foo false',
            'SetTooltip foo "提示" \nSetEnabled foo false',
        ):
            with self.subTest(script=bad):
                self.assertIsNone(check_script(old, bad, set()))
        self.assertIsNone(
            check_script('SetTooltip foo "Hint $x"', 'SetTooltip foo "提示 $x"', set())
        )
        self.assertIsNone(
            check_script(
                'SetTooltip foo "Hint"\nSetEnabled bar false',
                'SetTooltip foo "提示"\nSetEnabled bar false',
                set(),
            )
        )

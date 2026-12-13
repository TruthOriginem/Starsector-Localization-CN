"""Isolated review queues, without loading a game or modifying a snapshot."""

import unittest

from para_tranz.temporary_scripts.rc8_cutover.format_audit import brace_shape, diagnose


def inspect(original, translation):
    return diagnose(
        dict(original=original, translation=translation),
        {
            'class': 'a/B.class',
            'loads': [dict(method='show', descriptor='()V', instruction=2)],
        },
    )


class FormatAuditTest(unittest.TestCase):
    def test_braces_are_shapes_not_syntax_errors(self):
        for text, shape in (
            ('{', 'open_fragment'),
            ('}', 'close_fragment'),
            ('} a {b} {', 'both_unpaired'),
            ('{}', 'empty_pair'),
            ('{name}', 'marked_text'),
            ('{%s}、{%d}', 'wrapped_placeholders'),
            ('{{Ctrl-S}}', 'doubled_or_nested'),
            ('word', 'none'),
        ):
            with self.subTest(text=text):
                self.assertEqual(brace_shape(text), shape)

    def test_queues_capture_changes_behind_first_rejection(self):
        for source, target, queue in (
            ('%s %s', '{%s}', 'argument_change'),
            ('cost', '需 {%s}', 'argument_change'),
            ('%s at 5%', '%d 在 5%', 'argument_change'),
            ('%sYour', '{%s}你的', 'percent_syntax'),
            ('%40s', '%40s', 'percent_syntax'),
            ('10%*', '10%', 'footnote_change'),
            ('10%', '+10%', 'percent_change'),
            ('10% bonus', '10% 加成', 'percent_display_candidate'),
            ('[1] %s', '[1] {%s}', 'wrapped_placeholders'),
            ('word', '{词}', 'marked_text'),
            ('word', '词}', 'brace_structure'),
            ('<none>', '<未指定>', 'ui_or_markup'),
            ('Press', '按 [C]', 'ui_or_markup'),
            ('{{Ctrl-S}}', '{{Ctrl-S}} 键', 'double_brace_markup'),
            ('<highlight>%s</highlight>', '{%s}', 'highlight_tags'),
            ('^', '词', 'other_control'),
        ):
            with self.subTest(source=source, target=target):
                self.assertEqual(inspect(source, target)['queue'], queue)
        flags = inspect('%sYour', '{%s}你的')['percent']['flags']
        self.assertIn('ambiguous_placeholder_boundary', flags)
        self.assertNotIn('placeholder_mismatch', flags)

    def test_variables_and_tags_are_independent(self):
        item = inspect('$shortName. $player.name', '$shortName。$player.name')
        self.assertEqual(item['queue'], 'variables')
        self.assertTrue(item['variables']['sameSequence'])
        self.assertEqual(item['variables']['source'], ['$shortName', '$player.name'])
        item = inspect('<highlight>$aOrAn $name</highlight>', '<highlight>$name')
        self.assertFalse(item['variables']['sameSequence'])
        self.assertFalse(item['highlightTags']['sameSequence'])

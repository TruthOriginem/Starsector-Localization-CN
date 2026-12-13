import unittest
from copy import deepcopy

from para_tranz.temporary_scripts.rc8_cutover.model import (
    append_safe,
    restore,
    verify_after,
)

API = 'starfarer.api.json'
OBF = 'starfarer_obf.json'


def row(key, **changes):
    return {
        'key': key,
        'original': '原文',
        'translation': '译文',
        'stage': 1,
        'context': '上下文',
        'extra': {'values': [1, {'enabled': True}]},
    } | changes


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.before = {
            API: [row('starfarer.api.jar:Foo.class#"old"')],
            OBF: [row('starfarer_obf.jar:Bar.class#"old"')],
        }
        self.additions = {
            API: [row('starfarer.api.jar#000001')],
            OBF: [row('starfarer_obf.jar#000002')],
        }

    def test_append_verify_restore_and_independent_copies(self):
        before, additions = deepcopy(self.before), deepcopy(self.additions)
        after = append_safe(self.before, self.additions)
        self.assertEqual(append_safe(after, self.additions), after)
        observed = {
            name: deepcopy(list(reversed(rows))) for name, rows in after.items()
        }
        saved_observed = deepcopy(observed)
        self.assertIsNone(verify_after(self.before, self.additions, observed))
        recovered = restore(self.before, self.additions, observed)
        self.assertEqual(recovered, before)
        after[API][0]['extra']['values'].append('changed')
        recovered[OBF][0]['extra']['values'].append('changed')
        self.assertEqual(self.before, before)
        self.assertEqual(self.additions, additions)
        self.assertEqual(observed, saved_observed)
        separate = append_safe(self.before, self.additions)
        separate[API][1]['extra']['values'].append('changed')
        self.assertEqual(self.additions, additions)

    def test_mutations_and_rekeying_rejected(self):
        after = append_safe(self.before, self.additions)
        for index in (0, 1):
            for field, value in (
                ('original', 'changed'),
                ('translation', ''),
                ('context', 'changed'),
                ('stage', True),
                ('extra', {'values': [True, {'enabled': True}]}),
                ('key', 'starfarer.api.jar#999999'),
            ):
                with self.subTest(index=index, field=field):
                    observed = deepcopy(after)
                    observed[API][index][field] = value
                    with self.assertRaises(ValueError):
                        verify_after(self.before, self.additions, observed)
                    with self.assertRaises(ValueError):
                        restore(self.before, self.additions, observed)
        for field in ('original', 'translation', 'context', 'stage', 'extra'):
            observed = deepcopy(after)
            del observed[API][0][field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                verify_after(self.before, self.additions, observed)

    def test_missing_extra_duplicate_wrong_file_and_conflicts(self):
        after = append_safe(self.before, self.additions)
        variants = []
        observed = deepcopy(after)
        observed[API].pop()
        variants.append(observed)
        observed = deepcopy(after)
        observed[API].append(row('starfarer.api.jar#999999'))
        variants.append(observed)
        observed = deepcopy(after)
        observed[API].append(deepcopy(observed[API][0]))
        variants.append(observed)
        observed = deepcopy(after)
        observed[OBF].append(observed[API].pop())
        variants.append(observed)
        observed = deepcopy(after)
        del observed[OBF]
        variants.append(observed)
        for observed in variants:
            with self.subTest(observed=observed), self.assertRaises(ValueError):
                verify_after(self.before, self.additions, observed)
        for key in (
            'starfarer.api.jar:Foo.class#"old"',
            'starfarer_obf.jar#000001',
            'starfarer.api.jar#1',
        ):
            additions = deepcopy(self.additions)
            additions[API][0]['key'] = key
            with self.subTest(key=key), self.assertRaises(ValueError):
                append_safe(self.before, additions)
        additions = deepcopy(self.additions)
        additions[API].append(deepcopy(additions[API][0]))
        with self.assertRaises(ValueError):
            append_safe(self.before, additions)
        conflicting = deepcopy(self.additions)
        conflicting[API][0]['translation'] = 'conflict'
        with self.assertRaises(ValueError):
            append_safe(after, conflicting)

    def test_restore_selects_observed_rows_in_before_order(self):
        self.before[API].append(row('starfarer.api.jar:Other.class#"old"'))
        self.before[API].append(row('starfarer.api.jar#000003'))
        observed = append_safe(self.before, self.additions)
        observed[API].reverse()
        for entry in observed[API][1:]:
            entry['extra']['another'] = 'value'
        for entry in self.before[API]:
            entry['extra']['another'] = 'value'
        # Dictionary order can differ while content remains identical; this proves
        # restored rows come from observed rather than a copy of before.
        observed[API][-1] = dict(reversed(list(observed[API][-1].items())))
        saved = deepcopy(observed)
        recovered = restore(self.before, self.additions, observed)
        self.assertEqual(recovered, self.before)
        self.assertEqual(list(recovered[API][0]), list(observed[API][-1]))
        self.assertNotEqual(list(recovered[API][0]), list(self.before[API][0]))
        recovered[API][0]['extra']['values'].append('changed')
        self.assertEqual(observed, saved)

    def test_stage_set_and_zero_key_on_all_inputs(self):
        for stage in (-1, 0, 1, 2, 3, 5, 9):
            before = deepcopy(self.before)
            before[API][0]['stage'] = stage
            additions = deepcopy(self.additions)
            additions[API][0]['stage'] = stage
            after = append_safe(before, additions)
            verify_after(before, additions, after)
        for invalid in (4, 999, -2, True, False, 1.0, '1'):
            for source in ('before', 'additions', 'observed'):
                before = deepcopy(self.before)
                additions = deepcopy(self.additions)
                observed = append_safe(before, additions)
                target = {
                    'before': before,
                    'additions': additions,
                    'observed': observed,
                }
                target[source][API][0]['stage'] = invalid
                with (
                    self.subTest(stage=invalid, source=source),
                    self.assertRaises(ValueError),
                ):
                    verify_after(before, additions, observed)
        for source in ('before', 'additions', 'observed'):
            for filename, jar in (
                (API, 'starfarer.api.jar'),
                (OBF, 'starfarer_obf.jar'),
            ):
                before = deepcopy(self.before)
                additions = deepcopy(self.additions)
                observed = append_safe(before, additions)
                target = {
                    'before': before,
                    'additions': additions,
                    'observed': observed,
                }
                target[source][filename][0]['key'] = jar + '#000000'
                with (
                    self.subTest(source=source, filename=filename),
                    self.assertRaises(ValueError),
                ):
                    verify_after(before, additions, observed)


if __name__ == '__main__':
    unittest.main()

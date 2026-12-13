import copy
import unittest

from para_tranz.temporary_scripts.rc8_cutover.freeze_origins import trace


class TraceTest(unittest.TestCase):
    def setUp(self):
        self.before = dict(
            utf8Index=1,
            method='m',
            descriptor='()V',
            instruction=2,
            legacyOffset=3,
            equivalentMethod=True,
        )
        self.after = dict(self.before, utf8Index=9)
        self.rows: dict[str, dict] = {
            'held': dict(
                oldKey='held',
                original='text',
                class_='C',
                legacyUtf8Index=1,
                loads=[],
                status='missing',
            ),
            'target': dict(
                oldKey='target',
                original='text',
                class_='C',
                legacyUtf8Index=9,
                loads=[self.after],
                status='candidate',
            ),
        }
        for row in self.rows.values():
            row['class'] = row.pop('class_')
        self.pre: dict = dict(
            schema=1,
            classes={
                'C': dict(hasPatchedClass=True, nonLdcUtf8=[], loads=[self.before])
            },
        )

    def test_trace_and_special(self):
        result = trace(self.rows, self.pre, {})
        self.assertEqual(result['held']['sites'][0]['oldKey'], 'target')
        self.assertIsNone(result['held']['sites'][0]['provisionalKey'])
        self.rows['held']['status'] = 'needs_special'
        self.pre['classes']['C']['nonLdcUtf8'] = [1]
        self.assertEqual(
            trace(self.rows, self.pre, {'target': 'jar#1'})['held']['kind'],
            'needs_special',
        )

    def test_reject_bad_evidence(self):
        for change in (
            'text',
            'same_index',
            'pre_equivalence',
            'post_equivalence',
            'missing',
            'duplicate',
        ):
            with self.subTest(change=change):
                rows, pre = copy.deepcopy((self.rows, self.pre))
                if change == 'text':
                    rows['target']['original'] = 'other'
                if change == 'same_index':
                    rows['target']['legacyUtf8Index'] = rows['target']['loads'][0][
                        'utf8Index'
                    ] = 1
                if change == 'pre_equivalence':
                    pre['classes']['C']['loads'][0]['equivalentMethod'] = False
                if change == 'post_equivalence':
                    rows['target']['loads'][0]['equivalentMethod'] = False
                if change == 'missing':
                    rows['target']['loads'] = []
                if change == 'duplicate':
                    rows['target']['loads'].append(
                        copy.deepcopy(rows['target']['loads'][0])
                    )
                with self.assertRaises(ValueError):
                    trace(rows, pre, {})


if __name__ == '__main__':
    unittest.main()

"""Segment evidence counts all scan loads and stays within each method."""

import unittest
from dataclasses import replace

from para_tranz.jar_loader import v3_sites
from para_tranz.temporary_scripts.rc8_cutover.site_segments import segment_evidence


class SegmentEvidenceTest(unittest.TestCase):
    def test_boundaries_unmanaged_duplicates_and_anchor_itself(self):
        method = ('A', 'm', '()V')
        other = ('A', 'n', '()V')
        anchor = v3_sites.Anchor((), (), ())

        def load(i, text, m=method):
            return v3_sites.Load(m, i, text, anchor)

        loads = [
            load(0, 'x'),
            load(2, 'a'),
            load(4, 'x'),
            load(6, 'x'),
            load(8, 'b'),
            load(10, 'x'),
            load(0, 'x', other),
        ]
        evidence = segment_evidence(loads[::-1], {'j#1': loads[1], 'j#2': loads[4]})
        self.assertEqual(evidence[method, 0], (None, 'j#1', 1))
        self.assertEqual(evidence[method, 4], ('j#1', 'j#2', 2))
        self.assertEqual(evidence[method, 10], ('j#2', None, 1))
        self.assertEqual(evidence[method, 2], (None, 'j#2', 1))
        self.assertEqual(evidence[other, 0], (None, None, 1))

    def test_invalid_positions_and_anchors(self):
        load = v3_sites.Load(('A', 'm', '()V'), 1, 'x', v3_sites.Anchor((), (), ()))
        for loads, anchors in [
            ([load, load], {}),
            ([replace(load, ordinal=-1)], {}),
            ([replace(load, ordinal=True)], {}),
            ([load], {'j#1': replace(load, original='y')}),
            ([load], {'j#1': replace(load, ordinal=2)}),
            ([load], {'j#1': load, 'j#2': load}),
            ([load], {'j#1': load, 'k#2': load}),
        ]:
            with (
                self.subTest(loads=loads, anchors=anchors),
                self.assertRaises(ValueError),
            ):
                segment_evidence(loads, anchors)


if __name__ == '__main__':
    unittest.main()

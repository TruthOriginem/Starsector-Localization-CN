"""A same-build shortlist must not become a binding or break a structural tie."""

import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from para_tranz.jar_loader.v3_sites import Anchor, Load, Result
from para_tranz.temporary_scripts.rc8_cutover import site_bulk as bulk


class BulkTest(unittest.TestCase):
    def setUp(self):
        self.method = ('A', 'm', '()V')
        shape = Anchor((), (176,), ('176:0:false',))
        self.left = Load(self.method, 2, 'left', shape)
        self.mid = Load(self.method, 5, 'Confirm', shape)
        self.right = Load(self.method, 8, 'right', shape)
        self.old = {'a': self.left, 'b': self.mid, 'c': self.right}
        self.strict = {
            k: Result('unique', (v,), 'context') for k, v in self.old.items()
        }
        self.strict['b'] = Result('ambiguous_shape')
        self.edge = dict(
            consumer='opcode#176', operand=0, forward_to=None, merged=False
        )
        self.uses = {k: dict(edges=[self.edge]) for k in self.old}

    def locate(self, *others):
        loads = [*others, *reversed(self.old.values())]
        return bulk._locate(self.old, loads, self.strict, self.uses)['b']

    def test_method_text_and_unmanaged_competitors(self):
        result = self.locate(replace(self.mid, method=('A', 'm', '(I)V')))
        self.assertEqual(result['decision'], 'same_build_candidate')
        self.assertEqual(result['rule'], 'method_text')
        outside = replace(self.mid, ordinal=10)
        self.assertEqual(self.locate(outside)['rule'], 'bounded_repeat')
        other = replace(self.mid, ordinal=6, anchor=Anchor((), (), ()))
        self.assertEqual(self.locate(other)['decision'], 'ambiguous_interval')
        # The old ordinal must not win even when the other arm has no v2 key.
        self.strict['b'] = Result('ambiguous_same_text')
        self.assertEqual(
            self.locate(replace(self.mid, ordinal=4))['decision'], 'ambiguous_interval'
        )

    def test_no_recursive_anchors_or_open_repeat(self):
        self.strict['a'] = Result('ambiguous_shape')
        result = self.locate()
        self.assertEqual((result['left'], result['right']), (None, 'c'))
        self.assertEqual(result['decision'], 'same_build_candidate')
        self.assertEqual(
            self.locate(replace(self.mid, ordinal=10))['decision'], 'open_interval'
        )
        self.strict['c'] = Result('ambiguous_shape')
        self.assertEqual(self.locate()['decision'], 'no_anchor')

    def test_flow_and_control_are_separate(self):
        for edges in (
            [],
            [dict(self.edge, merged=True)],
            [dict(self.edge, forward_to=6)],
        ):
            self.uses['b'] = dict(edges=edges)
            self.assertEqual(self.locate()['decision'], 'flow_review')
        self.uses['b'] = dict(edges=[dict(self.edge, consumer='opcode#165')])
        self.assertIn('possible_control', self.locate()['flags'])
        self.strict['b'] = Result('no_consumer')
        self.assertEqual(self.locate()['decision'], 'no_consumer_review')

    def test_changed_arm_wrong_ordinal_reordering_and_conflicts(self):
        for changed in (
            [replace(self.mid, original='modified'), replace(self.mid, ordinal=7)],
            [replace(self.mid, ordinal=4)],
            [replace(self.mid, anchor=Anchor((), (), ()))],
            [
                replace(self.mid, original='left'),
                replace(self.left, original='Confirm'),
            ],
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                bulk._locate(
                    self.old, [self.left, *changed, self.right], self.strict, self.uses
                )
        self.strict['b'] = Result('changed_source')
        with self.assertRaisesRegex(ValueError, 'Unrecognized'):
            self.locate()
        self.strict['b'] = Result('unique', (self.left,))
        with self.assertRaisesRegex(ValueError, 'Strict anchor drift'):
            self.locate()

    def test_replay_fails_closed_on_report_or_second_jar_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'in'
            source.mkdir()
            ref = source / 'report.json'
            ref.write_bytes(b'{}')
            out = root / 'out'
            with (
                patch.object(bulk, 'read_json', return_value=[]),
                patch.object(bulk.origins, 'verify_jar', return_value={}),
                patch.object(
                    bulk, '_jar', side_effect=[{}, ValueError('bad jar'), {}, {}]
                ),
            ):
                for reason in ('bad jar', 'Bulk evidence drift'):
                    with self.assertRaisesRegex(ValueError, reason):
                        bulk.replay(
                            source, source, source, ref, ref, out, str(source), ref
                        )
                    self.assertEqual(list(root.iterdir()), [source])

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_BULK') == '1', 'sealed Windows RC8 inputs'
    )
    def test_real_shadow_and_matching(self):
        patched, shadow, pairs, api, obf = [
            Path(os.environ['RC8_' + key])
            for key in ('PATCHED', 'SHADOW', 'PAIRS', 'API_REPORT', 'OBF_REPORT')
        ]
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            audit = bulk.replay(patched, shadow, pairs, api, obf, root / 'ok', cp)
            self.assertEqual(audit['crossVersion'], 'not_assessed')
            self.assertFalse(audit['writes'] or audit['releaseReady'])
            for jar, unique, single, repeat, unused in (
                (bulk.API, 6570, 408, 149, 18),
                (bulk.OBF, 3876, 729, 160, 44),
            ):
                data = audit['jars'][jar]
                self.assertEqual(data['decisions']['strict_unique'], unique)
                self.assertEqual(data['decisions']['no_consumer_review'], unused)
                self.assertEqual(
                    data['candidates'], dict(method_text=single, bounded_repeat=repeat)
                )
                self.assertEqual(
                    sum(data['decisions'].values()), bulk.origins.JARS[jar]
                )
            entries = audit['jars'][bulk.API]['entries']
            self.assertEqual(entries[bulk.API + '#004806']['occurrences'], 4)
            self.assertIn(
                'possible_control',
                audit['jars'][bulk.OBF]['entries'][bulk.OBF + '#002419']['flags'],
            )
            with self.assertRaisesRegex(ValueError, 'Wrong baseline'):
                bulk.replay(
                    shadow / 'result', shadow, pairs, api, obf, root / 'bad', cp
                )
            self.assertFalse((root / 'bad').exists())


if __name__ == '__main__':
    unittest.main()

"""Offline notes cannot change the scope, bind a different site, or grant access."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from para_tranz.temporary_scripts.rc8_cutover import review_notes, site_bulk

_SCOPE = 'no_consumer_review'
_A, _B = 'a.jar#000001', 'a.jar#000002'


class NoteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'notes.json'
        entries, stores = {}, {}
        self.data = {'review': {'entries': entries}, 'stores': {'entries': stores}}
        self.jars = {'a.jar': self.data}
        self.rows: dict[str, dict] = {}
        for key, ordinal in ((_A, 3), (_B, 7)):
            source = dict(
                owner='A',
                method='m',
                descriptor='()V',
                ordinal=ordinal,
                original='Yes',
                draft='是',
            )
            store = dict(slot=2, status='unread', reads=[], kills=[20])
            stores[key] = store
            entries[key] = dict(
                reason=_SCOPE,
                source=source,
                sourcePhysical={'legacyOffset': ordinal * 2},
                target=dict(source, ordinal=ordinal + 1),
                disposition='ordinary',
                hold=None,
                group=None,
                targetFlags=[],
                ledgerDraftDiffers=False,
                targetStore=deepcopy(store),
            )
            self.rows[key] = dict(
                context=review_notes.context(self.data, key),
                evidence8=f'旧分支 {ordinal}',
                evidence9=f'新分支 {ordinal + 1}',
                counterexample='另一个同文分支',
                recommendation='保留原文',
                translation_review='区分是否可见',
                missing='复查异常边',
            )

    def validate(self, rows, scope=_SCOPE):
        self.path.write_text(json.dumps(rows), encoding='utf-8')
        return review_notes.validate(self.jars, scope, self.path)

    def test_advice_only_and_unbound(self):
        task = self.data['review']['entries'][_B]
        task.update(
            target=None,
            disposition='pending_locations',
            dispositionEvidence=['A', 'm', '()V', 'ambiguous', '2'],
        )
        del task['targetStore']
        context = review_notes.context(self.data, _B)
        self.assertNotIn('rc9', context)
        self.assertIsNone(context['store9'])
        self.rows[_B]['context'] = context
        before = deepcopy(self.jars)
        notes = self.validate(self.rows)
        self.assertEqual(self.jars, before)
        self.assertEqual(set(notes[_B]), review_notes._FIELDS)
        task['dispositionEvidence'] = ['removed']
        with self.assertRaisesRegex(ValueError, 'context drift'):
            self.validate(self.rows)

    def test_inventory_scope_and_cross_jar(self):
        for scope in ('other', 'window_tie'):
            with self.assertRaisesRegex(ValueError, 'scope|inventory'):
                self.validate(self.rows, scope)
        for rows in ({_A: self.rows[_A]}, {**self.rows, 'b.jar#000001': self.rows[_A]}):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                self.validate(rows)
        self.jars = {'b.jar': self.data}
        with self.assertRaisesRegex(ValueError, 'Wrong review Jar'):
            self.validate(self.rows)

    def test_no_extra_fields_or_empty_or_copied_evidence(self):
        for change in (
            dict(authorizeWrite=True),
            dict(inherit=False),
            dict(missing='  '),
            dict(evidence9=True),
            dict(counterexample=None),
            {k: self.rows[_B][k] for k in ('evidence8', 'evidence9')},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate({_A: {**self.rows[_A], **change}, _B: self.rows[_B]})
        self.path.write_text('{"a": {"b": 1, "b": 2}}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'duplicate JSON'):
            review_notes.validate(self.jars, _SCOPE, self.path)

    def test_same_text_wrong_branch_and_changed_context(self):
        for field, value in (
            ('rc8', self.rows[_B]['context']['rc8']),
            ('rc9', self.rows[_B]['context']['rc9']),
            ('rc9', ['A', 'm', '()V', 4, 'No', '否']),
            ('oldOffset', 9),
            ('hold', 'format'),
            ('group', {'members': [_A, _B]}),
            ('ledgerDraftDiffers', 0),
            ('flags', ['possible_control']),
            ('store8', dict(self.rows[_A]['context']['store8'], slot=4)),
            ('store9', dict(self.rows[_A]['context']['store9'], reads=[8])),
        ):
            rows = deepcopy(self.rows)
            rows[_A]['context'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'drift'):
                self.validate(rows)

    def set_up_consumers(self, scope):
        entries = self.data['entries'] = {}
        self.data['stores']['entries'].clear()
        for key, task in self.data['review']['entries'].items():
            edge = dict(
                use=30,
                operand=1,
                consumer='Panel#text#(S)V',
                merged=True,
                forward_to=None,
            )
            entries[key] = dict(
                left=None, right='next', flags=['merged'], evidence={'edges': [edge]}
            )
            task.update(reason=scope, targetUses={'edges': [dict(edge, use=35)]})
            self.rows[key]['context'] = review_notes.context(self.data, key)
        self.validate(self.rows, scope)

    def test_competitor_substitution_insertion_reordering_or_loss(self):
        scope = 'window_tie'
        self.data['windows'] = {
            'entries': {
                _A: {'competingLoads': [7, 11]},
                _B: {'competingLoads': [3, 11]},
            }
        }
        self.set_up_consumers(scope)
        for positions in ([7, 12], [7, 9, 11], [11, 7], [7], [7, 7]):
            rows = deepcopy(self.rows)
            rows[_A]['context']['competingLoads'] = positions
            with (
                self.subTest(positions=positions),
                self.assertRaisesRegex(ValueError, 'drift'),
            ):
                self.validate(rows, scope)

    def test_changed_branch_anchor_or_consumer(self):
        scope = 'flow_review'
        self.set_up_consumers(scope)
        for field, value in (
            ('anchors', ['previous', None]),
            ('flags8', ['possible_control']),
            ('terminals8', [[30, 2, 'Panel#text#(S)V', True]]),
            ('terminals9', [[35, 1, 'Panel#id#(S)V', True]]),
            ('terminals9', [[35, 1, 'Panel#text#(S)V', False]]),
        ):
            rows = deepcopy(self.rows)
            rows[_A]['context'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'drift'):
                self.validate(rows, scope)

    def test_candidate_window_is_not_a_binding(self):
        scope = 'candidate_control'
        self.data['windows'] = {
            'entries': {
                key: {'outcome': 'already_candidate', 'matches': 2} for key in (_A, _B)
            }
        }
        self.set_up_consumers(scope)
        rows = deepcopy(self.rows)
        rows[_A]['context']['candidateWindow']['matches'] = 1
        with self.assertRaisesRegex(ValueError, 'drift'):
            self.validate(rows, scope)

    def test_drift_review_rejects_overload_change_and_equal_text_swap(self):
        scope = 'candidate_drift'
        self.data['windows'] = {
            'entries': {key: {'outcome': 'window_candidate'} for key in self.rows}
        }
        self.set_up_consumers(scope)
        for field, value in ((2, '(I)V'), (3, 8), (4, 'Changed')):
            rows = deepcopy(self.rows)
            rows[_A]['context']['rc9'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'drift'):
                self.validate(rows, scope)

    def test_group_pins_both_in_scope_and_external_companions(self):
        scope = 'candidate_group'
        other = 'a.jar#000003'
        self.data['windows'] = {
            'entries': {key: {'outcome': 'window_candidate'} for key in self.rows}
        }
        review = self.data['review']
        for task in review['entries'].values():
            task['group'] = dict(group='test', members=[_A, _B, other])
        review['groupCompanions'] = {
            other: dict(review['entries'][_B]['target'], ordinal=12)
        }
        self.set_up_consumers(scope)
        for member in (_B, other):
            for index, value in ((3, 99), (5, '改译')):
                rows = deepcopy(self.rows)
                rows[_A]['context']['companions9'][member][index] = value
                with (
                    self.subTest(member=member, index=index),
                    self.assertRaisesRegex(ValueError, 'drift'),
                ):
                    self.validate(rows, scope)
        rows = deepcopy(self.rows)
        del rows[_A]['context']['companions9'][other]
        with self.assertRaisesRegex(ValueError, 'drift'):
            self.validate(rows, scope)

    def test_held_reason_and_special_disposition_cannot_be_reassigned(self):
        self.data['windows'] = {
            'entries': {key: {'outcome': 'window_candidate'} for key in self.rows}
        }
        task = self.data['review']['entries'][_A]
        task['hold'] = 'unsupported control marker in translation'
        self.set_up_consumers('candidate_held')
        task['hold'] = 'unsupported control marker in original'
        with self.assertRaisesRegex(ValueError, 'context drift'):
            self.validate(self.rows, 'candidate_held')
        for item in self.data['review']['entries'].values():
            item.update(target=None, disposition='merged', dispositionEvidence='next')
        self.set_up_consumers('candidate_special')
        task['disposition'] = 'retired_use'
        with self.assertRaisesRegex(ValueError, 'context drift'):
            self.validate(self.rows, 'candidate_special')

    def test_pending_observations_pin_actual_consumers_and_mapping_status(self):
        scope = 'candidate_pending'
        self.data['windows'] = {
            'entries': {key: {'outcome': 'already_candidate'} for key in self.rows}
        }
        self.data['review']['observations'] = {
            key: dict(
                physical=['a', 'x', '()V', i],
                tinyMethod=True,
                terminals=[{'instruction': i + 1}],
            )
            for i, key in enumerate(self.rows)
        }
        self.set_up_consumers(scope)
        self.assertEqual(
            review_notes.proposed_sites(self.path)[_A], ['a', 'x', '()V', 0]
        )
        for field, value in [
            ('physical', ['a', 'x', '()V', 1]),
            ('tinyMethod', False),
            ('terminals', [{'instruction': 2}]),
        ]:
            rows = deepcopy(self.rows)
            rows[_A]['context']['observed9'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'drift'):
                self.validate(rows, scope)
        self.path.write_text('{"a": {"context":{}}}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Missing observed9'):
            review_notes.proposed_sites(self.path)

    def test_cli_inputs_rejected_before_probe(self):
        root = self.path.parent
        arg = [_SCOPE, str(root)]
        with self.assertRaisesRegex(ValueError, 'Missing formal input'):
            site_bulk.replay(
                root, root, root, root, root, root, 'cp', review_candidates=True
            )
        with self.assertRaisesRegex(ValueError, 'Candidate notes require'):
            site_bulk.replay(
                root,
                root,
                root,
                root,
                root,
                root,
                'cp',
                review_formal=root,
                notes=[['candidate_control', str(root)]],
            )
        for formal, notes in (
            (None, [arg]),
            (root, [arg, arg]),
            (root, [['bad', str(root)]]),
        ):
            with self.assertRaisesRegex(ValueError, 'formal input|review scope'):
                site_bulk.replay(
                    root,
                    root,
                    root,
                    root,
                    root,
                    root,
                    'cp',
                    review_formal=formal,
                    notes=notes,
                )

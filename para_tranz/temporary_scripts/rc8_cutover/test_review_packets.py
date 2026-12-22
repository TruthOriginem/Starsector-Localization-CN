"""Offline evidence must neither bind a competing site nor approve a translation."""

import hashlib
import json
import os
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.rc8_cutover import review_packets as packets
from para_tranz.temporary_scripts.rc8_cutover import site_bulk


class PacketTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.formal = self.root / 'formal'
        self.formal.mkdir()
        self.seal = {}
        self.a = v3_snapshot._Site('a.jar#000001', 'A', 'm', '()V', 3, 'Yes', '买入')
        self.b = replace(self.a, key='a.jar#000002', ordinal=7, draft='卖出')

    def fixture(self, name, text):
        path = self.formal / name
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = text.encode('utf-8')
        path.write_bytes(raw)
        self.seal['formal/' + name] = hashlib.sha256(raw).hexdigest()
        (self.root / 'sealed.json').write_text(
            json.dumps({'formal_files': self.seal}), encoding='utf-8'
        )
        return path

    def test_ledgers_are_disjoint_complete_and_sealed(self):
        header = 'old_key\tdisposition\trow_details_json\n'
        row = self.a.key + '\tpending_locations\tunknown\n'
        new = 'key\tdisposition\trow_details_json\n'
        links = {self.a.key: 'legacy'}
        self.fixture('rc9-new-keys.tsv', new)
        for text in (
            '',
            header,
            header + row * 2,
            header + row.replace('a.jar', 'b.jar'),
        ):
            self.fixture('jar-all-dispositions.tsv', text)
            with self.subTest(text=text), self.assertRaises(ValueError):
                packets.ledger(self.formal, links)
        path = self.fixture('jar-all-dispositions.tsv', header + row)
        for key in (self.a.key, 'b.jar#900001'):
            self.fixture('rc9-new-keys.tsv', new + key + '\tordinary\t[]\n')
            with self.assertRaisesRegex(ValueError, 'new ledger'):
                packets.ledger(self.formal, links)
        self.fixture('rc9-new-keys.tsv', new)
        self.assertEqual(
            packets.ledger(self.formal, links)[self.a.key][0], 'pending_locations'
        )
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'seal mismatch'):
            packets.ledger(self.formal, links)

    def test_inverse_requires_unambiguous_method_and_descriptor(self):
        text = (
            'tiny\t2\t0\tobf\tintermediary\nc\to\tA\n\tf\tI\tz\tF\n\tm\t(Lo;)V\tx\tm\n'
        )
        tiny = self.fixture('a.jar.tiny', text)
        inverse = packets._inverse(self.root, tiny)
        with self.assertRaisesRegex(ValueError, 'physical method'):
            packets._request(self.a, inverse)
        self.assertEqual(
            packets._request(replace(self.a, descriptor='(LA;)V'), inverse),
            dict(owner='o', method='x', descriptor='(Lo;)V', ldc=3),
        )
        for extra in ('\tm\t(Lo;)V\ty\tm\n', '\tf\tI\tz\n', 'c\tp\tA\n'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                packets._inverse(self.root, self.fixture('a.jar.tiny', text + extra))

    def test_catalog_rejects_moved_arms_missing_writes_and_split_group(self):
        a, b = self.a, self.b
        left, right = a.render_write(a.draft), b.render_write(b.draft)
        ledger = {
            s.key: ('ordinary', s.render_write('old').rstrip('\n').split('\t')[1:])
            for s in (a, b)
        }
        self.fixture('a.jar.tsv', left + right)
        self.fixture('a.jar.groups.tsv', f'group\tkey\ng\t{a.key}\ng\t{b.key}\n')
        self.fixture('a.jar.held.tsv', '')

        def check(rows, writes, error):
            self.fixture('writes/a.jar.writes.tsv', writes)
            with self.assertRaisesRegex(ValueError, error):
                packets._catalog(self.root, self.formal, 'a.jar', rows)

        def merge(_stable, _bindings, path):
            path.write_bytes((left + right).encode())

        with patch.object(packets.v3_catalog, 'merge_manifest', side_effect=merge):
            check({a.key: ledger[a.key]}, left + right, 'ordinary inventory')
            check(
                {a.key: ledger[b.key], b.key: ledger[a.key]},
                left + right,
                'Ledger drift',
            )
            check(ledger, left, 'partition')
            check(ledger, a.render_write(b.draft) + right, 'Write drift')
            self.fixture(
                'a.jar.tsv',
                replace(a, ordinal=7).render_write(a.draft)
                + replace(b, ordinal=3).render_write(b.draft),
            )
            check(ledger, left + right, 'Catalog drift')
            self.fixture('a.jar.tsv', left + right)
            self.fixture('a.jar.held.tsv', f'{b.key}\t{b.key}: control\n')
            check(ledger, left + right, 'partition')
            check(ledger, left, 'Partial review group')
            self.fixture('a.jar.held.tsv', '')
            self.fixture('writes/a.jar.writes.tsv', right + left)
            sites, held, groups = packets._catalog(
                self.root, self.formal, 'a.jar', ledger
            )
            self.assertEqual(sites[a.key].draft, '买入')
            self.assertFalse(held)
            self.assertEqual(groups[a.key]['members'], [a.key, b.key])

    def test_candidate_scope_is_opt_in_and_never_replaces_unresolved(self):
        def scope(outcome, flags, enabled, disposition='ordinary', held=False):
            return packets._scope(
                outcome, flags, enabled, disposition=disposition, held=held
            )

        flags = ['log_only_candidate', 'possible_control']
        for outcome in packets._UNRESOLVED:
            self.assertEqual(scope(outcome, flags, True), outcome)
        for outcome in ('window_candidate', 'already_candidate'):
            self.assertIsNone(scope(outcome, flags, False))
            self.assertEqual(scope(outcome, flags, True), 'candidate_control')
            self.assertEqual(scope(outcome, flags[:1], True), 'candidate_log')
            self.assertEqual(scope(outcome, [], True), 'candidate_other')
            self.assertEqual(scope(outcome, [], True, held=True), 'candidate_held')
            self.assertEqual(scope(outcome, [], True, 'merged'), 'candidate_special')
            self.assertEqual(
                scope(outcome, flags, True, held=True), 'candidate_control'
            )
            self.assertEqual(scope(outcome, flags[:1], True, 'asm'), 'candidate_log')
            self.assertEqual(
                scope(outcome, [], True, 'pending_locations'), 'candidate_pending'
            )
            self.assertEqual(
                scope(outcome, flags, True, 'pending_locations'), 'candidate_control'
            )
        with self.assertRaisesRegex(ValueError, 'Unknown window'):
            scope('strict_unique', [], True)

    def test_site_drift_is_independent_of_translation_and_position_alone(self):
        self.assertFalse(packets._site_changed(self.a, replace(self.a, draft='新译')))
        for field, value in (
            ('original', 'No'),
            ('ordinal', 4),
            ('owner', 'B'),
            ('method', 'n'),
            ('descriptor', '(I)V'),
        ):
            with self.subTest(field=field):
                self.assertTrue(
                    packets._site_changed(self.a, replace(self.a, **{field: value}))
                )

    def test_ordinary_priority_preserves_site_drift_before_group_and_draft(self):
        edited = replace(self.a, draft='购入')
        self.assertEqual(
            packets._ordinary_scope(self.a, self.a, False), 'candidate_other'
        )
        self.assertEqual(
            packets._ordinary_scope(self.a, edited, False), 'candidate_draft'
        )
        self.assertEqual(
            packets._ordinary_scope(self.a, edited, True), 'candidate_group'
        )
        self.assertEqual(
            packets._ordinary_scope(self.a, replace(edited, ordinal=7), True),
            'candidate_drift',
        )

    def test_observations_cannot_claim_a_bound_or_conflicting_location(self):
        task = dict(
            reason='candidate_pending',
            source=dict(owner='A', method='m', descriptor='()V', original='Yes'),
            target=None,
            disposition='pending_locations',
        )
        inverse = {
            ('A', 'm', '()V'): ('a', 'x', '()V'),
            ('B', 'm', '()V'): ('b', 'x', '()V'),
        }
        site = ['a', 'x', '()V', 7]
        for wrong in (
            None,
            site[:3],
            [*site[:3], True],
            [*site[:3], -1],
            ['b', *site[1:]],
            ['a', 'y', '()V', 7],
            ['a', 'x', '(I)V', 7],
            [*site[:3], 3],
            site,
        ):
            with (
                self.subTest(wrong=wrong),
                self.assertRaisesRegex(ValueError, 'proposed site|conflicts'),
            ):
                packets._observe_pending(
                    self.root,
                    '',
                    None,
                    {self.a.key: task, self.b.key: task},
                    {self.a.key: site, self.b.key: wrong},
                    inverse,
                    {'bound': self.a},
                )

    def test_observation_uses_original_and_requires_reported_consumption(self):
        task = dict(
            reason='candidate_pending',
            source=dict(
                owner='A', method='m', descriptor='()V', original='Yes', draft='否'
            ),
            target=None,
            disposition='pending_locations',
        )
        site = ['a', 'x', '()V', 7]

        def observe():
            return packets._observe_pending(
                self.root, '', None, {self.a.key: task}, {self.a.key: site}, {}, {}
            )

        with (
            patch.object(packets.format_uses, '_probe', return_value='trace') as probe,
            patch.object(packets.format_uses, 'parse_uses') as parsed,
        ):
            parsed.return_value = {self.a.key: {'terminals': []}}
            with self.assertRaisesRegex(ValueError, 'No observed consumer'):
                observe()
            parsed.return_value = {self.a.key: {'terminals': [{'instruction': 15}]}}
            self.assertEqual(
                observe()[self.a.key],
                dict(physical=site, tinyMethod=False, terminals=[{'instruction': 15}]),
            )
            self.assertEqual(
                probe.call_args.args[-1], {self.a.key: {'translation': 'Yes'}}
            )
            self.assertIsNone(task['target'])

    def test_requires_both_sources_of_evidence(self):
        for window, store in ((True, False), (False, True), (False, False)):
            with self.assertRaisesRegex(ValueError, 'window and store'):
                site_bulk.replay(
                    self.root,
                    self.root,
                    self.root,
                    self.root,
                    self.root,
                    self.root,
                    'cp',
                    window_evidence=window,
                    store_evidence=store,
                    review_formal=self.formal,
                )

    @unittest.skipUnless(
        os.getenv('RC8_REVIEW_FORMAL'), 'sealed Windows RC8 and RC9 inputs'
    )
    def test_real_scope_and_no_approval(self):
        report = self.real_report(False)
        self.check_unresolved(report)

    @unittest.skipUnless(
        os.getenv('RC8_REVIEW_FORMAL'), 'sealed Windows RC8 and RC9 inputs'
    )
    def test_real_candidate_review(self):
        report = self.real_report(True)
        tasks = [
            t
            for data in report['jars'].values()
            for t in data['review']['entries'].values()
        ]
        self.assertEqual(
            Counter(t['reason'] for t in tasks),
            {
                'window_tie': 175,
                'flow_review': 149,
                'no_consumer_review': 62,
                'candidate_control': 18,
                'candidate_log': 58,
                'candidate_pending': 52,
                'candidate_special': 36,
                'candidate_held': 92,
                'candidate_drift': 171,
                'candidate_group': 29,
                'candidate_draft': 73,
                'candidate_other': 1157,
            },
        )
        self.assertEqual(sum(t['target'] is not None for t in tasks), 1899)
        self.assertEqual(sum(bool(t.get('hold')) for t in tasks), 110)
        self.assertEqual(len(report['advisoryNotes']['candidate_control']), 18)
        observations = {
            key: obs
            for data in report['jars'].values()
            for key, obs in data['review']['observations'].items()
        }
        self.assertEqual(
            observations.keys(), report['advisoryNotes']['candidate_pending'].keys()
        )
        self.assertEqual(sum(o['tinyMethod'] for o in observations.values()), 32)
        for key in observations:
            task = report['jars'][key.partition('#')[0]]['review']['entries'][key]
            self.assertIsNone(task['target'])
            self.assertNotIn('reviewedLiteral', task)
        special = [t for t in tasks if t['reason'] == 'candidate_special']
        self.assertEqual(
            Counter(t['disposition'] for t in special),
            {
                'asm': 13,
                'diagnostic_preserved': 7,
                'retired_save': 7,
                'stock_hidden_control': 4,
                'retired_use': 2,
                'merged': 1,
                'overwritten_or_unused': 2,
            },
        )
        for t in special:
            self.assertIsNone(t['target'])
            self.assertNotIn('reviewedLiteral', t)
        held = [t for t in tasks if t['reason'] == 'candidate_held']
        self.assertEqual(
            Counter(t['hold'].partition(': ')[2] for t in held),
            {
                'unsupported control marker in translation': 78,
                'unsupported control marker in original': 3,
                'unsupported percent sequence in original': 11,
            },
        )
        for t in held:
            self.assertEqual(t['disposition'], 'ordinary')
            self.assertNotEqual(t['reviewedLiteral'], t['target']['draft'])
        drift = [t for t in tasks if t['reason'] == 'candidate_drift']
        fields = ('owner', 'method', 'descriptor', 'ordinal', 'original')
        self.assertEqual(
            Counter(
                tuple(f for f in fields if t['source'][f] != t['target'][f])
                for t in drift
            ),
            {
                ('ordinal',): 155,
                ('method', 'descriptor', 'ordinal'): 8,
                ('descriptor', 'ordinal'): 4,
                ('ordinal', 'original'): 3,
                ('original',): 1,
            },
        )
        for t in drift:
            self.assertFalse(t['hold'])
            self.assertEqual(t['reviewedLiteral'], t['target']['draft'])
        grouped = [t for t in tasks if t['reason'] == 'candidate_group']
        self.assertEqual(len({t['group']['group'] for t in grouped}), 19)
        self.assertEqual(
            sum(t['source']['draft'] != t['target']['draft'] for t in grouped), 12
        )
        for jar, count in ((site_bulk.API, 12), (site_bulk.OBF, 6)):
            review = report['jars'][jar]['review']
            peers = review['groupCompanions']
            self.assertEqual(len(peers), count)
            self.assertFalse(peers.keys() & review['entries'].keys())
            self.assertEqual(
                peers.keys(),
                {
                    member
                    for t in review['entries'].values()
                    if t['reason'] == 'candidate_group'
                    for member in t['group']['members']
                    if member not in review['entries']
                },
            )
        for t in tasks:
            if t['reason'] in {'candidate_draft', 'candidate_other'}:
                self.assertIsNone(t['group'])
                self.assertEqual(
                    t['source']['draft'] != t['target']['draft'],
                    t['reason'] == 'candidate_draft',
                )
        logs = report['advisoryNotes']['candidate_log']
        obf = report['jars'][site_bulk.OBF]['review']['entries']
        self.assertEqual(
            Counter(obf[k]['disposition'] for k in logs),
            {'diagnostic_preserved': 34, 'ordinary': 24},
        )
        for key in logs:
            task = obf[key]
            if task['target'] is None:
                self.assertNotIn('reviewedLiteral', task)
            else:
                self.assertFalse(task['hold'])
                self.assertEqual(task['targetFlags'], ['log_only_candidate'])
                (edge,) = task['targetUses']['edges']
                self.assertEqual(
                    edge['consumer'],
                    'org/apache/log4j/Logger#info#(Ljava/lang/Object;)V',
                )
                self.assertEqual(edge['use'], task['physical']['ldc'] + 1)
        self.assertFalse(report['writes'] or report['releaseReady'])
        for task in tasks:
            self.assertFalse(task['inherit'] or task['authorizeWrite'])
            self.assertEqual(task['crossVersion'], 'unassessed')
            if task['target'] is not None:
                field = 'original' if task['hold'] else 'draft'
                self.assertEqual(task['reviewedLiteral'], task['target'][field])

    def real_report(self, expanded):
        scopes = [
            ('no_consumer_review', 'store'),
            ('flow_review', 'flow'),
            ('window_tie', 'window'),
        ]
        if expanded:
            scopes.append(('candidate_control', 'candidate_control'))
            scopes.append(('candidate_log', 'candidate_log'))
            scopes.append(('candidate_pending', 'candidate_pending'))
            scopes.append(('candidate_special', 'candidate_special'))
            scopes.append(('candidate_held', 'candidate_held'))
            scopes.append(('candidate_drift', 'candidate_drift'))
            scopes.append(('candidate_group', 'candidate_group'))
            scopes.append(('candidate_draft', 'candidate_draft'))
        patched, shadow, pairs, api, obf = [
            Path(os.environ['RC8_' + k])
            for k in ('PATCHED', 'SHADOW', 'PAIRS', 'API_REPORT', 'OBF_REPORT')
        ]
        return site_bulk.replay(
            patched,
            shadow,
            pairs,
            api,
            obf,
            self.root / 'result',
            os.environ['RC8_PROBE_CLASSPATH'],
            window_evidence=True,
            store_evidence=True,
            review_formal=Path(os.environ['RC8_REVIEW_FORMAL']),
            review_candidates=expanded,
            notes=[
                [
                    scope,
                    str(
                        PROJECT_DIRECTORY
                        / f'docs/paratranz/jar_v3_rc8_{name}_reviews.json'
                    ),
                ]
                for scope, name in scopes
            ],
        )

    def check_unresolved(self, report):
        self.assertCountEqual(
            [key for notes in report['advisoryNotes'].values() for key in notes],
            [
                key
                for data in report['jars'].values()
                for key in data['review']['entries']
            ],
        )
        for scope, counts in (
            (
                'no_consumer_review',
                {'ordinary': 42, 'pending_locations': 10, 'overwritten_or_unused': 10},
            ),
            ('flow_review', {'ordinary': 138, 'pending_locations': 9, 'asm': 2}),
            (
                'window_tie',
                {'ordinary': 160, 'pending_locations': 14, 'overwritten_or_unused': 1},
            ),
        ):
            notes = report['advisoryNotes'][scope]
            self.assertEqual(len(notes), sum(counts.values()))
            self.assertEqual(
                Counter(
                    entry['disposition']
                    for data in report['jars'].values()
                    for key, entry in data['review']['entries'].items()
                    if key in notes
                ),
                counts,
            )
        self.assertFalse(report['writes'] or report['releaseReady'])
        for jar, total, methods, ordinary, held, slots in (
            (site_bulk.API, 181, 50, 163, 10, 13),
            (site_bulk.OBF, 205, 52, 177, 8, 29),
        ):
            data = report['jars'][jar]
            review = data['review']
            entries = review['entries']
            self.assertEqual(len(entries), total)
            self.assertEqual(len(review['methods']), methods)
            self.assertCountEqual(
                [k for m in review['methods'] for k in m['keys']], list(entries)
            )
            self.assertEqual(sum('targetUses' in e for e in entries.values()), ordinary)
            self.assertEqual(sum(bool(e.get('hold')) for e in entries.values()), held)
            self.assertEqual(sum('targetStore' in e for e in entries.values()), slots)
            self.assertEqual(
                Counter(e['disposition'] for e in entries.values()), review['counts']
            )
            for key, e in entries.items():
                self.assertFalse(e['inherit'] or e['authorizeWrite'])
                self.assertEqual(e['crossVersion'], 'unassessed')
                self.assertEqual(
                    e['sourcePhysical']['instruction'], e['source']['ordinal']
                )
                window = data['windows']['entries'][key]
                if e['reason'] == 'window_tie':
                    self.assertEqual(
                        len(set(window['competingLoads'])), window['matches'] - 1
                    )
                    self.assertNotIn(e['source']['ordinal'], window['competingLoads'])
                if e['target'] is None:
                    self.assertNotIn('reviewedLiteral', e)
                    self.assertIn('dispositionEvidence', e)
                else:
                    self.assertEqual(
                        e['reviewedLiteral'],
                        e['target']['original' if e['hold'] else 'draft'],
                    )

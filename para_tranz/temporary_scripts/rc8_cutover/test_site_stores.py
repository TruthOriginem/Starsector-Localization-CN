"""Fail closed on incomplete CFG traces and preserve legacy bulk decisions."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import site_bulk, site_stores

_HEADER = 'key\tldc\tstore\tslot\tstatus\treads\tkills\n'


class StoresTest(unittest.TestCase):
    def test_exact_inventory_and_dataflow(self):
        req = {'a': {'ldc': 2}, 'b': {'ldc': 8}, 'c': {'ldc': 9}}
        raw = (
            _HEADER
            + 'a\t2\t3\t0\tunread\t\t7,9\n'
            + 'b\t8\t9\t1\tread\t1,5\t9\nc\t9\t\t\tunproven\t\t\n'
        )
        result = site_stores.parse(raw, req)
        self.assertEqual(result['a']['kills'], [7, 9])
        self.assertEqual(result['b']['reads'], [1, 5])
        self.assertEqual(result['c'], dict(ldc=9, status='unproven'))
        for old, new in (
            ('key', 'other'),
            ('a\t2', 'b\t2'),
            ('a\t2', 'a\t8'),
            ('2\t3', '2\t4'),
            ('a\t2', 'a\t02'),
            ('unread', 'read'),
            ('unread', 'missing'),
            ('1,5', '5,1'),
            ('7,9', '9,9'),
            ('\tunproven', '1\tunproven'),
            ('c\t9', 'x\t9'),
        ):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                site_stores.parse(raw.replace(old, new), req)
        with self.assertRaises(ValueError):
            site_stores.parse(raw, {**req, 'd': {'ldc': 10}})

    def test_never_expand_scope(self):
        entry = dict(
            strict='no_consumer', decision='no_consumer_review', evidence={'edges': []}
        )
        rows = {'k': {}, 'x': {}}
        entries = {'k': entry, 'x': dict(strict='unique', decision='strict_unique')}
        self.assertEqual(site_stores.select(rows, entries), {'k': {}})
        for edit in (
            dict(strict='unique'),
            dict(decision='flow_review'),
            dict(evidence={'edges': [{}]}),
        ):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                site_stores.select(rows, {**entries, 'k': {**entry, **edit}})

    def test_shadow_drift(self):
        row = _HEADER + 'a\t2\t3\t0\tunread\t\t7\n'
        with (
            patch.object(
                site_stores.format_uses,
                '_probe',
                side_effect=[row, row.replace('7', '8')],
            ),
            self.assertRaisesRegex(ValueError, 'Store graph drift'),
        ):
            site_stores.compare(
                Path(),
                'cp',
                Path('en'),
                Path('zh'),
                {'a': {'ldc': 2}},
                {'a': {'original': 'S'}},
            )

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_STORES') == '1', 'sealed Windows RC8 inputs'
    )
    def test_real_scope(self):
        patched, shadow, pairs, api, obf = [
            Path(os.environ['RC8_' + k])
            for k in ('PATCHED', 'SHADOW', 'PAIRS', 'API_REPORT', 'OBF_REPORT')
        ]
        with tempfile.TemporaryDirectory() as tmp:
            report = site_bulk.replay(
                patched,
                shadow,
                pairs,
                api,
                obf,
                Path(tmp).resolve() / 'result',
                os.environ['RC8_PROBE_CLASSPATH'],
                store_evidence=True,
            )
        for jar, counts, kills in (
            (site_bulk.API, {'unread': 17, 'unproven': 1}, 11),
            (site_bulk.OBF, {'unread': 44}, 23),
        ):
            data = report['jars'][jar]
            self.assertNotIn('windows', data)
            stores = data['stores']
            self.assertEqual(stores['counts'], counts)
            self.assertEqual(stores['unreadWithKill'], kills)
            self.assertEqual(
                set(stores['entries']),
                {
                    k
                    for k, e in data['entries'].items()
                    if e['decision'] == 'no_consumer_review'
                },
            )
        api = report['jars'][site_bulk.API]['stores']['entries']
        self.assertEqual(api[site_bulk.API + '#004027']['status'], 'unproven')
        self.assertNotIn(site_bulk.API + '#004028', api)
        self.assertFalse(report['writes'] or report['releaseReady'])

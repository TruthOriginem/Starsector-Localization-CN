"""Price pairs, state-dependent labels and fail-closed offline publication."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.rc8_cutover import display_state_review as ds


def _fixture():
    resolved, legacy = {}, {}
    for n, (index, original, old) in ds._SITES.items():
        owner, method, desc = ds._PRICE, 'advance', '(F)V'
        if n == 4994:
            owner, method, desc = ds._INIT, '<init>', ds._INIT_DESC
        elif n >= 5042:
            owner, method = ds._BUTTON, 'advanceImpl'
        legacy[str(n)] = dict(key=str(n), original=original, translation=old, stage=1)
        resolved[ds._key(n)] = {
            'class': owner + '.class',
            'oldKey': str(n),
            'loads': [dict(instruction=index, method=method, descriptor=desc)],
        }
    return resolved, legacy


class DisplayStateTest(unittest.TestCase):
    def test_roles_and_rejections(self):
        resolved, legacy = _fixture()
        reviews = ds._select(resolved, legacy)
        self.assertEqual(
            {k for k, s in reviews.items() if s['blocked']},
            {ds._key(n) for n in (4710, 5042, 5043)},
        )
        self.assertEqual(
            {k for k, s in reviews.items() if s['proposed'] is None},
            {ds._key(n) for n in (4994, 5042, 5043)},
        )
        self.assertEqual(reviews[ds._key(4710)]['proposed'], '基础价值：每单位 ')
        for row, change in (
            (legacy['4710'], {'translation': '基础价值：'}),
            (legacy['5042'], {'translation': '角色技能 +'}),
            (legacy['4994'], {'stage': 0}),
            (resolved[ds._key(5043)]['loads'][0], {'method': 'advance'}),
            (resolved[ds._key(4707)]['loads'][0], {'instruction': 148}),
        ):
            with (
                patch.dict(row, change),
                self.assertRaisesRegex(ValueError, 'unexpected binding'),
            ):
                ds._select(resolved, legacy)

    def test_isolated_price_pairs_and_rejection_of_old_marker(self):
        reviews = ds._select(*_fixture())
        prices = {k: s for k, s in reviews.items() if s['proposed'] is not None}
        self.assertEqual(
            [s['group'] for s in prices.values()],
            ['sell', 'sell', 'buy', 'buy', 'base', 'base'],
        )
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            manifest = work / 'manifest.tsv'
            sites = [
                v3_snapshot._Site(
                    k,
                    s['owner'],
                    s['method'],
                    s['descriptor'],
                    s['ldc'],
                    s['original'],
                    s['previous'],
                )
                for k, s in reviews.items()
            ]
            manifest.write_bytes(
                ''.join(s.render_write(s.draft) for s in sites).encode()
            )
            with patch.object(
                v3_snapshot, 'import_snapshot', wraps=v3_snapshot.import_snapshot
            ) as importer:
                plan = ds.trial_plan(manifest, work, prices)
                self.assertEqual(importer.call_count, 8)
            self.assertEqual(
                [
                    s.split('\t')[0]
                    for s in plan.read_text(encoding='utf-8').splitlines()
                ],
                list(prices),
            )
            with (
                patch.dict(prices[ds._key(4710)], proposed='基础价值：{'),
                self.assertRaisesRegex(ValueError, 'unsupported control marker'),
            ):
                ds.trial_plan(manifest, work, prices)

    def test_failed_consumer_does_not_publish(self):
        resolved, legacy = _fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            inputs = root / 'source'
            inputs.mkdir()
            self.enterContext(patch.object(ds, 'read_json', return_value=[]))
            self.enterContext(patch.object(ds, 'read_legacy', return_value=legacy))
            self.enterContext(
                patch.object(ds.origins, 'verify_jar', return_value=resolved)
            )
            self.enterContext(patch.object(ds, 'trial_plan'))
            self.enterContext(patch.object(ds, 'build_trial'))
            self.enterContext(patch.object(ds.format_uses, '_probe', return_value=''))
            with self.assertRaisesRegex(ValueError, 'use evidence header'):
                ds.replay(
                    inputs, inputs, inputs / 'report.json', root / 'report', str(inputs)
                )
            self.assertEqual(list(root.iterdir()), [inputs])

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_DISPLAY_STATE') == '1',
        'requires sealed inputs and compiled display probes',
    )
    def test_sealed_replay(self):
        shadow, patched, report = (
            Path(os.environ['RC8_' + name])
            for name in ('SHADOW', 'PATCHED', 'OBF_REPORT')
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            output = root / 'review'
            audit = ds.replay(
                shadow, patched, report, output, os.environ['RC8_PROBE_CLASSPATH']
            )
            self.assertEqual(list(root.iterdir()), [output])
            path = output / 'display-state.json'
            self.assertEqual(list(output.iterdir()), [path])
            self.assertEqual(ds.read_json(path), audit)
            self.assertFalse(audit['releaseReady'] or audit['platformVerified'])
            self.assertEqual((audit['draftWrites'], audit['trialWrites']), (0, 6))
            self.assertEqual(set(audit['probes']), {'stock', 'shadow', 'trial'})

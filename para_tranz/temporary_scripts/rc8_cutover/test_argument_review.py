"""RC8 argument groups: offline guards, atomic import, and optional real Jar checks."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import argument_review as ar


def _fixture():
    resolved, legacy = {}, {}
    for owner, method, descriptor, numbers in ar._GROUPS.values():
        for n in numbers:
            index, original, _ = ar._PROPOSALS[n]
            key = ar._key(n)
            old = {
                2420: '有 {%s} 件',
                2421: '价值 {%s}',
                2460: '花 {%s}',
                2461: '有 %s',
                3099: '到 {%s} 时',
            }.get(n, '旧译')
            row = dict(key=str(n), original=original, translation=old, stage=5)
            legacy[str(n)] = row
            resolved[key] = row | {
                'class': owner + '.class',
                'oldKey': str(n),
                'loads': [
                    dict(method=method, descriptor=descriptor, instruction=index)
                ],
            }
    return resolved, legacy


class ArgumentReviewTest(unittest.TestCase):
    def test_boundaries_and_binding_drift(self):
        resolved, legacy = _fixture()
        reviews = ar._select(resolved, legacy)
        self.assertEqual(len(reviews), 12)
        self.assertEqual(
            sum(s['queue'] == 'argument_change' for s in reviews.values()), 11
        )
        self.assertEqual(reviews[ar._key(2420)]['group'], 'craft')
        first = resolved[ar._key(2420)]
        for change in (
            {'class': 'other/' + first['class']},
            {'original': first['original'].strip()},
            {'loads': [first['loads'][0] | {'descriptor': '()V'}]},
            {'loads': [first['loads'][0] | {'instruction': 38}]},
        ):
            with (
                patch.dict(first, change),
                self.assertRaisesRegex(ValueError, 'binding'),
            ):
                ar._select(resolved, legacy)
        with (
            patch.dict(legacy['7086'], stage=0),
            self.assertRaisesRegex(ValueError, 'queue'),
        ):
            ar._select(resolved, legacy)
        with self.assertRaisesRegex(ValueError, 'queue'):
            ar._select(resolved | {ar._key(7100): resolved[ar._key(7086)]}, legacy)
        with (
            patch.dict(ar._GROUPS, duplicate=ar._GROUPS['cr']),
            self.assertRaisesRegex(ValueError, 'groups'),
        ):
            ar._select(resolved, legacy)

    def test_real_importer_drafts_complete_and_eleven_omissions(self):
        reviews = ar._select(*_fixture())
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            manifest = work / 'writes.tsv'
            rows = [
                ar.v3_snapshot._Site(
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
                ''.join(s.render_write(s.draft) for s in rows).encode()
            )
            run = ar.v3_snapshot.import_snapshot
            with patch.object(ar.v3_snapshot, 'import_snapshot', wraps=run) as importer:
                result = ar._trial(manifest, work, reviews)
                self.assertEqual(importer.call_count, 13)
            self.assertEqual(
                result.read_bytes(),
                ''.join(
                    s.render_write(reviews[s.key]['proposed']) for s in rows
                ).encode(),
            )
            for bad in ('', '无阈值', '进度 {%s} 点与 {%s} 点'):
                with (
                    patch.dict(reviews[ar._key(3099)], proposed=bad),
                    self.assertRaises(ValueError),
                ):
                    ar._trial(manifest, work, reviews)

    def test_failed_probe_cannot_publish_or_leave_trial(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'inputs'
            source.mkdir()
            output = root / 'audit'
            resolved, legacy = _fixture()
            self.enterContext(patch.object(ar, 'read_json', return_value=[]))
            self.enterContext(patch.object(ar, 'read_legacy', return_value=legacy))
            self.enterContext(patch.object(ar.origins, 'crosswalk'))
            self.enterContext(
                patch.object(ar.origins, 'verify_jar', return_value=resolved)
            )
            self.enterContext(patch.object(ar, '_trial'))

            def build(cp, shadow, patched, work, *args):
                jar = work / ar.API
                jar.touch()
                return jar

            self.enterContext(patch.object(ar, '_build', side_effect=build))
            self.enterContext(patch.object(ar, '_java', return_value=[]))
            self.enterContext(patch.object(ar, '_classpath', return_value='cp'))
            with self.assertRaisesRegex(ValueError, 'event arguments'):
                ar.replay(source, source, source / 'report', output, 'cp')
            self.assertEqual(list(root.iterdir()), [source])


@unittest.skipUnless(
    all(
        os.getenv('RC8_' + name)
        for name in (
            'SHADOW',
            'PATCHED',
            'API_REPORT',
            'PROBE_CLASSPATH',
            'PROBE_ARGUMENTS',
        )
    ),
    'requires sealed RC8 inputs and compiled argument probes',
)
class SealedArgumentReviewTest(unittest.TestCase):
    def test_sealed_calls_and_deterministic_report(self):
        shadow, patched, report = (
            Path(os.environ['RC8_' + name]).resolve(strict=True)
            for name in ('SHADOW', 'PATCHED', 'API_REPORT')
        )
        cp = os.environ['RC8_PROBE_CLASSPATH']
        masks = os.getenv('RC8_PROBE_HIGHLIGHTS') == '1'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            proofs = []
            for name in ('first', 'second'):
                output = root / name
                result = ar.replay(shadow, patched, report, output, cp, masks)
                path = output / 'arguments.json'
                self.assertEqual(list(output.iterdir()), [path])
                self.assertEqual(result, ar.read_json(path))
                self.assertFalse(result['releaseReady'] or result['platformVerified'])
                self.assertEqual(result['trialWrites'], 12)
                self.assertEqual(result['draftWrites'], 0)
                self.assertEqual(
                    result['highlightSamplesPerRenderer'], 17 if masks else None
                )
                proofs.append(path.read_bytes())
            self.assertEqual(proofs[0], proofs[1])
            self.assertEqual(
                sorted(p.name for p in root.iterdir()), ['first', 'second']
            )

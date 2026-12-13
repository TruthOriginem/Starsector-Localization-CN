"""Small two-Jar rehearsal, including a blocked write and an explicit empty write."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.jar_loader.class_file import JavaClassFile
from para_tranz.jar_loader.v3_snapshot import _Site
from para_tranz.temporary_scripts.rc8_cutover import rehearse as run


class RehearsalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve(strict=True)
        self.inputs = self.root / 'inputs'
        self.inputs.mkdir()
        self.output = self.root / 'result'
        self.enterContext(patch.dict(run.origins.JARS, {run.API: 1, run.OBF: 1}))
        self.enterContext(patch.dict(run.HISTORY, {run.API: {}, run.OBF: {}}))
        self.enterContext(patch.object(run.origins, 'skill_commas'))
        self.links = []
        for jar, translation, stage in ((run.API, '该舰', 2), (run.OBF, '', 5)):
            old = JavaClassFile.make_legacy_key(
                jar, 'a/B.class', 'The %s' if jar == run.API else 'Text', None
            )
            new = jar + '#000001'
            original = 'The %s' if jar == run.API else 'Text'
            self.links.append(dict(oldKey=old, newKey=new, status=run.origins.STATUS))
            site = _Site(new, 'stable/B', 'show', '()V', 7, original, translation)
            (self.inputs / f'{jar}.draft-writes.tsv').write_bytes(
                site.render_write(translation).encode()
            )
            (self.inputs / f'{jar}.tiny').write_bytes(
                b'tiny\t2\t0\tobf\tintermediary\nc\ta/B\tstable/B\n\tm\t()V\tf\tshow\n'
            )
            self.put(
                f'{jar}.sites.json',
                dict(
                    schema=1,
                    jar=jar,
                    status=run.origins.STATUS,
                    target='0.98a-RC8',
                    platform='windows',
                    nextEntryId=2,
                    sites={
                        '000001': dict(
                            owner='stable/B',
                            method='show',
                            descriptor='()V',
                            sameBaselineOrdinal=7,
                            expectedOriginal=original,
                            write='ldc',
                        )
                    },
                ),
            )
            file = jar.removesuffix('.jar') + '.json'
            context = (
                EXPORTED_STRING_CONTEXT_PREFIX
                + f'文件：{jar}\n类：a/B.class\n常量号：0005\n'
                f'原始数据："{original}"\n译文数据："{translation}"'
            )
            shared = dict(original=original, translation=translation, stage=stage)
            self.put(file, [dict(key=old, context=context, **shared)])
            reason = 'one_legacy_ldc_and_equivalent_method'
            row = dict(
                oldKey=old,
                legacyUtf8Index=5,
                occurrence=None,
                status='candidate',
                reason=reason,
                loads=[
                    dict(
                        utf8Index=5,
                        equivalentMethod=True,
                        method='f',
                        descriptor='()V',
                        instruction=7,
                    )
                ],
                **shared,
            )
            row['class'] = 'a/B.class'
            self.put(
                jar + '.report',
                dict(
                    schema=1,
                    jar=jar,
                    snapshot=file,
                    total=1,
                    counts={'candidate': 1},
                    reasons={reason: 1},
                    entries=[row],
                ),
            )
        self.put('paratranz-v3-keys.provisional.json', self.links)

    def put(self, name, value):
        (self.inputs / name).write_text(json.dumps(value), encoding='utf-8')

    def execute(self, **kwargs):
        return run.rehearse(
            self.inputs,
            self.inputs,
            self.inputs / (run.API + '.report'),
            self.inputs / (run.OBF + '.report'),
            self.output,
            **kwargs,
        )

    def test_two_jars_preserve_stages_and_reject_all_or_none(self):
        before = {p: p.read_bytes() for p in self.inputs.iterdir()}
        result = self.execute()
        self.assertEqual(result, run.read_json(self.output / 'rehearsal.json'))
        self.assertFalse(result['platformVerified'])
        self.assertFalse(result['releaseReady'])
        self.assertEqual((result['observedRows'], result['recoveredRows']), (4, 2))
        api, obf = (result['files'][jar] for jar in (run.API, run.OBF))
        self.assertEqual(api['simulatedStages'], {'2': 1})
        self.assertEqual(obf['simulatedStages'], {'5': 1})
        self.assertEqual(obf['emptyTranslations'], 1)
        self.assertIsNone(api['formatProbe'])
        self.assertEqual(api['formatQueues'], {'argument_change': 1})
        self.assertEqual(api['entries'][0]['formatReview']['owner'], 'a/B')
        self.assertEqual(obf['formatQueues'], {})
        self.assertIsNone(obf['entries'][0]['formatReview'])
        self.assertTrue(api['inheritedImportRejected'])
        self.assertFalse(obf['inheritedImportRejected'])
        self.assertEqual(
            api['defaultGuardFailures'], {'ordered percent placeholders differ': 1}
        )
        self.assertEqual({p: p.read_bytes() for p in self.inputs.iterdir()}, before)
        self.assertEqual(set(self.root.iterdir()), {self.inputs, self.output})
        self.assertEqual(list(self.output.iterdir()), [self.output / 'rehearsal.json'])
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(result, run.read_json(self.output / 'rehearsal.json'))

    def test_failed_probe_does_not_publish_partial_report(self):
        with patch.object(
            run, 'trace', side_effect=ValueError('probe failed')
        ) as probe:
            with self.assertRaisesRegex(ValueError, 'probe failed'):
                self.execute(probe_classpath='classes')
        self.assertEqual(
            probe.call_args.args[:2], ('classes', self.inputs / 'result' / run.API)
        )
        self.assertEqual(list(self.root.iterdir()), [self.inputs])

    def test_highlight_probe_requires_verified_sites_and_both_renderers(self):
        with self.assertRaisesRegex(ValueError, 'probe-highlights'):
            self.execute(
                probe_classpath='classes', probe_layout=self.inputs / 'manifest'
            )
        self.put('manifest', {})
        with self.assertRaisesRegex(ValueError, 'Invalid mode'):
            self.execute(
                probe_classpath='classes',
                probe_highlights=True,
                probe_layout=self.inputs / 'manifest',
            )
        with self.assertRaisesRegex(ValueError, 'probe-classpath'):
            self.execute(probe_highlights=True)
        with (
            patch.object(run, 'trace', return_value={}),
            patch.object(run.highlights, 'probe', side_effect=ValueError('renderer')),
            self.assertRaisesRegex(ValueError, 'renderer'),
        ):
            self.execute(probe_classpath='classes', probe_highlights=True)
        self.assertEqual(list(self.root.iterdir()), [self.inputs])

    def test_context_cannot_be_silently_carried_over_from_v2(self):
        export = run.v3_snapshot.export_snapshot

        def stale(manifest, path, **kwargs):
            count = export(manifest, path, **kwargs)
            rows = run.read_json(path)
            rows[0]['context'] = 'old context'
            path.write_bytes(run._encode(rows))
            return count

        with patch.object(run.v3_snapshot, 'export_snapshot', stale):
            with self.assertRaisesRegex(ValueError, 'context drift'):
                self.execute()
        self.assertEqual(list(self.root.iterdir()), [self.inputs])

    def test_late_failures_clean_both_jars(self):
        with patch.object(run, 'restore', side_effect=ValueError('conflict')):
            with self.assertRaisesRegex(ValueError, 'conflict'):
                self.execute()
        self.assertEqual(list(self.root.iterdir()), [self.inputs])
        path = self.inputs / 'starfarer_obf.json'
        rows = run.read_json(path)
        rows[0]['stage'] = 1
        self.put(path.name, rows)
        with self.assertRaisesRegex(ValueError, 'stage'):
            self.execute()
        self.assertEqual(list(self.root.iterdir()), [self.inputs])

    def test_unexplained_omissions_and_cross_jar_keys_fail(self):
        row = run.read_json(self.inputs / (run.API + '.report'))['entries'][0]
        with self.assertRaisesRegex(ValueError, 'Unexplained exclusion'):
            run._history(row)
        self.links[0]['newKey'] = self.links[1]['newKey']
        self.put('paratranz-v3-keys.provisional.json', self.links)
        with self.assertRaisesRegex(ValueError, 'cross-Jar'):
            self.execute()
        self.assertEqual(list(self.root.iterdir()), [self.inputs])

    def test_output_cannot_be_nested_in_inputs_or_escape_temp(self):
        for destination in (
            self.inputs / 'out',
            self.root / '..' / 'out',
            self.root / 'NUL',
            Path('relative'),
        ):
            self.output = destination
            with self.subTest(output=self.output), self.assertRaises(ValueError):
                self.execute()

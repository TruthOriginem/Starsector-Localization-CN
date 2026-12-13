"""Regression checks for the read-only RC8 variable review."""

import os
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import variable_review as vr


def _fixture():
    rows, legacy = {}, {}
    for n, (owner, method, ldc, _, _) in vr._SITES.items():
        package, descriptor = vr._SPECIAL, '()V'
        if n == 5476:
            package = vr._CMD
            descriptor = (
                '(Ljava/lang/String;Lcom/fs/starfarer/api/campaign/InteractionDialogAPI;'
                'Ljava/util/List;Ljava/util/Map;)Z'
            )
            original = 'Wait usage: ' + vr._WAIT_SYNTAX
            target = vr._WAIT_SYNTAX.replace('Wait', '等待')
        elif n in vr._ARTICLES:
            original, target = 'from $aOrAn $nameInText', '一处$nameInText'
        else:
            original, target = 'the $shortName', '该$shortName'
        old = dict(key=str(n), original=original, translation=target, stage=1)
        legacy[str(n)] = old
        rows[vr._key(n)] = old | {
            'oldKey': str(n),
            'class': package + owner + '.class',
            'loads': [dict(method=method, descriptor=descriptor, instruction=ldc)],
        }
    return rows, legacy


def _locations():
    rows = {vr._key(5994): dict(original='located ', translation='正')}
    for n in vr._PREFIXES:
        rows[vr._key(n)] = dict(
            original='orbiting ' if n in vr._ORBITING else 'located in ',
            translation='正在',
        )
    return rows


class VariableReviewTest(unittest.TestCase):
    def test_distinct_roles_and_syntax(self):
        reviews = vr._select(*_fixture())
        self.assertEqual(
            Counter(s['decision'] for s in reviews.values()),
            dict(review_syntax=1, review_article=3, review_entity=10),
        )
        wait = reviews[vr._key(5476)]
        self.assertTrue(wait['variables']['sameSequence'])
        self.assertTrue(wait['suggestedDiagnostic'].endswith(vr._WAIT_SYNTAX))
        self.assertFalse(reviews[vr._key(5880)]['variables']['sameSequence'])
        self.assertNotEqual(
            reviews[vr._key(5924)]['owner'], reviews[vr._key(5993)]['owner']
        )

    def test_wrong_identity_or_new_queue_fails_closed(self):
        rows, legacy = _fixture()
        site = rows[vr._key(5888)]
        for field, value in [
            ('method', 'initNothing'),
            ('instruction', 18),
            ('descriptor', '()Z'),
        ]:
            with (
                patch.dict(site['loads'][0], {field: value}),
                self.assertRaisesRegex(ValueError, 'site drift'),
            ):
                vr._select(rows, legacy)
        with (
            patch.dict(site, {'class': 'Other.class'}),
            self.assertRaisesRegex(ValueError, 'site drift'),
        ):
            vr._select(rows, legacy)
        rows.pop(vr._key(5888))
        with self.assertRaisesRegex(ValueError, 'queue drift'):
            vr._select(rows, legacy)

    def test_changed_tokens_and_wait_syntax_require_reassessment(self):
        rows, legacy = _fixture()
        for n, target in [
            (5876, '无变量'),
            (5876, '$ShortName'),
            (5876, '$shortNameSuffix'),
            (5876, '$shortName.name'),
            (5876, '$shortName$'),
            (5880, '$aOrAn $nameInText'),
            (5926, '$nameInText$nameInText'),
            (5476, '用法：' + vr._WAIT_SYNTAX),
            (5476, '等待 $handle $finished $inProgress $interrupted <text>'),
        ]:
            with (
                self.subTest(target=target),
                patch.dict(rows[vr._key(n)], translation=target),
                self.assertRaises(ValueError),
            ):
                vr._select(rows, legacy)

    def test_location_pattern_and_planet_article_are_separate(self):
        rows = _locations()
        controls = vr._location_controls(rows)
        self.assertEqual(len(controls), 31)
        self.assertEqual(controls['5823:original']['result'], 'orbiting 正阳')
        self.assertEqual(controls['5823:translation']['result'], '在正阳')
        self.assertEqual(controls['hypothetical:noPrefix']['result'], '位于阳星系')
        cases = vr._samples(rows)
        self.assertEqual(len(cases), 17)
        for n in (5995, 5999, 6003):
            self.assertEqual(cases[f'survey{n}'][3:6], ('', ' ', '类地行星'))
        rows[vr._key(5836)]['translation'] = '位于'
        with self.assertRaisesRegex(ValueError, 'prefix drift'):
            vr._location_controls(rows)

    def test_missing_probe_never_publishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'inputs'
            source.mkdir()
            rows, legacy = _fixture()
            rows.update(_locations())
            self.enterContext(patch.object(vr, 'read_json', return_value=[]))
            self.enterContext(patch.object(vr, 'read_legacy', return_value=legacy))
            self.enterContext(patch.object(vr.origins, 'crosswalk'))
            self.enterContext(patch.object(vr.origins, 'verify_jar', return_value=rows))
            self.enterContext(patch.object(vr, '_select', return_value={}))
            self.enterContext(patch.object(vr, '_verify_uses'))
            self.enterContext(patch.object(vr, '_classpath', return_value='cp'))
            self.enterContext(patch.object(vr, '_java', return_value=[]))
            with self.assertRaisesRegex(ValueError, 'Missing Wait evidence'):
                vr.replay(source, source, source / 'report', root / 'audit', 'cp')
            self.assertEqual(list(root.iterdir()), [source])


@unittest.skipUnless(
    os.getenv('RC8_PROBE_VARIABLES') == '1'
    and all(
        os.getenv('RC8_' + name)
        for name in ('SHADOW', 'PATCHED', 'API_REPORT', 'PROBE_CLASSPATH')
    ),
    'requires trusted Windows RC8 inputs, native libraries and variable probes',
)
class SealedVariableReviewTest(unittest.TestCase):
    def test_sealed_calls_and_deterministic_report(self):
        shadow, patched, report = (
            Path(os.environ['RC8_' + name]).resolve(strict=True)
            for name in ('SHADOW', 'PATCHED', 'API_REPORT')
        )
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            proofs = []
            for name in ('first', 'second'):
                output = root / name
                result = vr.replay(shadow, patched, report, output, cp)
                path = output / 'variables.json'
                self.assertEqual(list(output.iterdir()), [path])
                self.assertEqual(result, vr.read_json(path))
                self.assertFalse(result['releaseReady'] or result['platformVerified'])
                self.assertEqual(result['writes'], 0)
                self.assertEqual(len(result['reviews']), 14)
                self.assertEqual(len(result['witnesses']), 61)
                self.assertEqual(len(result['samples']), 17)
                self.assertEqual(
                    sum(s['capturedAtAddText'] for s in result['samples'].values()), 3
                )
                self.assertIn(
                    '位于附近位置 探测船',
                    result['samples']['recovery5939_5953']['substituted'],
                )
                self.assertEqual(len(result['locationControls']), 31)
                proofs.append(path.read_bytes())
            self.assertEqual(proofs[0], proofs[1])
            self.assertEqual(
                sorted(p.name for p in root.iterdir()), ['first', 'second']
            )
            core = shadow / 'game-rc8/starsector-core'
            runtime = os.pathsep.join([str(patched / vr.API), str(core / '*'), cp])
            failed = subprocess.run(
                [
                    'java',
                    '-Dfile.encoding=UTF-8',
                    '-cp',
                    runtime,
                    'VerifyRc8WaitUsage',
                    'base',
                    '错误：' + vr._WAIT_SYNTAX,
                ],
                cwd=root,
                capture_output=True,
                encoding='utf-8',
            )
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn('java.lang.AssertionError', failed.stderr)
            self.assertIn('Wait usage: ' + vr._WAIT_SYNTAX, failed.stderr)

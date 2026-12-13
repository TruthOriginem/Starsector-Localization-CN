"""RC8-only keyboard request encoding, failure cleanup and optional sealed replay."""

import base64
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import keyboard as kb


def _row(index=5):
    return {
        'class': 'a/键.class',
        'loads': [{'method': 'f', 'descriptor': '()V', 'instruction': index}],
        'original': 'one\ntwo\t',
        'translation': '',
    }


class KeyboardTest(unittest.TestCase):
    def test_strict_physical_site_and_lossless_payload(self):
        key = kb.OBF + '#000001'
        request = kb._request({key: _row()}).decode().removesuffix('\n')
        self.assertEqual(
            request.split('\t'),
            [
                key,
                'a/键',
                'f',
                '()V',
                '5',
                base64.b64encode(b'one\ntwo\t').decode(),
                '',
            ],
        )
        for rows in (
            {key: _row(), kb.OBF + '#000002': _row()},
            {key: _row(-1)},
            {key: _row(True)},
            {key: _row() | {'class': 'a\rb'}},
            {key: _row() | {'loads': []}},
            {key: _row() | {'loads': _row()['loads'] * 2}},
        ):
            with self.assertRaises(ValueError):
                kb._request(rows)

    def test_only_publish_after_all_modes_and_discard_temporary_jar(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'inputs'
            source.mkdir()
            output = root / 'audit'
            for path in (source / 'result' / kb.OBF, source / kb.OBF):
                path.parent.mkdir(exist_ok=True)
                path.touch()
            self.enterContext(patch.object(kb, 'read_json', return_value=[]))
            self.enterContext(patch.object(kb, 'read_legacy', return_value=range(5513)))
            self.enterContext(
                patch.object(kb.origins, 'verify_jar', return_value=range(5050))
            )
            self.enterContext(patch.object(kb.origins, 'skill_commas'))
            self.enterContext(patch.object(kb, '_request', return_value=b'plan'))
            self.enterContext(patch.object(kb, '_classpath', return_value='classpath'))
            modes = [
                'PASS original',
                'PASS shadow',
                'PASS candidate',
                'PASS all requested modes',
            ]

            def probe(work, cp, main, *args):
                self.assertFalse(output.exists())
                if main == kb._REPLAY:
                    Path(args[-1]).write_bytes(b'candidate')
                    return [kb._DELTA]
                self.assertTrue((work / 'candidate' / kb.OBF).is_file())
                return modes.copy()

            with patch.object(kb, '_java', side_effect=probe):
                args = source, source, source / 'report', output, 'cp'
                modes.remove('PASS candidate')
                with self.assertRaisesRegex(ValueError, 'behavioral evidence'):
                    kb.replay(*args)
                self.assertEqual(list(root.iterdir()), [source])
                modes.insert(2, 'PASS candidate')
                result = kb.replay(*args)
                self.assertFalse(result['releaseReady'])
                self.assertEqual(set(root.iterdir()), {source, output})
                self.assertEqual(list(output.iterdir()), [output / 'keyboard.json'])
                with self.assertRaises(ValueError):
                    kb.replay(*args)


@unittest.skipUnless(
    all(
        os.getenv('RC8_' + name)
        for name in ('SHADOW', 'PATCHED', 'OBF_REPORT', 'PROBE_CLASSPATH')
    ),
    'requires sealed RC8 inputs and compiled keyboard probes',
)
class SealedKeyboardTest(unittest.TestCase):
    def test_sealed_replay_and_atomic_rejections(self):
        shadow, patched, report = (
            Path(os.environ['RC8_' + name]).resolve(strict=True)
            for name in ('SHADOW', 'PATCHED', 'OBF_REPORT')
        )
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            output = work / 'proof'
            result = kb.replay(shadow, patched, report, output, cp)
            self.assertEqual(result, kb.read_json(output / 'keyboard.json'))
            self.assertEqual(result['replayedWrites'], 5046)
            self.assertEqual(list(work.iterdir()), [output])
            links = kb.origins.crosswalk(
                kb.read_json(shadow / 'paratranz-v3-keys.provisional.json')
            )
            rows = kb.origins.verify_jar(shadow, kb.read_json(report), kb.OBF, links)
            plan = kb._request(rows)
            target = next(
                line for line in plan.splitlines(keepends=True) if b'#003865\t' in line
            )
            changed = target.split(b'\t')
            changed[4] = b'8'
            sealed = shadow / 'result' / kb.OBF
            for label, payload, reference, reason in (
                (
                    'missing',
                    plan.replace(target, b''),
                    sealed,
                    b'incomplete historical',
                ),
                (
                    'moved',
                    plan.replace(target, b'\t'.join(changed)),
                    sealed,
                    b'sentinel drift',
                ),
                (
                    'wrong label',
                    plan.replace(target, target.rsplit(b'\t', 1)[0] + b'\tQQ==\n'),
                    sealed,
                    b'sentinel drift',
                ),
                (
                    'wrong jar',
                    plan,
                    patched / kb.OBF,
                    b'cannot reproduce sealed RC8 entry',
                ),
            ):
                with (
                    self.subTest(label=label),
                    tempfile.TemporaryDirectory(dir=work) as area,
                ):
                    root = Path(area)
                    request = root / 'input.tsv'
                    request.write_bytes(payload)
                    process = subprocess.run(
                        [
                            'java',
                            '-Dfile.encoding=UTF-8',
                            f'-Djava.io.tmpdir={work}',
                            '-cp',
                            cp,
                            kb._REPLAY,
                            patched / kb.OBF,
                            reference,
                            request,
                            root / kb.OBF,
                        ],
                        cwd=root,
                        capture_output=True,
                    )
                    self.assertNotEqual(process.returncode, 0)
                    self.assertIn(reason, process.stderr)
                    self.assertEqual(list(root.iterdir()), [request])

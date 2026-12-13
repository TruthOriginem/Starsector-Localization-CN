"""Opt-in end-to-end probe test using an isolated JDK fixture, never a game Jar."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from para_tranz.temporary_scripts.rc8_cutover.format_uses import trace


class ProbeTest(unittest.TestCase):
    @unittest.skipUnless(
        os.getenv('RC8_PROBE_CLASSPATH'), 'requires compiled RC8 probe'
    )
    def test_readback_and_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            source = work / 'Fixture.java'
            source.write_text(
                """public class Fixture {
                static boolean match(String value) { return "<未指定>".equals(value); }
                static void unused() { String s = ""; }
            }""",
                encoding='utf-8',
            )
            subprocess.run(
                [
                    'javac',
                    '-encoding',
                    'UTF-8',
                    '--release',
                    '17',
                    '-d',
                    temp,
                    str(source),
                ],
                check=True,
            )
            jar = work / 'fixture.jar'
            with ZipFile(jar, 'w') as writer:
                writer.write(work / 'Fixture.class', 'Fixture.class')
            first, second = 'fixture.jar#000001', 'fixture.jar#000002'
            sites: dict[str, dict] = {
                first: dict(
                    owner='Fixture',
                    method='match',
                    descriptor='(Ljava/lang/String;)Z',
                    ldc=0,
                ),
                second: dict(owner='Fixture', method='unused', descriptor='()V', ldc=0),
            }
            payload = {
                first: dict(translation='<未指定>'),
                second: dict(translation=''),
            }
            cp = os.environ['RC8_PROBE_CLASSPATH']
            self.assertEqual(trace(cp, jar, work, sites, payload)['verifiedLoads'], 2)
            self.assertIn('string_comparison', sites[first]['uses']['flags'])
            self.assertIn('unknown', sites[second]['uses']['flags'])
            payload[second]['translation'] = 'different'
            with self.assertRaises(subprocess.CalledProcessError) as error:
                trace(cp, jar, work, sites, payload)
            self.assertEqual(error.exception.stdout, b'')

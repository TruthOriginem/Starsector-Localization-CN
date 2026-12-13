"""Tests for preparing pinned M1 font descriptors."""

import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from para_tranz.temporary_scripts.rc8_cutover.fonts import _check_font, prepare_fonts


class GlyphTests(unittest.TestCase):
    def test_required_glyphs_are_unique_and_keep_their_metrics(self):
        text = (
            'info face="宋体" size=-14\n'
            'char id=32 xadvance=4\n'
            'char id=123 width=0 height=0 xadvance=0\n'
            'char id=125 width=0 height=0 xadvance=0\n'
        )
        _check_font(text.encode(), '宋体')
        for before, after in (
            ('宋体', '其他'),
            ('id=123', 'id=124'),
            ('id=125', 'id=123'),
            ('xadvance=4', 'xadvance=5'),
            ('width=0', 'width=1'),
            ('height=0', 'height=1'),
            ('xadvance=0', 'xadvance=1'),
        ):
            with self.subTest(before=before), self.assertRaises(ValueError):
                _check_font(text.replace(before, after).encode(), '宋体')


class FontTests(unittest.TestCase):
    def setUp(self):
        manifest = os.environ.get('RC8_M1_MANIFEST')
        if not manifest:
            self.skipTest('Set RC8_M1_MANIFEST to exercise the verified M1 manifest')
        self.manifest = Path(manifest)
        self.data = json.loads(self.manifest.read_text(encoding='utf-8'))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.area = self.root / 'area'
        self.area.mkdir()

    def modified(self, data):
        path = self.root / 'manifest.json'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        return path

    def test_real_manifest(self):
        paths = prepare_fonts(self.manifest, self.area)
        self.assertEqual(set(paths), {'lantinghei', 'simsong', 'zongyi'})
        for profile, path in paths.items():
            self.assertEqual(
                path, (self.area / profile / 'insignia15LTaa.fnt').resolve()
            )
            self.assertTrue(path.is_file())

    def test_manifest_negative_controls_leave_area_empty(self):
        changes = [
            ('mode', 'other'),
            ('target', 'other'),
            ('schema', True),
            ('complete', False),
            ('release_ready', True),
        ]
        for key, value in changes:
            data = deepcopy(self.data)
            data[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                prepare_fonts(self.modified(data), self.area)
            self.assertEqual(list(self.area.iterdir()), [])
        for kind in ('commit', 'profile', 'owner', 'hash'):
            data = deepcopy(self.data)
            if kind == 'commit':
                data['audit']['commits']['simsong'] = 'a' * 39
            elif kind == 'profile':
                del data['profiles']['simsong']
            elif kind == 'owner':
                data['profiles']['simsong']['graphics/fonts/insignia15LTaa.fnt'][
                    'owner'
                ] = 'static'
            else:
                data['profiles']['simsong']['graphics/fonts/insignia15LTaa.fnt'][
                    'sha256'
                ] = '0' * 64
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                prepare_fonts(self.modified(data), self.area)
            self.assertEqual(list(self.area.iterdir()), [])

    def test_nonempty_area_rejected(self):
        (self.area / 'keep').write_text('keep', encoding='utf-8')
        with self.assertRaises(ValueError):
            prepare_fonts(self.manifest, self.area)
        self.assertEqual((self.area / 'keep').read_text(encoding='utf-8'), 'keep')


if __name__ == '__main__':
    unittest.main()

import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rc8_fonts


def png(width=2, height=2, color=0):
    def chunk(kind, data):
        return (
            struct.pack('>I', len(data))
            + kind
            + data
            + struct.pack('>I', zlib.crc32(kind + data))
        )

    raw = (b'\x00' + bytes([color]) * width * 4) * height
    return (
        b'\x89PNG\r\n\x1a\n'
        + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
        + chunk(b'IDAT', zlib.compress(raw))
        + chunk(b'IEND', b'')
    )


def font(name, suffix=''):
    return (
        f'info face="test{suffix}"\ncommon scaleW=2 scaleH=2 pages=1\n'
        f'page id=0 file="{name}_0.png"\nchars count=1\n'
        'char id=65 x=0 y=0 width=2 height=2 page=0\n'
    )


class FontComparisonTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.default = Path(self.temp.name) / 'default'
        self.other = Path(self.temp.name) / 'other'
        for root, branch, color in (
            (self.default, 'master', 0),
            (self.other, 'font-simsong', 1),
        ):
            folder = root / 'graphics' / 'fonts'
            folder.mkdir(parents=True)
            (root / 'localization_version.json').write_text(
                json.dumps(
                    {'branch': branch, 'game_version': '0.98a-RC8', 'version': '1'}
                ),
                encoding='utf-8',
            )
            for name in rc8_fonts.FONT_NAMES:
                (folder / f'{name}.fnt').write_text(
                    font(name, branch), encoding='utf-8'
                )
                (folder / f'{name}_0.png').write_bytes(png(color=color))

    def check(self):
        return rc8_fonts.compare_fonts(self.default, self.other, 'simsong')

    def path(self, name='insignia15LTaa', ext='.fnt'):
        return self.other / 'graphics' / 'fonts' / f'{name}{ext}'

    def edit_font(self, old, new):
        path = self.path()
        path.write_text(
            path.read_text(encoding='utf-8').replace(old, new), encoding='utf-8'
        )

    def test_success_and_both_profiles(self):
        self.assertEqual(len(self.check()['fonts']), 3)
        json.dumps(self.check())
        metadata = self.other / 'localization_version.json'
        metadata.write_text(
            metadata.read_text(encoding='utf-8').replace('font-simsong', 'font-zongyi'),
            encoding='utf-8',
        )
        self.assertEqual(
            rc8_fonts.compare_fonts(self.default, self.other, 'zongyi')['profile'],
            'zongyi',
        )

    def test_invalid_metadata_and_profile(self):
        for profile in ('master', '', 'SIMSONG'):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                rc8_fonts.compare_fonts(self.default, self.other, profile)
        path = self.other / 'localization_version.json'
        original = path.read_text(encoding='utf-8')
        for bad in (
            original.replace('font-simsong', 'font-zongyi'),
            original.replace('RC8', 'RC9'),
            original.replace('"1"', '"2"'),
            '{"branch":"font-simsong","branch":"font-simsong"}',
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path.write_text(bad, encoding='utf-8')
                self.check()

    def test_every_difference_is_required(self):
        for name in rc8_fonts.FONT_NAMES:
            for ext in ('.fnt', '_0.png'):
                path = self.path(name, ext)
                original = path.read_bytes()
                with self.subTest(name=name, ext=ext), self.assertRaises(ValueError):
                    path.write_bytes(
                        (self.default / 'graphics' / 'fonts' / path.name).read_bytes()
                    )
                    self.check()
                path.write_bytes(original)
                with self.subTest(missing=path.name), self.assertRaises(ValueError):
                    path.unlink()
                    self.check()
                path.write_bytes(original)

    def test_invalid_font_records(self):
        changes = [
            ('scaleW=2', 'scaleW=3'),
            ('pages=1', 'pages=2'),
            ('id=0 file=', 'id=1 file='),
            ('_0.png', '_1.png'),
            ('count=1', 'count=2'),
            ('page=0', 'page=1'),
            ('width=2', 'width=3'),
            ('x=0', 'x=-1'),
            ('id=65', 'id=bad'),
            ('char id=65', 'char id=65 x=0 y=0 width=1 height=1 page=0\nchar id=65'),
        ]
        path = self.path()
        original = path.read_text(encoding='utf-8')
        for old, new in changes:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                self.edit_font(old, new)
                self.check()
            path.write_text(original, encoding='utf-8')

    def test_png_limits_and_deflate_overflow(self):
        def chunk(kind, payload):
            return (
                struct.pack('>I', len(payload))
                + kind
                + payload
                + struct.pack('>I', zlib.crc32(kind + payload))
            )

        def image(width, height, raw):
            header = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
            return (
                b'\x89PNG\r\n\x1a\n'
                + chunk(b'IHDR', header)
                + chunk(b'IDAT', zlib.compress(raw))
                + chunk(b'IEND', b'')
            )

        path = self.path(ext='_0.png')
        cases = (
            image(0, 2, b''),
            image(rc8_fonts.MAX_ATLAS_DIMENSION + 1, 1, b''),
            image(rc8_fonts.MAX_ATLAS_DIMENSION, rc8_fonts.MAX_ATLAS_DIMENSION, b''),
            image(2, 2, b'\x00' * 17),
            image(2, 2, b'\x00' * 19 + b'x' * 100000),
            image(2, 2, b'\x05' + b'\x00' * 17),
        )
        for data in cases:
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                path.write_bytes(data)
                self.check()

    def test_glyph_edges_and_metadata_branches(self):
        # 右下边缘可相接；超出一像素必须拒绝。
        self.edit_font('x=0 y=0 width=2 height=2', 'x=1 y=1 width=1 height=1')
        self.check()
        self.edit_font('x=1 y=1 width=1 height=1', 'x=1 y=1 width=1 height=2')
        with self.assertRaises(ValueError):
            self.check()
        self.edit_font('x=1 y=1 width=1 height=2', 'x=1 y=1 width=1 height=1')
        for root, replacement in (
            (self.default, 'font-simsong'),
            (self.other, 'master'),
        ):
            path = root / 'localization_version.json'
            data = path.read_text(encoding='utf-8')
            metadata = json.loads(data)
            metadata['branch'] = replacement
            path.write_text(json.dumps(metadata), encoding='utf-8')
            with self.assertRaises(ValueError):
                self.check()
            path.write_text(data, encoding='utf-8')

    def test_corrupt_png(self):
        path = self.path(ext='_0.png')
        original = path.read_bytes()
        for bad in (
            original[:-1],
            original + b'extra',
            original[:40] + bytes([original[40] ^ 1]) + original[41:],
            png(width=3),
        ):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                path.write_bytes(bad)
                self.check()


if __name__ == '__main__':
    unittest.main()

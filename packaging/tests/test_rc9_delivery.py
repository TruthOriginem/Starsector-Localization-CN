import hashlib
import json
import stat
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_zip
import rc9_delivery
import rehearsal_audit


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


class UnpackTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work = self.root / 'work'
        self.source = self.work / 'localization'
        (self.source / 'data').mkdir(parents=True)
        (self.source / 'empty').mkdir()
        (self.source / 'data' / 'text.txt').write_text('译文', encoding='utf-8')
        (self.source / 'top.txt').write_text('top', encoding='utf-8')
        self.expected = rehearsal_audit.tree(self.source)
        self.package = self.root / 'package.zip'
        self.destination = self.root / 'destination'
        preview_zip.build_zip(self.work, self.package)

    def rewrite(self, transform):
        with zipfile.ZipFile(self.package) as archive:
            entries = [(info, archive.read(info)) for info in archive.infolist()]
        entries = transform(entries)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.package, 'w') as archive:
                for info, data in entries:
                    archive.writestr(info, data)

    def test_real_preview_zip_round_trip(self):
        with zipfile.ZipFile(self.package) as archive:
            self.assertIn('localization/empty/', archive.namelist())
        self.assertFalse(self.destination.exists())
        rc9_delivery.unpack(self.package, self.destination, self.expected)
        self.assertEqual(rehearsal_audit.tree(self.destination), self.expected)

    def test_manifest_is_not_trusted(self):
        for bad in ('../escape', 'absolute/../file', 'TOP.txt', 'missing/parent'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                rc9_delivery.unpack(
                    self.package, self.destination, self.expected | {bad: digest('top')}
                )
            self.assertFalse(self.destination.exists())

    def test_existing_destination_rejected(self):
        self.destination.mkdir()
        marker = self.destination / 'marker'
        marker.write_bytes(b'preserve')
        with self.assertRaises(ValueError):
            rc9_delivery.unpack(self.package, self.destination, self.expected)
        self.assertEqual(marker.read_bytes(), b'preserve')

    def test_archive_mismatches_rejected(self):
        cases = {
            'duplicate': lambda e: (
                e + [next(x for x in e if x[0].filename.endswith('top.txt'))]
            ),
            'extra': lambda e: e + [('localization/extra.txt', b'extra')],
            'missing_file': lambda e: [
                x for x in e if not x[0].filename.endswith('top.txt')
            ],
            'missing_directory': lambda e: [
                x for x in e if x[0].filename != 'localization/empty/'
            ],
            'substitution': lambda e: [
                (i, b'replaced' if i.filename.endswith('top.txt') else b) for i, b in e
            ],
        }
        for name, transform in cases.items():
            with self.subTest(name=name):
                self.package.unlink()
                preview_zip.build_zip(self.work, self.package)
                self.rewrite(transform)
                destination = self.root / name
                with self.assertRaises(ValueError):
                    rc9_delivery.unpack(self.package, destination, self.expected)
                self.assertFalse((self.root / 'extra.txt').exists())
                if destination.exists():
                    self.assertFalse((destination / 'extra.txt').exists())

    def test_path_traversal_rejected_without_external_write(self):
        for index, name in enumerate(
            (
                'localization/../../escaped.txt',
                '../escaped.txt',
                'localization/../escaped.txt',
                'localization/..\\escaped.txt',
            )
        ):
            with self.subTest(name=name):
                self.package.unlink()
                preview_zip.build_zip(self.work, self.package)
                self.rewrite(lambda e, name=name: e + [(name, b'attack')])
                with self.assertRaises(ValueError):
                    rc9_delivery.unpack(
                        self.package, self.root / f'dest{index}', self.expected
                    )
                self.assertFalse((self.root / 'escaped.txt').exists())
                self.assertFalse((self.root.parent / 'escaped.txt').exists())

    def test_zip_symlink_rejected(self):
        info = zipfile.ZipInfo('localization/top.txt')
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.rewrite(
            lambda e: [
                (info, b'../../escaped.txt') if i.filename == info.filename else (i, b)
                for i, b in e
            ]
        )
        with self.assertRaises(ValueError):
            rc9_delivery.unpack(self.package, self.destination, self.expected)
        self.assertFalse((self.root / 'escaped.txt').exists())


class DataTest(unittest.TestCase):
    def test_same_size_data_drift(self):
        baseline = {
            rc9_delivery.SETTINGS: 'stock',
            rc9_delivery.PLANETS: '星体',
            'rules': '词条',
        }
        common = baseline | {
            rc9_delivery.SETTINGS: '配置',
            rc9_delivery.PLANETS: '英文',
        }
        rc9_delivery._check_data(baseline, common)
        for bad in (common | {'rules': '改写'}, common | {'extra': '多余'}, baseline):
            with self.assertRaises(ValueError):
                rc9_delivery._check_data(baseline, bad)

    def test_matching_receipts_do_not_replace_snapshot_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('snapshots', 'writes'):
                (root / name).mkdir()
            rows = [
                {'key': 'a#1', 'original': 'a', 'translation': 'b', 'stage': 3},
                {'key': 'a#2', 'stage': 0},
            ]
            (root / 'snapshots/a.json').write_text(json.dumps(rows), encoding='utf-8')
            holds = {
                'candidate_holds': 1,
                'previous_holds': 0,
                'previous_stages': {'a#2': 3},
                'original_writes': 2,
                'candidate_writes': 1,
            }
            writes = root / 'writes/a.writes.tsv'
            line = 'a#1\tc\tm\t()V\t1\tYQ==\tYg==\n'
            writes.write_text(line, encoding='utf-8')
            rc9_delivery._check_writes(root, 'a', 1, holds)
            for bad in (
                line * 2,
                line.replace('Yg==', 'YQ=='),
                '',
                line.replace('a#1', 'a#2'),
            ):
                writes.write_text(bad, encoding='utf-8')
                with self.assertRaises(ValueError):
                    rc9_delivery._check_writes(root, 'a', 1, holds)


class LayersTest(unittest.TestCase):
    def setUp(self):
        self.fonts = set(rc9_delivery.FONTS)
        self.differences = set(rc9_delivery.DIFFERENCES)
        self.layers = {}
        for name in ('lantinghei', 'simsong', 'zongyi'):
            layer = {'graphics': 'dir', 'graphics/fonts': 'dir'}
            for font in self.fonts:
                layer[font] = digest(
                    f'{font}:{name if font in self.differences else "shared"}'
                )
            self.layers[name] = layer

    def test_complete_three_layers(self):
        self.assertEqual(len(self.fonts), 20)
        self.assertEqual(len(self.differences), 6)
        self.assertTrue(self.differences <= self.fonts)
        self.assertTrue(all(name.startswith('graphics/fonts/') for name in self.fonts))
        rc9_delivery.check_layers(self.layers)

    def test_empty_extra_missing_and_wrong_profiles_rejected(self):
        cases = [
            {},
            {**self.layers, 'extra': self.layers['lantinghei']},
            {k: v for k, v in self.layers.items() if k != 'zongyi'},
            {**self.layers, 'simsong': {}},
            {
                **self.layers,
                'simsong': {
                    **self.layers['simsong'],
                    'graphics/fonts/extra.fnt': digest('extra'),
                },
            },
        ]
        for font in self.fonts | {'graphics', 'graphics/fonts'}:
            cases.append(
                {
                    **self.layers,
                    'simsong': {
                        k: v for k, v in self.layers['simsong'].items() if k != font
                    },
                }
            )
        for index, layers in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(ValueError):
                rc9_delivery.check_layers(layers)

    def test_each_different_font_must_differ_between_every_pair(self):
        names = tuple(self.layers)
        for font in self.differences:
            for left, right in (
                (names[0], names[1]),
                (names[0], names[2]),
                (names[1], names[2]),
            ):
                layers = {name: layer.copy() for name, layer in self.layers.items()}
                layers[right][font] = layers[left][font]
                with (
                    self.subTest(font=font, left=left, right=right),
                    self.assertRaises(ValueError),
                ):
                    rc9_delivery.check_layers(layers)

    def test_each_shared_font_must_match(self):
        for font in self.fonts - self.differences:
            for name in self.layers:
                layers = {key: layer.copy() for key, layer in self.layers.items()}
                layers[name][font] = digest('changed')
                with (
                    self.subTest(font=font, profile=name),
                    self.assertRaises(ValueError),
                ):
                    rc9_delivery.check_layers(layers)


if __name__ == '__main__':
    unittest.main()

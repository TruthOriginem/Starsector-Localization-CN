import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_zip
import rc9_delivery
import rehearsal_audit
import make_exe
from test_rehearsal_settings import translated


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


class InstallerTest(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name).resolve()
        self.out = self.root / 'output'
        self.settings = translated()
        self.fragment = '\r\n'.join(
            rc9_delivery.design_type_lines(self.settings)
        ).encode()

    def prepare(self, work):
        loc = work / 'localization'
        settings = loc / rc9_delivery.SETTINGS
        settings.parent.mkdir(parents=True)
        settings.write_bytes(self.settings)
        (loc / 'a.txt').write_bytes(b'shared')
        (loc / 'font.txt').write_text(work.name, encoding='utf-8')
        return rehearsal_audit.tree(loc)

    @staticmethod
    def paths(work):
        staging = work / 'packaging'
        return [
            staging / '../localization/a.txt',
            staging / '../localization/font.txt',
            staging / 'settings_patch/designTypeColors_zh.txt',
        ]

    @staticmethod
    def log(paths):
        return (
            ''.join(f'   Compressing: {p}\r\n' for p in paths) + 'Successful compile'
        ).encode()

    def test_manifest_rejects_missing_duplicate_settings_and_wrong_root(self):
        work = self.root / 'work'
        files = rc9_delivery._files(self.prepare(work))
        a, font, palette = self.paths(work)
        good = [a, font, palette]
        rc9_delivery._check_compilation(work, files, self.log(good), self.fragment)
        for paths in (
            [a, font],
            [a, a, palette],
            [*good, palette],
            [a, work / 'localization' / rc9_delivery.SETTINGS, palette],
            [a, font, work / 'foreign/settings_patch/designTypeColors_zh.txt'],
            [self.root / 'other/localization/a.txt', font, palette],
        ):
            with (
                self.subTest(paths=paths),
                self.assertRaisesRegex(ValueError, '编译清单'),
            ):
                rc9_delivery._check_compilation(
                    work, files, self.log(paths), self.fragment
                )

    def test_wrong_or_extra_color_is_rejected(self):
        work = self.root / 'work'
        files = rc9_delivery._files(self.prepare(work))
        for fragment in (
            self.fragment.replace(b'1,2', b'2,1', 1),
            self.fragment + b'\r\nunknown',
        ):
            with self.assertRaisesRegex(ValueError, '配色片段'):
                rc9_delivery._check_compilation(
                    work, files, self.log(self.paths(work)), fragment
                )

    def test_compiler_cannot_come_from_payload_or_relative_path(self):
        inputs = [self.root / str(i) for i in range(7)]
        for path in inputs:
            path.mkdir()
        unsafe = inputs[1] / 'ISCC.exe'
        unsafe.touch()
        for compiler in (unsafe, Path('ISCC.exe'), self.root / 'missing.exe'):
            with self.subTest(path=compiler), self.assertRaises(ValueError):
                rc9_delivery._sources(*inputs, self.out, compiler)
        self.assertFalse(self.out.exists())

    def compile(self, iscc):
        with rc9_delivery.staging(self.out) as (temp, ready):
            layers = {n: self.prepare(temp / 'pack' / n) for n in rc9_delivery.FACES}
            (ready / 'first.zip').touch()
            return rc9_delivery._compile_installers(temp, ready, iscc, {}, layers)

    def test_failed_last_profile_discards_entire_delivery(self):
        def compile_one(work, output, **kwargs):
            self.assertEqual(kwargs['game_version'], '0.98.5a-RC9')
            self.assertEqual(kwargs['version'], '0.0.0-preview')
            self.assertEqual(kwargs['font'], work.name)
            self.assertIsNone(kwargs.get('game'))
            paths = self.paths(work)
            if work.name == 'zongyi':
                paths.pop()
            kwargs['audit_translation'](self.log(paths), self.fragment)
            output.write_bytes(b'MZpreview')

        with mock.patch.object(
            rc9_delivery, 'build_exe', side_effect=compile_one
        ) as build:
            with self.assertRaisesRegex(ValueError, '编译清单'):
                self.compile(self.root / 'ISCC.exe')
            self.assertEqual(build.call_count, 3)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_real_iscc_three_profiles_without_installing(self):
        if not os.environ.get('ISCC_PATH') and not any(
            Path(path).is_file() for path in make_exe.ISCC_SEARCH_PATHS
        ):
            if os.environ.get('REQUIRE_ISCC') == '1':
                self.fail('Windows 打包检查需要 Inno Setup 6')
            self.skipTest('未安装 Inno Setup 6')
        report = self.compile(make_exe.find_iscc())
        self.assertEqual(report['profiles'].keys(), rc9_delivery.FACES.keys())
        for name, item in report['profiles'].items():
            exe = self.out / f'{name}-preview.exe'
            self.assertEqual(item['file'], exe.name)
            self.assertEqual(item['localization_files'], 2)
            self.assertEqual(
                item['sha256'], hashlib.sha256(exe.read_bytes()).hexdigest()
            )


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
        with mock.patch.object(
            rc9_delivery,
            'COMMON_DATA_SHA256',
            rc9_delivery._common_data_digest(baseline),
        ):
            rc9_delivery._check_data(baseline, common)
            for bad in (
                common | {'rules': '改写'},
                common | {'extra': '多余'},
                baseline,
            ):
                with self.assertRaisesRegex(ValueError, '原始对账'):
                    rc9_delivery._check_data(baseline, bad)

    def test_shared_drift_in_both_inputs(self):
        rules = 'data/campaign/rules.csv'
        source = {
            'data': 'dir',
            'data/campaign': 'dir',
            rules: digest('OpenInteractionDialog'),
        }
        pin = hashlib.sha256(rc9_delivery.encode(source)).hexdigest()

        def check(entries):
            before = entries | {rc9_delivery.SETTINGS: 'a', rc9_delivery.PLANETS: 'b'}
            after = entries | {rc9_delivery.SETTINGS: 'c', rc9_delivery.PLANETS: 'd'}
            rc9_delivery._check_data(before, after)

        with mock.patch.object(rc9_delivery, 'COMMON_DATA_SHA256', pin):
            check(dict(reversed(source.items())))
            for bad in (
                source | {rules: digest('OpenInteractionDialoX')},
                {k.upper() if k == rules else k: v for k, v in source.items()},
                source | {'data/empty': 'dir'},
                {k: v for k, v in source.items() if k != rules},
            ):
                with (
                    self.subTest(entries=bad),
                    self.assertRaisesRegex(ValueError, '共同文件'),
                ):
                    check(bad)


class ConfigReplayTest(unittest.TestCase):
    # 使用小型自包含合成夹具重放旧预览配置，不读取游戏原版或正式快照。
    _DESIGN_TYPES = (
        ('Common', '普通'),
        ('Low Tech', '低端技术'),
        ('Midline', '中线技术'),
        ('High Tech', '高新技术'),
        ('Design 05', '余辉'),
        ('Design 06', '开拓者'),
        ('Design 07', '海盗'),
        ('Design 08', '速子科技'),
        ('Design 09', '霸主'),
        ('Design 10', '第十四战斗群'),
        ('Design 11', '卢德左径'),
        ('Design 12', '卢德教会'),
        ('Design 13', '英仙座联盟'),
        ('Design 14', '狮心卫队'),
        ('Design 15', '未知'),
        ('Design 16', '人之领管制科技'),
        ('Design 17', '轨道工厂制造公司'),
        ('Design 18', '艾克索达因生物科技'),
        ('Design 19', 'Ko 联合实业'),
        ('Design 20', '波江座-乌托邦地貌改造集团'),
        ('Design 21', '姆巴耶-果戈尔'),
        ('Design 22', '比莱空间集团'),
        ('Design 23', '威胁'),
        ('Design 24', '渊幕原种'),
    )

    @staticmethod
    def _planet_text(*, localized: bool) -> str:
        entries = []
        for index in range(11):
            key = 'star_neutron' if index == 0 else f'star_{index:02d}'
            name = (
                ('中子星' if index == 0 else f'恒星{index:02d}')
                if localized
                else ('Neutron Star' if index == 0 else f'Star {index:02d}')
            )
            article = 'a' if localized else ('an' if index < 2 else 'a')
            entries.append(
                f'\t"{key}":{{\n'
                f'\t\t"name":"{name}",\n'
                f'\t\t"aOrAn":"{article}",\n'
                f'\t\t"tilt":0,\n'
                f'\t}},'
            )
        for index in range(34):
            key = 'ice_giant' if index == 0 else f'planet_{index:02d}'
            name = (
                ('冰态巨行星' if index == 0 else f'行星{index:02d}')
                if localized
                else ('Ice Giant' if index == 0 else f'Planet {index:02d}')
            )
            article = 'a' if localized else ('an' if index < 3 else 'a')
            entries.append(
                f'\t"{key}":{{\n'
                f'\t\t"name":"{name}",\n'
                f'\t\t"aOrAn":"{article}",\n'
                f'\t\t"tilt":0,\n'
                f'\t}},'
            )
        return '{\n' + '\n'.join(entries) + '\n}\n'

    @classmethod
    def _settings_text(cls, *, localized: bool) -> str:
        palette = []
        pairs = [
            (
                en,
                zh,
                [190, 190, 190, 255] if i == 0 else [10 + i, 20 + i, 30 + i, 255],
            )
            for i, (en, zh) in enumerate(cls._DESIGN_TYPES)
        ]
        if localized:
            for _, zh, rgba in pairs:
                palette.append(f'\t\t"{zh}":{json.dumps(rgba, separators=(",", ":"))},')
        for en, _, rgba in pairs:
            palette.append(f'\t\t"{en}":{json.dumps(rgba, separators=(",", ":"))},')
        flag = 'true' if localized else 'false'
        return (
            '{\n'
            f'\t"cjkMode":{flag},\n'
            f'\t"showCNTranslationCredits":{flag},\n'
            '\t"otherFlag":true,\n'
            '\t"designTypeColors":{\n' + '\n'.join(palette) + '\n\t},\n'
            '}\n'
        )

    @classmethod
    def _snapshot_text(cls) -> str:
        return json.dumps(
            [
                {
                    'key': rc9_delivery._make_field_path(
                        cls.settings + '$.designTypeColors', en
                    )
                    + '#key',
                    'original': en,
                    'translation': zh,
                    'stage': 1,
                }
                for en, zh in cls._DESIGN_TYPES
            ],
            ensure_ascii=False,
        )

    @classmethod
    def setUpClass(cls):
        synthetic_root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.enterClassContext(mock.patch.object(rc9_delivery, 'ROOT', synthetic_root))
        cls.core = synthetic_root / 'core'
        cls.planets, cls.settings = rc9_delivery.PLANETS, rc9_delivery.SETTINGS
        files = {
            (cls.core, cls.planets): cls._planet_text(localized=False),
            (synthetic_root / 'original', cls.planets): cls._planet_text(
                localized=False
            ),
            (synthetic_root / 'localization', cls.planets): cls._planet_text(
                localized=True
            ),
            (cls.core, cls.settings): cls._settings_text(localized=False),
            (synthetic_root / 'original', cls.settings): cls._settings_text(
                localized=False
            ),
            (synthetic_root / 'localization', cls.settings): cls._settings_text(
                localized=True
            ),
            (synthetic_root / 'para_tranz/output', cls.settings): cls._snapshot_text(),
        }
        for (folder, name), content in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode('utf-8'))
        cls.inputs = {
            name: [
                rc9_delivery._checked_text(folder / name)
                for folder in (
                    cls.core,
                    synthetic_root / 'original',
                    synthetic_root / 'localization',
                )
            ]
            for name in (cls.planets, cls.settings)
        }
        cls.snapshot = rc9_delivery._checked_text(
            synthetic_root / 'para_tranz/output' / cls.settings
        )
        cls.layers = {
            cls.planets: rc9_delivery._planet_layers(*cls.inputs[cls.planets]),
            cls.settings: rc9_delivery._settings_layers(
                *cls.inputs[cls.settings], cls.snapshot
            ),
        }

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.base, self.data = root / 'base', root / 'data'
        for name, layers in self.layers.items():
            for directory, text in zip((self.base, self.data), layers, strict=True):
                path = directory / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode('utf-8'))

    def check(self):
        rc9_delivery._check_configs(self.core, self.base, self.data)

    def replace(self, root, name, old, new):
        path = root / name
        raw = path.read_bytes()
        self.assertIn(old.encode(), raw)
        path.write_bytes(raw.replace(old.encode(), new.encode(), 1))

    def test_replay_preserves_articles_and_restores_only_star_names(self):
        self.check()
        before, after = self.layers[self.planets]
        self.assertIn('"name":"中子星"', before)
        self.assertIn('"name":"Neutron Star"', after)
        self.assertIn('"name":"冰态巨行星"', after)
        self.assertEqual(after.count('"aOrAn":"an"'), 5)
        self.assertEqual(
            sum(
                a != b
                for a, b in zip(before.splitlines(), after.splitlines(), strict=True)
            ),
            11,
        )

    def test_partial_star_restoration_is_rejected(self):
        self.replace(self.data, self.planets, 'Neutron Star', '中子星')
        with self.assertRaisesRegex(
            ValueError, '交付配置重放不符：data/config/planets'
        ):
            self.check()

    def test_consistent_non_name_drift_and_duplicate_rejected(self):
        for root in (self.base, self.data):
            self.replace(root, self.planets, '"tilt":0', '"tilt":1')
        with self.assertRaisesRegex(ValueError, '基线重放不符'):
            self.check()
        self.replace(self.base, self.planets, '"tilt":1', '"tilt":0')
        self.replace(self.data, self.planets, '"tilt":1', '"tilt":0,"name":"other"')
        with self.assertRaisesRegex(ValueError, '交付配置重放不符'):
            self.check()

    def test_matching_changed_colors_even_in_baseline_are_rejected(self):
        old, new = '"普通":[190,', '"普通":[191,'
        self.replace(self.data, self.settings, old, new)
        stock = (self.core / self.settings).read_bytes()
        edited = (self.data / self.settings).read_bytes()
        self.assertEqual(rc9_delivery.patch_settings(stock, edited), edited)
        with self.assertRaisesRegex(
            ValueError, '交付配置重放不符：data/config/settings'
        ):
            self.check()
        self.replace(self.base, self.settings, old, new)
        with self.assertRaisesRegex(ValueError, '基线重放不符：data/config/settings'):
            self.check()

    def test_wrong_alias_path_and_wrong_color_pair_rejected(self):
        for field in ('key', 'translation'):
            rows = json.loads(self.snapshot)
            rows[0][field], rows[1][field] = rows[1][field], rows[0][field]
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, '设计色|配色'),
            ):
                rc9_delivery._settings_layers(
                    *self.inputs[self.settings], json.dumps(rows)
                )

    def test_one_switch_already_active_is_not_a_clean_baseline(self):
        self.replace(self.base, self.settings, '"cjkMode":false', '"cjkMode":true')
        with self.assertRaisesRegex(ValueError, '基线重放不符'):
            self.check()


class FontReviewTest(unittest.TestCase):
    def test_stock_font_is_not_a_fallback_for_the_layer(self):
        key = 'starfarer_obf.jar#003331'
        other = 'starfarer.api.jar#003331'
        layer = {'body': {ord('按'): (15, 15)}, 'heading': {ord('住'): (20, 20)}}
        stock = {ord('A'): (5, 7)}
        texts = {key: '按住 按', other: '按住A／／\n', 'empty': ''}
        review = rc9_delivery._font_review(layer, stock, texts)
        self.assertEqual(review['active_jar_translations'], 3)
        self.assertEqual(review['victor10_checked_keys'], [key])
        self.assertEqual(review['missing_from_layer_union'], {other: 'A／'})
        self.assertEqual(review['missing_from_victor10'], {key: '住按'})
        self.assertEqual(review['small_cjk_rectangles'], {})

    def test_small_rectangles_are_distinct_from_missing_glyphs(self):
        sizes = {
            ord(c): (w, h)
            for c, w, h in [
                ('黑', 2, 4),
                ('，', 1, 3),
                ('中', 2, 5),
                ('{', 0, 0),
                (' ', 1, 1),
            ]
        }
        review = rc9_delivery._font_review({'large': sizes}, {}, {'text': '黑，中{'})
        self.assertEqual(review['missing_from_layer_union'], {})
        self.assertEqual(review['small_cjk_rectangles'], {'large': '黑，'})
        self.assertEqual(review['victor10_checked_keys'], [])
        self.assertEqual(review['missing_from_victor10'], {})


class WriteTest(unittest.TestCase):
    jar = 'sample.jar'

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.preview = self.root / 'preview'
        v3 = self.root / 'mapping'
        self.enterContext(mock.patch.object(rc9_delivery, 'V3', v3))
        self.enterContext(
            mock.patch.object(rc9_delivery, 'WITHDRAWN', {self.jar: (3,)})
        )
        self.keys = [f'{self.jar}#{i:06d}' for i in range(1, 6)]
        stable = 'key\towner\tmethod\tdescriptor\toriginal_json\tdraft_json\n'
        bindings = 'key\towner\tmethod\tdescriptor\tordinal\texpected_original_json\n'
        self.rows = []
        self.lines = []
        for i, key in enumerate(self.keys, 1):
            prefix = f'{key}\tc\tm\t()V\t'
            draft = '' if i == 5 else 'b'
            stable += prefix + f'"a"\t"{draft}"\n'
            bindings += prefix + f'{i}\t"a"\n'
            self.rows.append(
                dict(
                    key=key,
                    original='a',
                    translation=draft,
                    stage=(3, 1, 0, 0, 3)[i - 1],
                )
            )
            self.lines.append(
                prefix + f'{i}\tYQ==\t' + ('Yg==' if draft else '') + '\n'
            )
        groups = f'group\tkey\npair\t{self.keys[0]}\npair\t{self.keys[1]}\n'
        for directory, text in [
            ('stable', stable),
            ('bindings/0.98.5a-RC9/windows/post-display', bindings),
            ('review_groups', groups),
        ]:
            path = v3 / directory / (self.jar + '.tsv')
            path.parent.mkdir(parents=True)
            path.write_bytes(text.encode())
        for path in (
            self.preview / 'writes',
            self.root / 'snapshots',
            self.root / 'writes',
        ):
            path.mkdir(parents=True)
        self.snapshot = self.root / 'snapshots/sample.jar.json'
        self.original = self.preview / 'sample.jar.guard-pass-preview.json'
        self.writes = self.root / 'writes/sample.jar.writes.tsv'
        self.previous = self.preview / 'writes' / self.writes.name
        self.snapshot.write_bytes(json.dumps(self.rows).encode())
        before = [row.copy() for row in self.rows]
        before[2]['stage'] = 3
        self.original.write_bytes(json.dumps(before).encode())
        self.text = self.lines[0] + self.lines[1] + self.lines[4]
        self.writes.write_bytes(self.text.encode())
        self.previous.write_bytes((''.join(self.lines[:3]) + self.lines[4]).encode())
        self.holds = dict(
            original_writes=4,
            candidate_writes=3,
            previous_holds=1,
            candidate_holds=2,
            previous_stages={self.keys[2]: 3},
        )

    def check(self):
        return rc9_delivery._check_writes(
            self.root, self.jar, 3, self.holds, self.preview
        )

    def test_replay_allows_empty_active_translation_outside_group(self):
        texts, plan = self.check()
        self.assertEqual(
            texts, {self.keys[0]: 'b', self.keys[1]: 'b', self.keys[4]: ''}
        )
        self.assertEqual(plan, self.text.encode())

    def test_rejects_same_text_wrong_site_and_bad_manifest(self):
        first = self.lines[0]
        for bad in (
            self.text.replace('()V\t1', '()V\t2').replace(
                self.lines[1], self.lines[1].replace('()V\t2', '()V\t1')
            ),
            self.text.replace('()V\t1', '()V\t-1'),
            self.text.replace('()V', '(I)V'),
            self.text.replace('\tc\tm', '\td\tn'),
            self.text.replace('sample.jar', 'other.jar'),
            self.text.replace(first, ''),
            self.text + first,
            self.text.replace('YQ==', 'Yw=='),
            self.text.replace('Yg==', 'Yw=='),
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, '写入清单'):
                self.writes.write_bytes(bad.encode())
                self.check()

    def test_preview_writes_must_replay_too(self):
        self.previous.write_bytes(self.text.encode())
        with self.assertRaisesRegex(ValueError, '写入清单'):
            self.check()

    def test_rejects_consistently_swapped_hold_even_with_regenerated_writes(self):
        self.rows[3]['stage'], self.rows[4]['stage'] = 3, 0
        self.snapshot.write_bytes(json.dumps(self.rows).encode())
        self.writes.write_bytes(
            self.text.replace(self.lines[4], self.lines[3]).encode()
        )
        with self.assertRaisesRegex(ValueError, '隔离前后快照'):
            self.check()

    def test_preview_and_candidate_cannot_redefine_stable_draft(self):
        for path in (self.snapshot, self.original):
            path.write_bytes(path.read_bytes().replace(b'"b"', b'"z"'))
        for path in (self.writes, self.previous):
            path.write_bytes(path.read_bytes().replace(b'Yg==', b'eg=='))
        with self.assertRaisesRegex(ValueError, '草稿漂移'):
            self.check()

    def test_rejects_split_review_group(self):
        self.rows[1]['stage'] = 0
        self.snapshot.write_bytes(json.dumps(self.rows).encode())
        with self.assertRaisesRegex(ValueError, 'review group'):
            self.check()

    def test_snapshot_key_stage_and_duplicate_property(self):
        source = self.snapshot.read_bytes()
        for bad in (
            source.replace(b'"stage": 3', b'"stage": true'),
            source.replace(b'"stage": 1', b'"stage": 1.0'),
            source.replace(b'"stage": 3', b'"stage": 0, "stage": 3'),
            source.replace(b'#000004', b'#000003'),
            source.replace(b'sample.jar', b'other.jar'),
            json.dumps(self.rows[:-1]).encode(),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.snapshot.write_bytes(bad)
                self.check()
        self.rows[1]['stage'] = 3
        self.snapshot.write_bytes(json.dumps(self.rows).encode())
        with self.assertRaisesRegex(ValueError, '隔离前后快照'):
            self.check()

    def test_rejects_receipt_with_matching_count_but_wrong_keys_or_types(self):
        original = self.holds
        for change in (
            dict(previous_stages={self.keys[3]: 3}),
            dict(previous_stages={self.keys[2]: True}),
            dict(previous_stages={self.keys[2]: 3.0}),
            dict(previous_holds=True),
            dict(original_writes=3),
            dict(candidate_holds=3),
            dict(extra=0),
        ):
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, '撤回键|隔离计数'),
            ):
                self.holds = original | change
                self.check()


class RebuildTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder)
        self.a, self.b = self.root / 'a', self.root / 'b'
        self.core = self.root / 'core'
        self.core.mkdir()
        self.jars = rc9_delivery.JARS
        self.plans = {jar: jar.encode() for jar in self.jars[:2]}
        self.receipts = {
            'ordinary-writes.tsv': b'jar\twrites\nstarfarer.api.jar\t6620\nstarfarer_obf.jar\t4350\n',
            'ordinary-site-delta.tsv': b'sites',
            'structure-patches.tsv': b'patches',
        }
        for root in (self.a, self.b):
            self.emit(root / 'reviewed', zipfile.ZIP_STORED)
            planets = root / 'overlay' / rc9_delivery.PLANETS
            planets.parent.mkdir(parents=True)
            planets.write_bytes(b'planets')
            (root / 'quarantine.json').write_bytes(
                json.dumps(dict.fromkeys(self.plans)).encode()
            )
            for sub, suffix in [('writes', '.writes.tsv'), ('snapshots', '.json')]:
                (root / sub).mkdir()
                for jar in self.plans:
                    (root / sub / (jar + suffix)).write_bytes(b'external')
        self.enterContext(mock.patch.object(rc9_delivery, 'EXPECTED_JAR_ENTRIES', 4))
        self.enterContext(
            mock.patch.object(
                rc9_delivery,
                '_check_writes',
                side_effect=lambda root, jar, *_: ({}, self.plans[jar]),
            )
        )
        self.compile = self.enterContext(
            mock.patch.object(
                rc9_delivery.builder, 'compile_builder', return_value='classes'
            )
        )
        self.run = self.enterContext(
            mock.patch.object(
                rc9_delivery.builder, 'run_rc9_build', side_effect=self.rebuild
            )
        )

    def emit(self, folder, compression, wrong=None):
        folder.mkdir(parents=True, exist_ok=True)
        for jar in self.jars:
            with zipfile.ZipFile(folder / jar, 'w', compression) as z:
                z.writestr('resource', 'wrong' if wrong == jar else jar)
        for name, data in self.receipts.items():
            (folder / name).write_bytes(data)

    def rebuild(self, cp, core, api, obf, writes, out, log):
        self.assertEqual((cp, core), ('classes', self.core))
        maps = (
            rc9_delivery.ROOT
            / 'jar_pre_processing/mappings/0.98.5a-RC9/windows/display'
        )
        self.assertEqual([api, obf], [maps / (jar + '.tiny') for jar in self.plans])
        self.assertEqual(
            {p.name: p.read_bytes() for p in writes.iterdir()},
            {jar + '.writes.tsv': plan for jar, plan in self.plans.items()},
        )
        self.emit(out, zipfile.ZIP_DEFLATED)

    def check(self):
        return rc9_delivery._verify_candidates(
            self.a,
            self.b,
            rehearsal_audit.tree(self.a / 'overlay'),
            self.root,
            self.core,
        )

    def test_rebuild_uses_replayed_plans_and_allows_compression_changes(self):
        _, _, report = self.check()
        self.assertEqual(report['entries'], dict.fromkeys(self.jars, 1))
        self.assertEqual(report['receipts'], sorted(self.receipts))
        self.assertFalse(self.compile.call_args.args[0].exists())

    def test_both_candidates_contain_same_wrong_jar(self):
        for jar in self.jars:
            for root in (self.a, self.b):
                self.emit(root / 'reviewed', zipfile.ZIP_STORED, wrong=jar)
            with (
                self.subTest(jar=jar),
                self.assertRaisesRegex(ValueError, '解压内容不同'),
            ):
                self.check()
            self.assertFalse(self.compile.call_args.args[0].exists())

    def test_both_candidates_contain_same_wrong_receipt(self):
        for name, data in self.receipts.items():
            for root in (self.a, self.b):
                (root / 'reviewed' / name).write_bytes(
                    data.replace(b'\n', b'\r\n') if b'\n' in data else data + b'!'
                )
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, '源码重建回执不同'),
            ):
                self.check()
            for root in (self.a, self.b):
                (root / 'reviewed' / name).write_bytes(data)

    def test_failed_build_preserves_diagnostic_and_cleans_partial_output(self):
        def fail(*args):
            out, log = args[-2:]
            out.mkdir()
            log.write_text('版本不符', encoding='utf-8')
            raise RuntimeError('see log')

        self.run.side_effect = fail
        with self.assertRaisesRegex(RuntimeError, '源码重建失败：版本不符'):
            self.check()
        self.assertFalse(self.compile.call_args.args[0].exists())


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

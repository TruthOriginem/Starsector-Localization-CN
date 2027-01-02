import base64
import json
import tempfile
import unittest
import warnings
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot, main

_JAR = 'starfarer_obf.jar'
_KEY = f'{_JAR}#004967'
_OTHER = f'{_JAR}#004968'
_UNGROUPED = f'{_JAR}#004969'
_GROUP_HEADER = 'group\tkey\n'
_MAPPINGS = Path(__file__).resolve().parents[2] / 'data/mappings/jar/tiny'
_VERSION = '0.98.5a-RC9'
_OWNER = 'shadow/starfarer_obf/class_000551'
_DESCRIPTOR = '(Lshadow/starfarer_obf/class_000115;Ljava/util/List;)V'


def _tsv(
    original: str,
    draft: str = '',
    *,
    key: str = _KEY,
    ordinal: int = 122,
    method: str = 'method_000914',
) -> str:
    return (
        '\t'.join(
            (
                key,
                _OWNER,
                method,
                _DESCRIPTOR,
                str(ordinal),
                base64.b64encode(original.encode('utf-8')).decode('ascii'),
                base64.b64encode(draft.encode('utf-8')).decode('ascii'),
            )
        )
        + '\n'
    )


def _binding(original: str, *, key: str = _KEY, ordinal: int = 122) -> str:
    return (
        'key\towner\tmethod\tdescriptor\tordinal\texpected_original_json\n'
        f'{key}\t{_OWNER}\tmethod_000914\t{_DESCRIPTOR}\t{ordinal}\t'
        + json.dumps(original, ensure_ascii=False)
        + '\n'
    )


def _row(
    original: str, translation: str, stage: int = 1, *, key: str = _KEY
) -> dict[str, object]:
    return {
        'key': key,
        'original': original,
        'translation': translation,
        'stage': stage,
        'context': '显示信息，不参与写入定位',
    }


class SnapshotTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manifest = self.root / 'manifest.tsv'
        self.snapshot = self.root / 'snapshot.json'
        self.writes = self.root / 'writes.tsv'
        self.groups = self.root / 'review-groups.tsv'

    def put_manifest(self, text: str) -> None:
        self.manifest.write_text(text, encoding='utf-8', newline='')

    def put_snapshot(self, rows: object) -> None:
        self.snapshot.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')

    def test_internal_rows_and_developer_only_variants_keep_stock(self) -> None:
        bindings = (
            Path(__file__).resolve().parents[2]
            / 'data/mappings/jar/bindings/0.98.5a-RC10/windows/post-display'
            / f'{_JAR}.tsv'
        )
        menu = {f'{_JAR}#002167', f'{_JAR}#002168'}
        keys = menu | {f'{_JAR}#{n:06}' for n in range(2169, 2173)}
        manifest = []
        originals = {}
        for line in bindings.read_text(encoding='utf-8').splitlines():
            key, *location, value = line.split('\t')
            if key in keys:
                originals[key] = json.loads(value)
                encoded = base64.b64encode(originals[key].encode()).decode('ascii')
                manifest.append('\t'.join([key, *location, encoded, '']) + '\n')
        self.assertEqual(keys, originals.keys())
        # 当前清单已退役，旧清单中的开发者编辑器仍须按原位置保护。
        for number, owner, method, ordinal, text in (
            (3438, 374, 638, 13, 'Select personality for this ship'),
            (3439, 374, 638, 22, 'Cautious'),
            (3440, 374, 638, 26, 'Steady'),
            (3441, 374, 638, 30, 'Aggressive'),
            (3442, 374, 638, 34, 'Reckless'),
            (3797, 437, 732, 225, 'Edit Variants'),
        ):
            key = f'{_JAR}#{number:06}'
            originals[key] = text
            manifest.append(
                _tsv(text, key=key, ordinal=ordinal, method=f'method_{method:06}')
                .replace(_OWNER, f'shadow/starfarer_obf/class_{owner:06}')
                .replace(_DESCRIPTOR, '()V')
            )
        self.put_manifest(''.join(manifest))
        for stage, translation in ((1, '汉化'), (5, ''), (0, '草稿')):
            self.put_snapshot(
                [
                    _row(text, '菜单', key=k)
                    if k in menu
                    else _row(text, translation, stage, key=k)
                    for k, text in originals.items()
                ]
            )
            self.assertEqual(
                import_snapshot(self.manifest, self.snapshot, self.writes), 2
            )
            self.assertEqual(
                {
                    line.split('\t')[0]
                    for line in self.writes.read_text(encoding='utf-8').splitlines()
                },
                menu,
            )

    def test_preserved_stock_rejects_position_or_text_drift(self) -> None:
        key = f'{_JAR}#003797'
        for ordinal, text in ((224, 'Edit Variants'), (225, 'Other')):
            self.put_manifest(
                _tsv(text, key=key, ordinal=ordinal, method='method_000732')
                .replace(_OWNER, 'shadow/starfarer_obf/class_000437')
                .replace(_DESCRIPTOR, '()V')
            )
            self.put_snapshot([_row(text, '编辑', key=key)])
            with self.assertRaisesRegex(ValueError, '保留原文的位置或原文不匹配'):
                import_snapshot(self.manifest, self.snapshot, self.writes)
            self.assertFalse(self.writes.exists())

    def test_rc9_control_values_and_partial_fixtures(self) -> None:
        originals = {
            56: 'Fleet',
            3574: 'Fleet',
            58: 'Refit',
            3568: 'Refit',
            3569: 'Refit',
            3570: 'Refit',
            3575: 'Refit',
            4397: 'Large',
            4398: 'Medium',
            4399: 'Small',
            4400: ' Ballistic',
            4401: ' Energy',
            4402: ' Missile',
            4403: ' Universal',
            4404: ' Hybrid',
            4405: ' Synergy',
            4406: ' Composite',
            4407: 'Fighter Bay',
            4416: 'Fighter Bay',
            4417: 'Fighter Bay',
            3638: ' samples',
            3654: ' samples',
            3662: ' samples',
            3664: ' samples',
            3639: 'Off',
            3655: 'Off',
            3663: 'Off',
            3665: 'Off',
        }

        def run(changes: dict[int, tuple[str, int]]) -> int:
            self.put_manifest(
                ''.join(
                    _tsv(original, key=f'{_JAR}#{n:06}', ordinal=n)
                    for n, original in originals.items()
                )
            )
            self.put_snapshot(
                [
                    _row(original, *changes.get(n, ('', 0)), key=f'{_JAR}#{n:06}')
                    for n, original in originals.items()
                ]
            )
            return import_snapshot(self.manifest, self.snapshot, self.writes)

        self.assertEqual(run({}), 0)
        self.assertEqual(run({56: ('舰队', 1), 3574: ('舰队', 1)}), 2)
        for changes in (
            {56: ('舰队', 1)},
            {56: ('Refit', 1), 3574: ('Refit', 1)},
            {4416: ('甲板', 1)},
            {4400: (' ', 1)},
            {4401: (' Ballistic', 1)},
            {4397: ('A', 1), 4398: ('AB', 1), 4400: ('BC', 1), 4401: ('C', 1)},
            {
                4407: ('Large Ballistic', 1),
                4416: ('Large Ballistic', 1),
                4417: ('Large Ballistic', 1),
            },
            {3638: (' 倍', 1)},
            {n: (' (倍)', 1) for n in (3638, 3654, 3662, 3664)},
            {n: (' 倍２', 1) for n in (3638, 3654, 3662, 3664)},
            {n: (' 倍2', 1) for n in (3638, 3654, 3662, 3664)},
            {n: ('0 samples', 1) for n in (3639, 3655, 3663, 3665)},
            {n: ('', 1) for n in (3639, 3655, 3663, 3665)},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run(changes)

    def test_export_uses_issue_context_and_drafts_never_approve_themselves(
        self,
    ) -> None:
        original = ' Lasting damage:\n未知\t（样例） '
        self.put_manifest(_tsv(original, '旧稿'))
        expected = _row(original, '', 0)
        expected['context'] = (
            f'版本：{_VERSION}/v3\n'
            '排序键：obf d142d5.78b93d.0000.0000.6a1244:0122\n'
            '中间名：starfarer_obf.class_000551#method_000914\n'
            '原始名：com.fs.starfarer.ui.newui.FleetMemberRecoveryDialog.addToList'
        )
        self.assertEqual(
            export_snapshot(
                self.manifest,
                self.snapshot,
                reference_version=_VERSION,
                mappings=_MAPPINGS,
            ),
            1,
        )
        self.assertEqual(
            json.loads(self.snapshot.read_text(encoding='utf-8')), [expected]
        )
        self.assertIn('未知'.encode(), self.snapshot.read_bytes())
        self.snapshot = self.root / 'draft.json'
        export_snapshot(
            self.manifest,
            self.snapshot,
            reference_version=_VERSION,
            mappings=_MAPPINGS,
            include_drafts=True,
        )
        expected['translation'] = '旧稿'
        self.assertEqual(
            json.loads(self.snapshot.read_text(encoding='utf-8')), [expected]
        )
        self.assertEqual(import_snapshot(self.manifest, self.snapshot, self.writes), 0)
        self.assertEqual(self.writes.read_bytes(), b'')

    def test_refresh_exact_overload_and_unknown_notes_is_lossless(self):
        self.put_manifest(_tsv('Name'))
        folder = self.root / _VERSION / 'windows/display'
        folder.mkdir(parents=True)
        tiny = folder / f'{_JAR}.tiny'
        prefix = (
            'tiny\t2\t0\tobf\tintermediary\n'
            'c\tgame/B\tshadow/starfarer_obf/class_000115\n'
            f'c\tgame/A$1\t{_OWNER}\n'
            '\tm\t()V\tother\tmethod_000914\n'
        )
        method = '\tm\t(Lgame/B;Ljava/util/List;)V\tÔ$0\tmethod_000914\n'
        header = (
            '版本：0.98.5a-RC9/v3\n中间名：starfarer_obf.class_000551#method_000914\n'
            '原始名：game.A$1.Ô$0'
        )
        note = '\r\n疑问说明：保留\n\n人工行  \n原始名：附注'

        def refresh():
            export_snapshot(
                self.manifest,
                self.snapshot,
                reference_version=_VERSION,
                mappings=self.root,
            )

        for old in [
            '参考游戏版本：0.98a-RC8\r\n词条格式：v3\r\n'
            '中间名：shadow.starfarer_obf.class_000551#method_000914()V',
            header.replace(_VERSION, '0.98a-RC8').replace('Ô$0', 'for.new'),
            '版本：0.98a-RC8/v3\n中间名：人工注释\n原始名：请保留',
        ]:
            row = _row('Name', '名称', 2) | {
                'context': old + note,
                'id': 7,
                'comments': ['a'],
            }
            self.put_snapshot([row])
            before = self.snapshot.read_bytes()
            for bad in [
                prefix,
                prefix + method * 2,
                prefix + method.replace('game/B', 'game/C'),
            ]:
                tiny.write_text(bad, encoding='utf-8')
                with self.assertRaises(ValueError):
                    refresh()
                self.assertEqual(self.snapshot.read_bytes(), before)
            tiny.write_text(prefix + method, encoding='utf-8')
            import_snapshot(self.manifest, self.snapshot, self.writes)
            expected = self.writes.read_bytes()
            refresh()
            once = self.snapshot.read_bytes()
            refreshed = header.replace(
                '/v3\n', '/v3\n排序键：obf 6ca5ca.559aea.0001.0000.c8d98d:0122\n'
            )
            extra = '\n' + old if '人工注释' in old else ''
            self.assertEqual(
                json.loads(once), [row | {'context': refreshed + extra + note}]
            )
            refresh()
            self.assertEqual(self.snapshot.read_bytes(), once)
            import_snapshot(self.manifest, self.snapshot, self.writes)
            self.assertEqual(self.writes.read_bytes(), expected)

    def test_import_matches_buildshadow_columns_and_manifest_order(self) -> None:
        original = ' %s has %d units at %f (100%%).\n'
        translation = ' %s 有 %d 个单位，数值为 %f（100%%）。\n'
        self.put_manifest(
            (
                _tsv(original, '过时草稿')
                + _tsv('OK', key=_OTHER, ordinal=48, method='<init>')
            ).replace('\n', '\r\n')
        )
        self.put_snapshot(
            [_row('OK', '确定', 9, key=_OTHER), _row(original, translation, 5)]
        )
        self.assertEqual(import_snapshot(self.manifest, self.snapshot, self.writes), 2)
        self.assertEqual(
            self.writes.read_bytes(),
            (
                _tsv(original, translation)
                + _tsv('OK', '确定', key=_OTHER, ordinal=48, method='<init>')
            ).encode('utf-8'),
        )

    def test_invalid_snapshot_keys_or_original_do_not_replace_output(self) -> None:
        self.put_manifest(_tsv(' Name\n') + _tsv('OK', key=_OTHER, ordinal=123))
        first = _row(' Name\n', '名称\n')
        other = _row('OK', '确定', 0, key=_OTHER)
        for rows, error in (
            ([first, other, other], 'duplicate key'),
            (
                [first, _row('OK', '确定', 0, key='starfarer.api.jar#004968')],
                'unknown key',
            ),
            ([_row('Name\n', '名称', 0), other], 'original mismatch'),
            ([first, _row('OK ', '确定', 0, key=_OTHER)], 'original mismatch'),
            ([first], 'missing 1 manifest key'),
        ):
            with self.subTest(error=error):
                self.writes.write_bytes(b'previous success')
                self.put_snapshot(rows)
                with self.assertRaisesRegex(ValueError, error):
                    import_snapshot(self.manifest, self.snapshot, self.writes)
                self.assertEqual(self.writes.read_bytes(), b'previous success')

    def test_invalid_json_types_and_repeated_members_are_rejected(self) -> None:
        self.put_manifest(_tsv('Name'))
        row = _row('Name', '名称')
        for value, error in (
            ({'rows': [row]}, 'expected a ParaTranz JSON array'),
            ([False], 'requires a string key'),
            ([row | {'stage': '1'}], 'invalid stage'),
            ([row | {'stage': True}], 'invalid stage'),
            ([row | {'stage': 8}], 'invalid stage'),
            ([row | {'translation': None}], 'translation must be a string'),
            ([row | {'context': []}], 'context must be a string'),
        ):
            with self.subTest(value=value):
                self.put_snapshot(value)
                with self.assertRaisesRegex(ValueError, error):
                    import_snapshot(self.manifest, self.snapshot, self.writes)
        self.snapshot.write_text('[{"key":"x","key":"y"}]', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'duplicate JSON member'):
            import_snapshot(self.manifest, self.snapshot, self.writes)
        self.assertFalse(self.writes.exists())

    def test_invalid_literal_percent_policy_fails_even_for_drafts(self) -> None:
        original = '25% bonus'
        percent = self.root / 'literal-percent.tsv'
        self.put_manifest(_tsv(original))
        self.put_snapshot([_row(original, '25% 增益', 0)])
        binding = _binding(original)
        for text, error in (
            (_binding(original, key=_OTHER), 'unknown literal percent site'),
            (_binding(original, ordinal=123), 'literal percent binding mismatch'),
            (_binding('26% bonus'), 'literal percent binding mismatch'),
            (
                binding.replace('method_000914', 'method_000915'),
                'literal percent binding mismatch',
            ),
            (binding + binding.splitlines()[1] + '\n', 'duplicate key'),
            ('key\tordinal\n', 'expected TSV header'),
        ):
            with self.subTest(text=text):
                percent.write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, error):
                    import_snapshot(
                        self.manifest,
                        self.snapshot,
                        self.writes,
                        literal_percent_sites=percent,
                    )
                self.assertFalse(self.writes.exists())
        percent.write_text(binding, encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'output must be distinct'):
            import_snapshot(
                self.manifest, self.snapshot, percent, literal_percent_sites=percent
            )
        self.assertEqual(percent.read_text(encoding='utf-8'), binding)

    def test_cross_method_lookup_requires_all_three_exact_values(self) -> None:
        for group, original, ids in (
            ('fleet-casualty-zero', 'no', (575, 564, 565)),
            (
                'usurpers-caden-fleet-name',
                "Lion's Guard Grand Armada",
                (1853, 4971, 4972),
            ),
            (
                'usurpers-hyder-fleet-name',
                'Askonia System Defense Armada',
                (1854, 4969, 4970),
            ),
        ):
            keys = [f'starfarer.api.jar#{n:06}' for n in ids]
            self.put_manifest(
                ''.join(_tsv(original, key=k, ordinal=i) for i, k in enumerate(keys))
            )
            members = [f'{group}\t{k}\n' for k in keys]
            self.groups.write_text(_GROUP_HEADER + ''.join(members), encoding='utf-8')

            def run(values: tuple[str, str, str]) -> int:
                self.put_snapshot(
                    [
                        _row(original, value, 2, key=k)
                        for k, value in zip(keys, values, strict=True)
                    ]
                )
                return import_snapshot(
                    self.manifest, self.snapshot, self.writes, review_groups=self.groups
                )

            self.assertEqual(run(('', '', '')), 0)
            self.assertEqual(run(('甲', '甲', '甲')), 3)
            saved = self.writes.read_bytes()
            for values in (
                ('甲', '', ''),
                ('', '甲', '甲'),
                ('甲', '甲', '甲 '),
                ('　', '　', '　'),
            ):
                with (
                    self.subTest(group=group, values=values),
                    self.assertRaisesRegex(ValueError, group),
                ):
                    run(values)
                self.assertEqual(self.writes.read_bytes(), saved)
            self.groups.write_text(
                _GROUP_HEADER + ''.join(members[:2]), encoding='utf-8'
            )
            with self.assertRaisesRegex(ValueError, group):
                run(('甲', '甲', '甲'))

    def test_tutorial_deploy_requires_exact_button_text_before_publish(self) -> None:
        lookup, button = f'{_JAR}#004217', f'{_JAR}#004887'
        table = (
            Path(__file__).resolve().parents[2]
            / 'data/mappings/jar/review_groups'
            / f'{_JAR}.tsv'
        )
        rows = [
            line
            for line in table.read_text(encoding='utf-8').splitlines()
            if line.startswith('tutorial-deploy\t')
        ]
        self.assertCountEqual(rows, [f'tutorial-deploy\t{k}' for k in (lookup, button)])
        self.groups.write_text(_GROUP_HEADER + '\n'.join(rows), encoding='utf-8')
        self.put_manifest(
            _tsv('Deploy', key=lookup) + _tsv('Deploy', key=button, ordinal=340)
        )

        def run() -> int:
            return import_snapshot(
                self.manifest, self.snapshot, self.writes, review_groups=self.groups
            )

        for stage, count in ((0, 0), (1, 2)):
            self.put_snapshot(
                [_row('Deploy', '出击', stage, key=k) for k in (lookup, button)]
            )
            self.assertEqual(run(), count)
        saved = self.writes.read_bytes()
        for left, right in (
            ('', ''),
            ('部署', '出击'),
            ('部署', '部署 '),
            ('deploy', 'DEPLOY'),
            ('\u3000', '\u3000'),
            ('Deploy', '部署'),
            ('部署', 'Deploy'),
        ):
            with self.subTest(left=left, right=right):
                self.put_snapshot(
                    [
                        _row('Deploy', left, key=lookup),
                        _row('Deploy', right, key=button),
                    ]
                )
                with self.assertRaisesRegex(ValueError, 'tutorial-deploy'):
                    run()
                self.assertEqual(self.writes.read_bytes(), saved)

        self.put_snapshot([_row('Deploy', '部署', key=k) for k in (lookup, button)])
        self.groups.write_text(_GROUP_HEADER + rows[0], encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'tutorial-deploy'):
            run()
        self.groups.write_text(_GROUP_HEADER + '\n'.join(rows), encoding='utf-8')
        self.put_manifest(
            _tsv('Deploy', key=lookup) + _tsv('DEPLOY', key=button, ordinal=340)
        )
        self.put_snapshot(
            [_row('Deploy', '部署', key=lookup), _row('DEPLOY', '部署', key=button)]
        )
        with self.assertRaisesRegex(ValueError, 'tutorial-deploy'):
            run()
        self.assertEqual(self.writes.read_bytes(), saved)

    def put_review_group(self) -> None:
        self.groups.write_text(
            f'{_GROUP_HEADER}body-highlight\t{_KEY}\nbody-highlight\t{_OTHER}\n',
            encoding='utf-8',
        )

    def test_invalid_review_group_table_fails_even_for_drafts(self) -> None:
        self.put_manifest(_tsv('Name') + _tsv('OK', key=_OTHER, ordinal=123))
        self.put_snapshot([_row('Name', '草稿', 0), _row('OK', '', 0, key=_OTHER)])
        row = f'group-one\t{_KEY}\n'
        for text, error in (
            ('', 'expected TSV header'),
            ('key\tgroup\n' + row, 'expected TSV header'),
            (_GROUP_HEADER, 'at least one review group member'),
            (_GROUP_HEADER + '\n', 'expected group and key TSV columns'),
            (_GROUP_HEADER + f'group-one\t{_KEY}\textra\n', 'expected group and key'),
            (_GROUP_HEADER + f'\t{_KEY}\n', 'invalid review group ID'),
            (_GROUP_HEADER + 'empty-group\t\n', 'unknown review group key'),
            (_GROUP_HEADER + f'group-one\t{_UNGROUPED}\n', 'unknown review group key'),
            (
                _GROUP_HEADER + 'group-one\tstarfarer.api.jar#004967\n',
                'unknown review group key',
            ),
            (_GROUP_HEADER + row + row, 'duplicate member'),
            (_GROUP_HEADER + row + f'group-two\t{_KEY}\n', 'belongs to both'),
        ):
            with self.subTest(text=text):
                self.groups.write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, error):
                    import_snapshot(
                        self.manifest,
                        self.snapshot,
                        self.writes,
                        review_groups=self.groups,
                    )
                self.assertFalse(self.writes.exists())

    def test_intentional_empty_is_a_write_not_a_missing_member(self):
        self.put_manifest(_tsv('The ') + _tsv('Name', key=_OTHER, ordinal=123))
        self.put_review_group()
        for stage in (-1, 0, 1, 2, 3, 5, 9):
            self.put_snapshot(
                [_row('The ', '', stage), _row('Name', ' ', 1, key=_OTHER)]
            )
            args = self.manifest, self.snapshot, self.writes
            self.assertEqual(import_snapshot(*args), 2 if stage in (1, 5) else 1)
            expected = (_tsv('The ', '') if stage in (1, 5) else '') + _tsv(
                'Name', ' ', key=_OTHER, ordinal=123
            )
            self.assertEqual(self.writes.read_bytes(), expected.encode())
            if stage in (1, 5):
                self.assertEqual(import_snapshot(*args, review_groups=self.groups), 2)
            else:
                with self.assertRaisesRegex(ValueError, '缺少译文'):
                    import_snapshot(*args, review_groups=self.groups)
        self.put_manifest(_tsv('Amount %s'))
        self.put_snapshot([_row('Amount %s', '', 5)])
        with self.assertRaisesRegex(ValueError, '格式参数'):
            import_snapshot(self.manifest, self.snapshot, self.writes)

    def test_only_stage_zero_defers_nonempty_translation(self) -> None:
        self.put_manifest(_tsv('新版 %s'))
        for stage in (-1, 0, 1, 2, 3, 5, 9):
            with self.subTest(stage=stage):
                self.put_snapshot([_row('新版 %s', '旧译 %s', stage)])
                if stage == 0:
                    self.assertEqual(
                        import_snapshot(self.manifest, self.snapshot, self.writes), 0
                    )
                    self.assertEqual(self.writes.read_bytes(), b'')
                    continue
                self.assertEqual(
                    import_snapshot(self.manifest, self.snapshot, self.writes), 1
                )
                self.assertEqual(
                    self.writes.read_bytes(), _tsv('新版 %s', '旧译 %s').encode()
                )
        for translation in ('', '新版 %s'):
            self.put_snapshot([_row('新版 %s', translation, 2)])
            self.assertEqual(
                import_snapshot(self.manifest, self.snapshot, self.writes), 0
            )
            self.assertEqual(self.writes.read_bytes(), b'')

    def test_format_arguments_and_display_markers(self) -> None:
        for original, translation in (
            ('%1$s %2$d', '%2$d %1$s'),
            ('%40s %d', '%1$40s %2$d'),
            ('%s %<s', '%1$s %1$s'),
            ('100% bonus', '100% 增益'),
            ('% bonus', '% 增益'),
            ('%, based on current hard flux level*', '% 所受到的 EMP 损害'),
            ('100%% %s', '数值 100%% %s'),
            ('{value}', '{值'),
            ('[C] name', '[C] 名称'),
        ):
            with self.subTest(original=original):
                self.put_manifest(_tsv(original))
                self.put_snapshot([_row(original, translation, 1)])
                self.assertEqual(
                    import_snapshot(self.manifest, self.snapshot, self.writes), 1
                )
        for original, translation in (
            ('%s %d', '%s'),
            ('%s', '%d'),
            ('%1$s %2$d', '%2$s %1$d'),
            ('%s %s', '%1$s'),
            ('1%s', '1'),
            ('50%2$d', '50'),
            ('2%,d', '2'),
            ('% 4days', '天'),
            ('%1$ dHP', 'HP'),
            ('100%% %s', '100%%'),
        ):
            with self.subTest(original=original, translation=translation):
                self.put_manifest(_tsv(original))
                self.put_snapshot([_row(original, translation, 1)])
                self.writes.write_bytes(b'previous')
                with self.assertRaisesRegex(ValueError, '格式参数'):
                    import_snapshot(self.manifest, self.snapshot, self.writes)
                self.assertEqual(self.writes.read_bytes(), b'previous')

    def test_display_markers_next_to_chinese(self) -> None:
        original = '[C] The $shortName is in <b>$marketName</b>: %s'
        self.put_manifest(_tsv(original))
        text = '[C]该$shortName位于<b>$marketName</b>：%1$s'
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            self.put_snapshot([_row(original, text)])
            self.assertEqual(
                import_snapshot(self.manifest, self.snapshot, self.writes), 1
            )
        for marker in ('$shortName', '$marketName', '[C]', '</b>'):
            with (
                self.subTest(marker=marker),
                self.assertWarnsRegex(UserWarning, '变量或标签'),
            ):
                self.put_snapshot([_row(original, text.replace(marker, ''))])
                import_snapshot(self.manifest, self.snapshot, self.writes)

    def test_only_verified_concatenations_share_format_arguments(self) -> None:
        for owner, method, desc, ids, ordinals, source, target in (
            (
                '000236',
                '000617',
                '()Ljava/lang/String;',
                (2420, 2421, 2422),
                (37, 39, 41),
                ('amount %s ', 'price ', 'of %s'),
                ('数量 %s ', '单价 %s ', '结束'),
            ),
            (
                '000238',
                '000628',
                '(Ljava/lang/String;Ljava/lang/Object;)V',
                (2460, 2461),
                (68, 73),
                ('help ', 'costs %s of %s'),
                ('花 %s 帮', '，现有 %s'),
            ),
        ):
            keys = [f'starfarer.api.jar#{n:06}' for n in ids]
            manifest = ''.join(
                _tsv(text, key=key, ordinal=ordinal, method=f'method_{method}')
                .replace(_OWNER, f'shadow/starfarer_api/class_{owner}')
                .replace(_DESCRIPTOR, desc)
                for text, key, ordinal in zip(source, keys, ordinals, strict=True)
            )
            self.put_manifest(manifest)
            rows = [
                _row(a, b, 1, key=k)
                for a, b, k in zip(source, target, keys, strict=True)
            ]
            self.put_snapshot(rows[::-1])
            self.assertEqual(
                import_snapshot(self.manifest, self.snapshot, self.writes), len(keys)
            )
            before = self.writes.read_bytes()
            for replacement in (
                '',
                '缺少参数',
                '重复 %s %s',
                '错误 %d',
                '重复索引 %1$s',
            ):
                self.put_snapshot(
                    [*rows[:-2], dict(rows[-2], translation=replacement), rows[-1]]
                )
                with (
                    self.subTest(key=keys[-2], replacement=replacement),
                    self.assertRaisesRegex(ValueError, '格式参数'),
                ):
                    import_snapshot(self.manifest, self.snapshot, self.writes)
                self.assertEqual(self.writes.read_bytes(), before)
            self.put_snapshot(rows)
            self.put_manifest(manifest.replace(f'\t{ordinals[0]}\t', '\t999\t'))
            with self.assertRaisesRegex(ValueError, '格式参数'):
                import_snapshot(self.manifest, self.snapshot, self.writes)
            self.assertEqual(self.writes.read_bytes(), before)

    def test_colony_header_formats_stability_as_the_third_argument(self) -> None:
        first, last = f'{_JAR}#000581', f'{_JAR}#000582'
        manifest = _tsv('size %s %s', key=first, ordinal=79) + _tsv(
            'stability %s', key=last, ordinal=83
        )
        self.put_manifest(
            manifest.replace(_OWNER, 'shadow/starfarer_obf/class_000057')
            .replace('method_000914', 'method_000126')
            .replace(_DESCRIPTOR, '(Z)V')
        )
        for suffix in ('稳定性 %3$40s', '稳定性 %1$s', '稳定性 %s'):
            self.put_snapshot(
                [
                    _row('size %s %s', '%2$s 规模 %1$s', key=first),
                    _row('stability %s', suffix, key=last),
                ]
            )
            if '3$' in suffix:
                self.assertEqual(
                    import_snapshot(self.manifest, self.snapshot, self.writes), 2
                )
            else:
                with self.assertRaisesRegex(ValueError, '格式参数'):
                    import_snapshot(self.manifest, self.snapshot, self.writes)

    def test_review_group_waits_for_draft_and_activates_atomically(self) -> None:
        self.put_manifest(_tsv('Name') + _tsv('OK', key=_OTHER, ordinal=123))
        self.put_review_group()
        for draft in (' ', '名称', '错误 %s'):
            self.put_snapshot(
                [_row('Name', draft, 0), _row('OK', '确认', 2, key=_OTHER)]
            )
            self.assertEqual(
                import_snapshot(
                    self.manifest, self.snapshot, self.writes, review_groups=self.groups
                ),
                0,
            )
            self.assertEqual(self.writes.read_bytes(), b'')
        self.put_snapshot([_row('Name', '名称', 1), _row('OK', '确认', 2, key=_OTHER)])
        self.assertEqual(
            import_snapshot(
                self.manifest, self.snapshot, self.writes, review_groups=self.groups
            ),
            2,
        )
        before = self.writes.read_bytes()
        self.put_snapshot([_row('Name', '名称', 1), _row('OK', '', 2, key=_OTHER)])
        with self.assertRaisesRegex(ValueError, '联审组'):
            import_snapshot(
                self.manifest, self.snapshot, self.writes, review_groups=self.groups
            )
        self.assertEqual(self.writes.read_bytes(), before)

    def test_invalid_manifest_is_rejected_on_export(self) -> None:
        row = _tsv('Name')
        for text, error in (
            ('key\towner\tmethod\n', 'expected seven TSV columns'),
            (row + row, 'invalid or duplicate key'),
            (row + _tsv('Other', key=_OTHER), 'duplicate use site'),
            (row + _tsv('Name', key='starfarer.api.jar#004967'), 'expected one Jar'),
            (_tsv('Name', key=f'game/{_KEY}'), 'invalid or duplicate key'),
            (_tsv('Name', ordinal=-1), 'invalid stable use site'),
            (_tsv('Name', ordinal=2_147_483_648), 'invalid stable use site'),
            (row.replace(_DESCRIPTOR, '()'), 'invalid stable use site'),
            (row.replace('TmFtZQ==', '*'), 'invalid base64 UTF-8'),
            (row.replace('TmFtZQ==', '/w=='), 'invalid base64 UTF-8'),
        ):
            with self.subTest(error=error, text=text):
                self.put_manifest(text)
                with self.assertRaisesRegex(ValueError, error):
                    export_snapshot(
                        self.manifest,
                        self.snapshot,
                        reference_version=_VERSION,
                        mappings=_MAPPINGS,
                    )
                self.assertFalse(self.snapshot.exists())

    def test_cli_stays_within_explicit_file_paths(self) -> None:
        self.put_manifest(_tsv('Name', '草稿'))
        with redirect_stdout(StringIO()):
            self.assertEqual(
                main(
                    [
                        'export',
                        str(self.manifest),
                        str(self.snapshot),
                        '--game-version',
                        _VERSION,
                        '--include-drafts',
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(
                    ['import', str(self.manifest), str(self.snapshot), str(self.writes)]
                ),
                0,
            )
        self.assertEqual(self.writes.read_bytes(), b'')
        self.assertEqual(
            {path.name for path in self.root.iterdir()},
            {self.manifest.name, self.snapshot.name, self.writes.name},
        )
        with self.assertRaisesRegex(ValueError, 'output must be distinct'):
            import_snapshot(self.manifest, self.snapshot, self.snapshot)
        with self.assertRaisesRegex(
            ValueError, 'reference_version must be a game version'
        ):
            export_snapshot(
                self.manifest,
                self.snapshot,
                reference_version='Windows',
                mappings=_MAPPINGS,
            )
        self.assertEqual(
            self.manifest.read_bytes(), _tsv('Name', '草稿').encode('utf-8')
        )


if __name__ == '__main__':
    unittest.main()

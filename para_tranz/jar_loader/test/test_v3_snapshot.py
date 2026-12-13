import base64
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot, main

_JAR = 'starfarer_obf.jar'
_KEY = f'{_JAR}#004967'
_OTHER = f'{_JAR}#004968'
_UNGROUPED = f'{_JAR}#004969'
_GROUP_HEADER = 'group\tkey\n'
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

    def test_export_uses_issue_context_and_drafts_never_approve_themselves(
        self,
    ) -> None:
        original = ' Lasting damage:\n未知\t（样例） '
        self.put_manifest(_tsv(original, '旧稿'))
        expected = _row(original, '', 0)
        expected['context'] = (
            f'参考游戏版本：{_VERSION}\n词条格式：v3\n'
            f'中间名：shadow.starfarer_obf.class_000551#method_000914{_DESCRIPTOR}'
        )
        self.assertEqual(
            export_snapshot(self.manifest, self.snapshot, reference_version=_VERSION), 1
        )
        self.assertEqual(
            json.loads(self.snapshot.read_text(encoding='utf-8')), [expected]
        )
        self.assertIn('未知'.encode(), self.snapshot.read_bytes())
        export_snapshot(
            self.manifest,
            self.snapshot,
            reference_version=_VERSION,
            include_drafts=True,
        )
        expected['translation'] = '旧稿'
        self.assertEqual(
            json.loads(self.snapshot.read_text(encoding='utf-8')), [expected]
        )
        self.assertEqual(import_snapshot(self.manifest, self.snapshot, self.writes), 0)
        self.assertEqual(self.writes.read_bytes(), b'')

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

    def test_stage_zero_hidden_and_no_op_are_omitted_but_empty_write_is_allowed(
        self,
    ) -> None:
        for stage, translation, expected in (
            (0, '{不受支持的草稿} %z', ''),
            (-1, '{隐藏条目}', ''),
            (3, 'Name', ''),
            (1, '', _tsv('Name')),
        ):
            with self.subTest(stage=stage, translation=translation):
                self.put_manifest(_tsv('Name', '有旧译'))
                self.put_snapshot([_row('Name', translation, stage)])
                count = import_snapshot(self.manifest, self.snapshot, self.writes)
                self.assertEqual(count, int(bool(expected)))
                self.assertEqual(self.writes.read_bytes(), expected.encode('utf-8'))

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

    def test_unsupported_placeholders_and_controls_fail_even_when_preserved(
        self,
    ) -> None:
        for original, translation, error in (
            ('%s %d', '%d %s', 'placeholders differ'),
            ('%s %s', '%s', 'placeholders differ'),
            ('%s', '%s %%', 'placeholders differ'),
            ('%d', '', 'placeholders differ'),
            ('%1$s Name', '%1$s 名称', 'unsupported percent sequence'),
            ('100%', '全部，100%', 'unsupported percent sequence'),
            ('Name', '%some 名称', 'unsupported percent sequence'),
            ('%%s Name', '%%s 名称', 'unsupported percent sequence'),
            ('{Name}', '{名称}', 'unsupported control marker in original'),
            ('Name', '{名称}', 'unsupported control marker in translation'),
            ('Name^n', '名称^n', 'unsupported control marker'),
            (r'Name\n', r'名称\n', 'unsupported control marker'),
            ('<b>Name</b>', '<b>名称</b>', 'unsupported control marker'),
            ('$person Name', '$person 名称', 'unsupported control marker'),
            ('Name [red]', '名称 [red]', 'unsupported control marker'),
            ('Name\x01', '名称\x01', 'unsupported control marker'),
        ):
            with self.subTest(original=original, translation=translation):
                self.put_manifest(_tsv(original))
                self.put_snapshot([_row(original, translation)])
                with self.assertRaisesRegex(ValueError, error):
                    import_snapshot(self.manifest, self.snapshot, self.writes)
                self.assertFalse(self.writes.exists())

    def test_literal_percent_policy_only_applies_to_exact_approved_sites(self) -> None:
        original = 'Damage +20% and -5.5%'
        percent = self.root / 'literal-percent.tsv'
        percent.write_text(_binding(original), encoding='utf-8')
        self.put_manifest(_tsv(original) + _tsv(original, key=_OTHER, ordinal=123))
        self.put_snapshot(
            [
                _row(original, '伤害 +20% 和 -5.5%'),
                _row(original, '另一词条 +20% 和 -5.5%', 0, key=_OTHER),
            ]
        )
        with self.assertRaisesRegex(ValueError, 'unsupported percent sequence'):
            import_snapshot(self.manifest, self.snapshot, self.writes)
        self.assertEqual(
            import_snapshot(
                self.manifest, self.snapshot, self.writes, literal_percent_sites=percent
            ),
            1,
        )
        self.assertEqual(
            self.writes.read_bytes(), _tsv(original, '伤害 +20% 和 -5.5%').encode()
        )
        self.put_snapshot(
            [
                _row(original, '伤害 +20% 和 -5.5%'),
                _row(original, '另一词条 +20% 和 -5.5%', key=_OTHER),
            ]
        )
        with self.assertRaisesRegex(ValueError, f'{_OTHER}: unsupported percent'):
            import_snapshot(
                self.manifest, self.snapshot, self.writes, literal_percent_sites=percent
            )
        self.assertEqual(
            self.writes.read_bytes(), _tsv(original, '伤害 +20% 和 -5.5%').encode()
        )

    def test_literal_percent_preserves_values_order_and_a_leading_suffix(self) -> None:
        percent = self.root / 'literal-percent.tsv'
        for original, translation, error in (
            ('% bonus', '% 增益', None),
            ('% bonus', '增益 %', 'unsupported literal percent'),
            ('% bonus', '25% 增益', 'ordered literal percentages differ'),
            ('25% bonus', '% 增益', 'ordered literal percentages differ'),
            (
                '+25% bonus then -10%',
                '-10% 后 +25% 增益',
                'ordered literal percentages differ',
            ),
            ('+25% bonus', '-25% 增益', 'ordered literal percentages differ'),
            ('+25% bonus', '+25％ 增益', 'unsupported literal percent'),
            ('25% bonus', '25%% 增益', 'unsupported literal percent'),
            ('25% bonus', '25%s 增益', 'unsupported literal percent'),
            ('25% bonus', '{25%} 增益', 'unsupported control marker'),
            ('25% bonus', '25% $bonus', 'unsupported control marker'),
            ('25% bonus*', '25% 增益', 'display footnote markers differ'),
            ('30-40% hull', '船体 30-40%', None),
            ('1.5-2.5% hull', '船体 1.5-2.5%', None),
            ('30-40% hull', '船体 31-40%', 'ordered literal percentages differ'),
            ('30-40% hull', '船体 40-30%', 'ordered literal percentages differ'),
            ('30-40% hull', '船体 40%', 'ordered literal percentages differ'),
            ('30-40% hull', '船体 30-40%s', 'unsupported literal percent'),
            ('30-40% hull', '船体 %30-40d', 'unsupported literal percent'),
            ('30-40% hull', '船体 20-30-40%', 'unsupported literal percent'),
            ('% bonus', '%+4d 增益', 'unsupported literal percent'),
        ):
            with self.subTest(original=original, translation=translation):
                self.put_manifest(_tsv(original))
                self.put_snapshot([_row(original, translation)])
                percent.write_text(_binding(original), encoding='utf-8')
                self.writes.write_bytes(b'previous success')
                if error is None:
                    self.assertEqual(
                        import_snapshot(
                            self.manifest,
                            self.snapshot,
                            self.writes,
                            literal_percent_sites=percent,
                        ),
                        1,
                    )
                else:
                    with self.assertRaisesRegex(ValueError, error):
                        import_snapshot(
                            self.manifest,
                            self.snapshot,
                            self.writes,
                            literal_percent_sites=percent,
                        )
                    self.assertEqual(self.writes.read_bytes(), b'previous success')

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

    def test_tutorial_deploy_requires_exact_button_text_before_publish(self) -> None:
        lookup, button = f'{_JAR}#004217', f'{_JAR}#004887'
        table = (
            Path(__file__).resolve().parents[2] / 'jar_v3/review_groups' / f'{_JAR}.tsv'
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
            ('部署', '出击'),
            ('部署', '部署 '),
            ('deploy', 'DEPLOY'),
            ('\u3000', '\u3000'),
            ('', ''),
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

    def test_review_groups_accept_complete_and_ignore_inactive_groups(self) -> None:
        first_only = _tsv('Other', '其他', key=_UNGROUPED, ordinal=124)
        self.put_manifest(
            _tsv('Name') + _tsv('OK', key=_OTHER, ordinal=123) + first_only
        )
        self.put_review_group()
        ungrouped = _row('Other', '其他', key=_UNGROUPED)
        for stage, translation, other_stage in (
            (0, '{草稿}', 0),
            (-1, '{隐藏}', -1),
            (2, 'Name', 0),
        ):
            with self.subTest(stage=stage):
                rows = [
                    _row('Name', translation, stage),
                    _row('OK', '确认', other_stage, key=_OTHER),
                ]
                self.put_snapshot([*rows, {**ungrouped, 'stage': 0}])
                self.assertEqual(
                    import_snapshot(
                        self.manifest,
                        self.snapshot,
                        self.writes,
                        review_groups=self.groups,
                    ),
                    0,
                )
                self.assertEqual(self.writes.read_bytes(), b'')
                self.put_snapshot([*rows, ungrouped])
                self.assertEqual(
                    import_snapshot(
                        self.manifest,
                        self.snapshot,
                        self.writes,
                        review_groups=self.groups,
                    ),
                    1,
                )
                self.assertEqual(self.writes.read_bytes(), first_only.encode('utf-8'))
        self.put_snapshot(
            [_row('OK', '确认', 9, key=_OTHER), ungrouped, _row('Name', '名称', 3)]
        )
        self.assertEqual(
            import_snapshot(
                self.manifest, self.snapshot, self.writes, review_groups=self.groups
            ),
            3,
        )
        self.assertEqual(
            self.writes.read_text(encoding='utf-8'),
            _tsv('Name', '名称')
            + _tsv('OK', '确认', key=_OTHER, ordinal=123)
            + first_only,
        )

    def test_incomplete_review_group_never_replaces_output(self) -> None:
        self.put_manifest(
            _tsv('Name')
            + _tsv('OK', key=_OTHER, ordinal=123)
            + _tsv('Other', key=_UNGROUPED, ordinal=124)
        )
        self.put_review_group()
        self.writes.write_bytes(b'previous success')
        for stage, translation in ((0, '确认'), (-1, '确认'), (2, 'OK'), (2, '')):
            with self.subTest(stage=stage, translation=translation):
                self.put_snapshot(
                    [
                        _row('Name', '名称'),
                        _row('OK', translation, stage, key=_OTHER),
                        _row('Other', '其他', key=_UNGROUPED),
                    ]
                )
                with self.assertRaisesRegex(
                    ValueError, rf"review group 'body-highlight'.*{_OTHER}"
                ):
                    import_snapshot(
                        self.manifest,
                        self.snapshot,
                        self.writes,
                        review_groups=self.groups,
                    )
                self.assertEqual(self.writes.read_bytes(), b'previous success')

    def test_only_approved_empty_member_also_triggers_group(self) -> None:
        self.put_manifest(_tsv('Name') + _tsv('OK', key=_OTHER, ordinal=123))
        self.put_snapshot([_row('Name', ''), _row('OK', '确认', 0, key=_OTHER)])
        self.put_review_group()
        with self.assertRaisesRegex(ValueError, rf'nonempty.*{_KEY}.*{_OTHER}'):
            import_snapshot(
                self.manifest, self.snapshot, self.writes, review_groups=self.groups
            )
        self.assertFalse(self.writes.exists())
        self.assertEqual(import_snapshot(self.manifest, self.snapshot, self.writes), 1)
        self.assertEqual(self.writes.read_bytes(), _tsv('Name').encode('utf-8'))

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

    def test_review_group_cli_composes_with_literal_percent_and_protects_input(
        self,
    ) -> None:
        original = '25% bonus'
        self.put_manifest(_tsv(original) + _tsv('OK', key=_OTHER, ordinal=123))
        self.put_snapshot([_row(original, '25% 增益'), _row('OK', '确认', key=_OTHER)])
        percent = self.root / 'literal-percent.tsv'
        percent.write_text(_binding(original), encoding='utf-8')
        self.put_review_group()
        with self.assertRaisesRegex(ValueError, 'unsupported percent sequence'):
            import_snapshot(
                self.manifest, self.snapshot, self.writes, review_groups=self.groups
            )
        self.assertFalse(self.writes.exists())
        with redirect_stdout(StringIO()) as stdout:
            self.assertEqual(
                main(
                    [
                        'import',
                        str(self.manifest),
                        str(self.snapshot),
                        str(self.writes),
                        '--literal-percent-sites',
                        str(percent),
                        '--review-groups',
                        str(self.groups),
                    ]
                ),
                0,
            )
        self.assertIn('2 entries', stdout.getvalue())
        group_input = self.groups.read_bytes()
        with self.assertRaisesRegex(ValueError, 'output must be distinct'):
            import_snapshot(
                self.manifest,
                self.snapshot,
                self.groups,
                literal_percent_sites=percent,
                review_groups=self.groups,
            )
        self.assertEqual(self.groups.read_bytes(), group_input)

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
                        self.manifest, self.snapshot, reference_version=_VERSION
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
                self.manifest, self.snapshot, reference_version='RC9 Windows'
            )
        self.assertEqual(
            self.manifest.read_bytes(), _tsv('Name', '草稿').encode('utf-8')
        )


if __name__ == '__main__':
    unittest.main()

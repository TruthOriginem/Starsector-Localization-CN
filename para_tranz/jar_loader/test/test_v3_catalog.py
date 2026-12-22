import base64
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import main, merge_manifest, split_manifest
from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot

_KEY = 'starfarer.api.jar#000071'
_OTHER = 'starfarer.api.jar#000009'
_OWNER = 'shadow/starfarer_api/class_000013'
_METHOD = 'method_000034'
_DESC = '([Ljava/lang/String;I)Ljava/lang/String;'
_CATALOG = 'key\towner\tmethod\tdescriptor\toriginal_json\tdraft_json\n'
_BINDINGS = 'key\towner\tmethod\tdescriptor\tordinal\texpected_original_json\n'


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding='utf-8', newline='')


def _manifest_row(key: str, ordinal: int, original: str, draft: str = '') -> str:
    texts = [
        base64.b64encode(text.encode('utf-8')).decode() for text in (original, draft)
    ]
    return '\t'.join((key, _OWNER, _METHOD, _DESC, str(ordinal), *texts)) + '\n'


class CatalogTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.input = self.root / 'verified.tsv'
        self.catalog = self.root / 'catalog.tsv'
        self.bindings = self.root / 'post-patch.tsv'
        self.output = self.root / 'manifest.tsv'
        first = f'{_KEY}\t{_OWNER}\t{_METHOD}\t{_DESC}'
        second = first.replace(_KEY, _OTHER)
        self.catalog_text = (
            _CATALOG + first + '\t"Text"\t"旧译"\n' + second + '\t"Text"\t\n'
        )
        self.bindings_text = (
            _BINDINGS + first + '\t7\t"Text"\n' + second + '\t11\t"Text"\n'
        )

        for version, desc in [('0.98a-RC8', _DESC), ('0.98.5a-RC9', _DESC)]:
            folder = self.root / version / 'windows/display'
            folder.mkdir(parents=True)
            for jar in ('starfarer.api.jar', 'starfarer_obf.jar'):
                namespace = jar[:-4].replace('.', '_')
                _write(
                    folder / f'{jar}.tiny',
                    'tiny\t2\t0\tobf\tintermediary\n'
                    f'c\tgame/Item\tshadow/{namespace}/class_000013\n'
                    f'\tm\t{desc}\tshow\t{_METHOD}\n'
                    f'\tm\t{desc.replace(";I)", ";F)")}\tshowFloat\t{_METHOD}\n',
                )

    def test_split_merge_preserves_order_and_exact_payload(self) -> None:
        original = ' 白昼\t"黄昏"\r\n𠮷\\s\x00 '
        draft = ' 草稿\n\t提示 '
        manifest = _manifest_row(_KEY, 7, original, draft) + _manifest_row(
            _OTHER, 11, 'Text'
        )
        _write(self.input, manifest)

        self.assertEqual(split_manifest(self.input, self.catalog, self.bindings), 2)
        catalog = self.catalog.read_text(encoding='utf-8').splitlines()
        bindings = self.bindings.read_text(encoding='utf-8').splitlines()
        self.assertEqual(catalog[0] + '\n', _CATALOG)
        self.assertEqual(bindings[0] + '\n', _BINDINGS)
        self.assertIn('白昼', catalog[1])
        self.assertEqual(
            [json.loads(cell) for cell in catalog[1].split('\t')[4:]], [original, draft]
        )
        self.assertEqual(catalog[2].split('\t')[-1], '""')
        self.assertEqual(bindings[1].split('\t')[4], '7')
        self.assertEqual(json.loads(bindings[1].split('\t')[5]), original)
        self.assertEqual(merge_manifest(self.catalog, self.bindings, self.output), 2)
        self.assertEqual(self.output.read_bytes(), self.input.read_bytes())
        self.assertEqual(self.input.read_bytes(), manifest.encode('utf-8'))

    def test_split_accepts_windows_manifest_and_normalizes_only_newlines(self) -> None:
        manifest = _manifest_row(_KEY, 7, 'Text\r\n', '草稿\r\n')
        windows = manifest.replace('\n', '\r\n')
        _write(self.input, windows)
        split_manifest(self.input, self.catalog, self.bindings)
        merge_manifest(self.catalog, self.bindings, self.output)
        self.assertEqual(self.output.read_bytes(), manifest.encode('utf-8'))
        self.assertEqual(self.input.read_bytes(), windows.encode('utf-8'))

    def test_rebind_changes_only_ordinal_and_binding_controls_order(self) -> None:
        _write(self.catalog, self.catalog_text)
        header, first, second = self.bindings_text.splitlines(keepends=True)
        _write(self.bindings, header + second + first.replace('\t7\t', '\t3\t'))
        merge_manifest(self.catalog, self.bindings, self.output)
        manifest = _manifest_row(_OTHER, 11, 'Text') + _manifest_row(
            _KEY, 3, 'Text', '旧译'
        )
        self.assertEqual(self.output.read_bytes(), manifest.encode('utf-8'))
        self.assertEqual(self.catalog.read_bytes(), self.catalog_text.encode('utf-8'))

    def test_signature_evolution_preserves_key_but_requires_same_version_pair(
        self,
    ) -> None:
        _write(self.catalog, self.catalog_text)
        _write(self.bindings, self.bindings_text)
        merge_manifest(self.catalog, self.bindings, self.output)
        rc8_manifest = self.output.read_bytes()
        snapshot = self.root / 'rc8.json'
        writes = self.root / 'writes.tsv'
        export_snapshot(
            self.output,
            snapshot,
            mappings=self.root,
            reference_version='0.98a-RC8',
            include_drafts=True,
        )
        old_rows = json.loads(snapshot.read_text(encoding='utf-8'))
        before = old_rows[0]
        self.assertEqual(before['key'], _KEY)

        new_descriptor = '([Ljava/lang/String;F)Ljava/lang/String;'
        _write(
            self.bindings,
            self.bindings_text.replace(_DESC, new_descriptor).replace('\t7\t', '\t3\t'),
        )
        with self.assertRaisesRegex(ValueError, 'stable method mismatch'):
            merge_manifest(self.catalog, self.bindings, self.output)
        self.assertEqual(self.output.read_bytes(), rc8_manifest)
        _write(self.catalog, self.catalog_text.replace(_DESC, new_descriptor))
        merge_manifest(self.catalog, self.bindings, self.output)

        rc9_snapshot = self.root / 'rc9.json'
        export_snapshot(
            self.output,
            rc9_snapshot,
            mappings=self.root,
            reference_version='0.98.5a-RC9',
            include_drafts=True,
        )
        new_rows = json.loads(rc9_snapshot.read_text(encoding='utf-8'))
        for old, new in zip(old_rows, new_rows, strict=True):
            self.assertNotEqual(old['context'], new['context'])
            self.assertEqual(old | {'context': new['context']}, new)
        self.assertEqual(import_snapshot(self.output, snapshot, writes), 1)
        before['stage'] = 3
        _write(snapshot, json.dumps(old_rows, ensure_ascii=False))
        self.assertEqual(import_snapshot(self.output, snapshot, writes), 1)
        expected = _manifest_row(_KEY, 3, 'Text', '旧译').replace(_DESC, new_descriptor)
        self.assertEqual(writes.read_text(encoding='utf-8'), expected)

    def test_snapshot_uses_merged_manifest_and_stage_zero_draft(self) -> None:
        _write(self.catalog, self.catalog_text)
        _write(self.bindings, self.bindings_text)
        merge_manifest(self.catalog, self.bindings, self.output)
        snapshot = self.root / 'snapshot.json'
        writes = self.root / 'writes.tsv'
        self.assertEqual(
            export_snapshot(
                self.output,
                snapshot,
                mappings=self.root,
                reference_version='0.98.5a-RC9',
                include_drafts=True,
            ),
            2,
        )
        rows = json.loads(snapshot.read_text(encoding='utf-8'))
        self.assertEqual([row['translation'] for row in rows], ['旧译', ''])
        self.assertEqual([row['stage'] for row in rows], [0, 0])
        self.assertEqual(import_snapshot(self.output, snapshot, writes), 1)
        self.assertEqual(
            writes.read_bytes(), _manifest_row(_KEY, 7, 'Text', '旧译').encode('utf-8')
        )
        rows[0].update(stage=1, translation='确认译文')
        _write(snapshot, json.dumps(rows, ensure_ascii=False))
        self.assertEqual(import_snapshot(self.output, snapshot, writes), 1)
        self.assertEqual(
            writes.read_bytes(),
            _manifest_row(_KEY, 7, 'Text', '确认译文').encode('utf-8'),
        )

    def test_same_local_id_and_source_are_independent_across_jars(self) -> None:
        # 同号同文的两个 Jar 仍使用各自的命名空间。
        other = 'starfarer_obf.jar#000071'
        outputs = []
        for key, translation in ((_KEY, '船坞'), (other, '停靠')):
            jar = key.split('#')[0]
            catalog, binding, manifest, snapshot, writes = (
                self.root / f'{jar}.{suffix}'
                for suffix in ('catalog', 'binding', 'manifest', 'json', 'writes')
            )
            namespace = jar[:-4].replace('.', '_')
            _write(
                manifest,
                _manifest_row(key, 7, 'Dock').replace('starfarer_api', namespace),
            )
            split_manifest(manifest, catalog, binding)
            self.assertEqual(merge_manifest(catalog, binding, manifest), 1)
            export_snapshot(
                manifest, snapshot, mappings=self.root, reference_version='0.98.5a-RC9'
            )
            rows = json.loads(snapshot.read_text(encoding='utf-8'))
            self.assertEqual(
                [(r['key'], r['stage'], r['translation']) for r in rows], [(key, 0, '')]
            )
            rows[0].update(stage=5, translation=translation)
            _write(snapshot, json.dumps(rows, ensure_ascii=False))
            self.assertEqual(import_snapshot(manifest, snapshot, writes), 1)
            self.assertEqual(
                writes.read_bytes(),
                _manifest_row(key, 7, 'Dock', translation)
                .replace('starfarer_api', namespace)
                .encode(),
            )
            outputs.append((catalog, binding, manifest, snapshot, writes))

        for i, (catalog, _, manifest, _, writes) in enumerate(outputs):
            _, foreign_binding, _, foreign_snapshot, _ = outputs[1 - i]
            before = manifest.read_bytes(), writes.read_bytes()
            with self.assertRaisesRegex(ValueError, 'unknown catalog key'):
                merge_manifest(catalog, foreign_binding, manifest)
            with self.assertRaisesRegex(ValueError, 'unknown key'):
                import_snapshot(manifest, foreign_snapshot, writes)
            self.assertEqual((manifest.read_bytes(), writes.read_bytes()), before)

    def test_bad_catalog_never_replaces_output(self) -> None:
        _write(self.bindings, self.bindings_text)
        cases = (
            ('\ufeff' + self.catalog_text, 'expected TSV header'),
            (self.catalog_text.replace('draft_json', 'ordinal'), 'expected TSV header'),
            (_CATALOG, 'expected at least one mapping row'),
            (self.catalog_text + '\n', 'expected 6 TSV columns'),
            (self.catalog_text.replace(_KEY, 'dir/' + _KEY), 'invalid key'),
            (self.catalog_text.replace(_KEY, _OTHER), 'duplicate key'),
            (self.catalog_text.replace(_KEY, 'other.jar#000071'), 'expected one Jar'),
            (
                self.catalog_text.replace(_OWNER, 'not.a.jvm.owner'),
                'invalid stable method',
            ),
            (self.catalog_text.replace('"Text"', 'null'), 'original_json'),
            (self.catalog_text.replace('"旧译"', r'"\ud800"'), 'draft_json'),
        )
        _write(self.output, 'existing')
        for text, error in cases:
            with self.subTest(error=error, text=text):
                _write(self.catalog, text)
                with self.assertRaisesRegex(ValueError, error):
                    merge_manifest(self.catalog, self.bindings, self.output)
                self.assertEqual(self.output.read_bytes(), b'existing')

    def test_bad_bindings_never_replaces_output(self) -> None:
        _write(self.catalog, self.catalog_text)
        header, first, second = self.bindings_text.splitlines(keepends=True)
        cases = (
            (self.bindings_text.replace('ordinal', 'position'), 'expected TSV header'),
            (header + first, 'missing 1 catalog key'),
            (header + first + first, 'duplicate key'),
            (
                header + first + second.replace(_OTHER, 'starfarer.api.jar#000100'),
                'unknown catalog key',
            ),
            (header + first + second.replace('\t11\t', '\t7\t'), 'duplicate use site'),
            (header + first + second.replace(_DESC, '(V)V'), 'invalid stable method'),
            (header + first + second.replace(_DESC, '()V'), 'stable method mismatch'),
            (
                header + first + second.replace(_OWNER, 'shadow/Other'),
                'stable method mismatch',
            ),
            (
                header + first + second.replace(_METHOD, '<init>'),
                'stable method mismatch',
            ),
            (header + first + second.replace('"Text"', '"Text "'), 'original mismatch'),
            (header + first + second.replace('"Text"', '[]'), 'expected_original_json'),
        )
        for text, error in cases:
            with self.subTest(error=error, text=text):
                _write(self.bindings, text)
                with self.assertRaisesRegex(ValueError, error):
                    merge_manifest(self.catalog, self.bindings, self.output)
                self.assertFalse(self.output.exists())
        for raw in ('-1', '01', '2147483648', '１', ' 1', ''):
            with self.subTest(ordinal=raw):
                _write(
                    self.bindings,
                    header + first + second.replace('\t11\t', f'\t{raw}\t'),
                )
                with self.assertRaisesRegex(ValueError, 'invalid ordinal'):
                    merge_manifest(self.catalog, self.bindings, self.output)
                self.assertFalse(self.output.exists())

    def test_split_rejects_malformed_manifest_before_writing_either_table(self) -> None:
        first = _manifest_row(_KEY, 7, 'Text')
        cases = (
            ('', 'expected at least one mapping row'),
            (first.rstrip(), 'expected 7 TSV columns'),
            (first + first, 'duplicate key'),
            (first + _manifest_row(_OTHER, 7, 'Text'), 'duplicate use site'),
            (first + _manifest_row('other.jar#000009', 11, 'Text'), 'expected one Jar'),
            (first.replace('\t7\t', '\t-1\t'), 'invalid ordinal'),
            (first.replace('VGV4dA==', '***'), 'invalid base64 UTF-8'),
            (first.replace('VGV4dA==', '/w=='), 'invalid base64 UTF-8'),
            (first.replace('VGV4dA==', 'VGV4dB=='), 'non-canonical base64'),
            ('\ufeff' + first, 'invalid key'),
        )
        _write(self.catalog, 'existing catalog')
        _write(self.bindings, 'existing bindings')
        for text, error in cases:
            with self.subTest(error=error, text=text):
                _write(self.input, text)
                with self.assertRaisesRegex(ValueError, error):
                    split_manifest(self.input, self.catalog, self.bindings)
                self.assertEqual(self.catalog.read_bytes(), b'existing catalog')
                self.assertEqual(self.bindings.read_bytes(), b'existing bindings')

    def test_outputs_cannot_alias_sources_or_each_other(self) -> None:
        manifest = _manifest_row(_KEY, 7, 'Text')
        _write(self.input, manifest)
        for catalog, bindings in (
            (self.input, self.bindings),
            (self.catalog, self.catalog),
        ):
            with self.subTest(catalog=catalog, bindings=bindings):
                with self.assertRaisesRegex(
                    ValueError, 'output paths must be distinct'
                ):
                    split_manifest(self.input, catalog, bindings)
                self.assertFalse(self.catalog.exists())
                self.assertFalse(self.bindings.exists())
        self.assertEqual(self.input.read_bytes(), manifest.encode('utf-8'))
        split_manifest(self.input, self.catalog, self.bindings)
        before = self.bindings.read_bytes()
        with self.assertRaisesRegex(ValueError, 'output paths must be distinct'):
            merge_manifest(self.catalog, self.bindings, self.bindings)
        self.assertEqual(self.bindings.read_bytes(), before)

    def test_cli_returns_failure_without_replacing_existing_manifest(self) -> None:
        _write(self.input, _manifest_row(_KEY, 7, 'Text'))
        merge = ['merge', str(self.catalog), str(self.bindings), str(self.output)]
        with redirect_stdout(StringIO()) as stdout:
            self.assertEqual(main(['split', str(self.input), *merge[1:3]]), 0)
            self.assertEqual(main(merge), 0)
        self.assertEqual(stdout.getvalue(), 'split: 1 entries\nmerge: 1 entries\n')
        _write(self.bindings, self.bindings_text.replace('"Text"', '"Drift"'))
        with (
            redirect_stderr(StringIO()) as stderr,
            self.assertRaises(SystemExit) as exc,
        ):
            main(merge)
        self.assertEqual(exc.exception.code, 1)
        self.assertIn('original mismatch', stderr.getvalue())
        self.assertEqual(self.output.read_bytes(), self.input.read_bytes())


if __name__ == '__main__':
    unittest.main()

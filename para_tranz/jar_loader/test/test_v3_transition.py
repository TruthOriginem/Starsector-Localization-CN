"""Controlled v3 transitions across versions and Jar identities."""

import base64
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot

_CATALOG = 'key\towner\tmethod\tdescriptor\toriginal_json\tdraft_json\n'
_BINDINGS = 'key\towner\tmethod\tdescriptor\tordinal\texpected_original_json\n'
_OLD_KEY = 'starfarer.api.jar#000031'
_NEW_JAR_KEY = 'starfarer_obf.jar#000074'
_OLD_OWNER = 'shadow/starfarer_api/class_000031'
_NEW_OWNER = 'shadow/starfarer_api/class_000132'
_NEW_JAR_OWNER = 'shadow/starfarer_obf/class_000074'
_DESCRIPTOR = '(Ljava/lang/String;)Ljava/lang/String;'
_OLD_ORIGINAL = 'Signal received from %s.'
_NEW_ORIGINAL = 'Priority signal received from %s.'
_OLD_TRANSLATION = '收到来自 %s 的信号。'
_NEW_TRANSLATION = '收到来自 %s 的优先信号。'


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding='utf-8', newline='')


def _encoded(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _write_line(
    key: str, owner: str, method: str, ordinal: int, original: str, translation: str
) -> bytes:
    fields = (
        key,
        owner,
        method,
        _DESCRIPTOR,
        str(ordinal),
        _encoded(original),
        _encoded(translation),
    )
    return ('\t'.join(fields) + '\n').encode('utf-8')


class V3TransitionTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def version(
        self,
        name: str,
        *,
        key: str,
        owner: str,
        method: str,
        ordinal: int,
        original: str,
        draft: str,
    ) -> tuple[Path, Path, Path]:
        directory = self.root / name
        directory.mkdir()
        catalog = directory / 'catalog.tsv'
        bindings = directory / 'bindings.tsv'
        manifest = directory / 'manifest.tsv'
        identity = '\t'.join((key, owner, method, _DESCRIPTOR))
        original_json = json.dumps(original, ensure_ascii=False)
        draft_json = json.dumps(draft, ensure_ascii=False)
        _write(catalog, f'{_CATALOG}{identity}\t{original_json}\t{draft_json}\n')
        _write(bindings, f'{_BINDINGS}{identity}\t{ordinal}\t{original_json}\n')
        self.assertEqual(merge_manifest(catalog, bindings, manifest), 1)
        return catalog, bindings, manifest

    def snapshot(self, manifest: Path, name: str, version: str) -> tuple[Path, list]:
        key, owner, method, *_ = manifest.read_text(encoding='utf-8').split('\t')
        folder = self.root / version / 'windows/display'
        folder.mkdir(parents=True)
        _write(
            folder / (key.partition('#')[0] + '.tiny'),
            'tiny\t2\t0\tobf\tintermediary\n'
            f'c\tgame/Item\t{owner}\n\tm\t{_DESCRIPTOR}\tshow\t{method}\n',
        )
        path = self.root / name
        self.assertEqual(
            export_snapshot(
                manifest,
                path,
                reference_version=version,
                include_drafts=True,
                mappings=self.root,
            ),
            1,
        )
        return path, json.loads(path.read_text(encoding='utf-8'))

    def test_same_jar_same_key_moves_to_new_binding(self) -> None:
        _, _, old = self.version(
            'old',
            key=_OLD_KEY,
            owner=_OLD_OWNER,
            method='method_000011',
            ordinal=4,
            original=_OLD_ORIGINAL,
            draft=_OLD_TRANSLATION,
        )
        _, _, current = self.version(
            'current',
            key=_OLD_KEY,
            owner=_NEW_OWNER,
            method='method_000112',
            ordinal=19,
            original=_OLD_ORIGINAL,
            draft=_OLD_TRANSLATION,
        )
        old_snapshot, rows = self.snapshot(old, 'old.json', '0.98a-RC8')
        rows[0]['stage'] = 3
        _write(old_snapshot, json.dumps(rows, ensure_ascii=False))
        _, new_rows = self.snapshot(current, 'new.json', '0.98.5a-RC9')
        self.assertEqual(rows[0]['key'], new_rows[0]['key'])
        self.assertNotEqual(rows[0]['context'], new_rows[0]['context'])

        writes = self.root / 'writes.tsv'
        self.assertEqual(import_snapshot(current, old_snapshot, writes), 1)
        self.assertEqual(
            writes.read_bytes(),
            _write_line(
                _OLD_KEY,
                _NEW_OWNER,
                'method_000112',
                19,
                _OLD_ORIGINAL,
                _OLD_TRANSLATION,
            ),
        )

    def test_changed_original_rejects_old_snapshot_and_keeps_stage_zero_translation(
        self,
    ) -> None:
        _, _, old = self.version(
            'old',
            key=_OLD_KEY,
            owner=_OLD_OWNER,
            method='method_000011',
            ordinal=4,
            original=_OLD_ORIGINAL,
            draft=_OLD_TRANSLATION,
        )
        _, _, current = self.version(
            'current',
            key=_OLD_KEY,
            owner=_NEW_OWNER,
            method='method_000112',
            ordinal=19,
            original=_NEW_ORIGINAL,
            draft=_OLD_TRANSLATION,
        )
        old_snapshot, rows = self.snapshot(old, 'old.json', '0.98a-RC8')
        rows[0]['stage'] = 3
        _write(old_snapshot, json.dumps(rows, ensure_ascii=False))
        writes = self.root / 'writes.tsv'
        _write(writes, 'previous output')
        with self.assertRaisesRegex(ValueError, 'original mismatch'):
            import_snapshot(current, old_snapshot, writes)
        self.assertEqual(writes.read_bytes(), b'previous output')

        draft, current_rows = self.snapshot(current, 'draft.json', '0.98.5a-RC9')
        self.assertEqual(current_rows[0]['original'], _NEW_ORIGINAL)
        self.assertEqual(current_rows[0]['translation'], _OLD_TRANSLATION)
        self.assertEqual(current_rows[0]['stage'], 0)
        self.assertEqual(import_snapshot(current, draft, writes), 1)
        self.assertEqual(
            writes.read_bytes(),
            _write_line(
                _OLD_KEY,
                _NEW_OWNER,
                'method_000112',
                19,
                _NEW_ORIGINAL,
                _OLD_TRANSLATION,
            ),
        )

        current_rows[0].update(stage=1, translation=_NEW_TRANSLATION)
        approved = self.root / 'approved.json'
        _write(approved, json.dumps(current_rows, ensure_ascii=False))
        self.assertEqual(import_snapshot(current, approved, writes), 1)
        self.assertEqual(
            writes.read_bytes(),
            _write_line(
                _OLD_KEY,
                _NEW_OWNER,
                'method_000112',
                19,
                _NEW_ORIGINAL,
                _NEW_TRANSLATION,
            ),
        )
        self.assertEqual(import_snapshot(current, draft, writes), 1)
        self.assertEqual(
            writes.read_bytes(),
            _write_line(
                _OLD_KEY,
                _NEW_OWNER,
                'method_000112',
                19,
                _NEW_ORIGINAL,
                _OLD_TRANSLATION,
            ),
        )

    def test_move_to_other_jar_keeps_old_history_and_uses_current_snapshot(
        self,
    ) -> None:
        old_catalog, old_bindings, old = self.version(
            'old',
            key=_OLD_KEY,
            owner=_OLD_OWNER,
            method='method_000011',
            ordinal=4,
            original=_OLD_ORIGINAL,
            draft=_OLD_TRANSLATION,
        )
        old_snapshot, rows = self.snapshot(old, 'old.json', '0.98a-RC8')
        rows[0]['stage'] = 3
        _write(old_snapshot, json.dumps(rows, ensure_ascii=False))
        history = {
            p: p.read_bytes() for p in (old_catalog, old_bindings, old, old_snapshot)
        }
        _, _, current = self.version(
            'current',
            key=_NEW_JAR_KEY,
            owner=_NEW_JAR_OWNER,
            method='method_000074',
            ordinal=8,
            original=_OLD_ORIGINAL,
            draft=_OLD_TRANSLATION,
        )
        writes = self.root / 'writes.tsv'
        _write(writes, 'previous output')
        with self.assertRaisesRegex(ValueError, 'unknown key'):
            import_snapshot(current, old_snapshot, writes)
        self.assertEqual(writes.read_bytes(), b'previous output')
        draft, current_rows = self.snapshot(current, 'new.json', '0.98.5a-RC9')
        self.assertEqual(current_rows[0]['key'], _NEW_JAR_KEY)
        self.assertEqual(current_rows[0]['translation'], _OLD_TRANSLATION)
        self.assertEqual(current_rows[0]['stage'], 0)
        self.assertEqual(import_snapshot(current, draft, writes), 1)
        self.assertEqual(
            writes.read_bytes(),
            _write_line(
                _NEW_JAR_KEY,
                _NEW_JAR_OWNER,
                'method_000074',
                8,
                _OLD_ORIGINAL,
                _OLD_TRANSLATION,
            ),
        )
        for path, content in history.items():
            self.assertEqual(path.read_bytes(), content)


if __name__ == '__main__':
    unittest.main()

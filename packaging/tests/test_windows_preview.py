import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_rc8_fonts import font, png

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_manifest as m  # noqa: E402
import windows_preview as preview  # noqa: E402
from rc8_fonts import FONT_NAMES, compare_fonts  # noqa: E402


def replay(commits, temp):
    default = temp / 'work/localization'
    files = {}
    for name in m.STATIC | {'data/sample.txt'} | set(m.JARS):
        path = default / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'sample')
        if name not in m.JARS:
            files[name] = {
                'source': 'static' if name in m.STATIC else 'mapped_file',
                'comparison': 'identical',
            }
    profiles = {}
    for i, profile in enumerate(commits):
        folder = default if i == 0 else temp / profile / 'localization'
        fonts = folder / 'graphics/fonts'
        fonts.mkdir(parents=True, exist_ok=True)
        for name in FONT_NAMES:
            (fonts / f'{name}.fnt').write_text(font(name, profile), encoding='utf-8')
            (fonts / f'{name}_0.png').write_bytes(png(color=i))
        (folder / 'localization_version.json').write_bytes(
            m.encode(
                {
                    'version': m.VERSION,
                    'game_version': m.GAME,
                    'branch': 'master' if i == 0 else 'font-' + profile,
                }
            )
        )
        if i:
            profiles[profile] = compare_fonts(default, folder, profile)
    warnings = [
        'ise_offerBribeSelNotEnough$ ESCAPE',
        'PLLeaveThreatsC2$ 再也不能加入联盟',
        'spacers_manual_campaign.txt 未写入译文',
    ]
    jars = {name: {'byte_identical': True} for name in m.JARS}
    return {
        'mode': 'offline-baseline-only',
        'release_ready': False,
        'game_version': m.GAME,
        'platform': 'windows',
        'commits': commits,
        'alexson': m.ALEXSON,
        'font_profiles': profiles,
        'inputs': {
            'mappings': 102,
            'unmapped_snapshots': m.SNAPSHOT['untouched_files'],
            'snapshot_entries': {'data/campaign/reports.json': 99},
        },
        'clean_import': {
            'counts': {'identical': 50, 'line_endings': 661, 'different': 64},
            'files': files,
        },
        'incremental_import': {
            'counts': {'identical': 51, 'line_endings': 724},
            'files': files,
        },
        'clean_warnings': warnings,
        'incremental_warnings': warnings,
        'original_jar_comparison': jars,
        'localized_jar_comparison': jars,
        'incremental_jar_comparison': jars,
    }


class WindowsPreviewTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name).resolve()
        self.root = self.temp / 'build'
        self.out = self.temp / 'package'
        self.enterContext(
            patch.object(m, 'FILE_COUNT', len(m.STATIC) + len(m.JARS) + 1)
        )
        self.replay = self.enterContext(
            patch.object(preview.baseline, 'replay', side_effect=replay)
        )
        self.snapshot = self.enterContext(
            patch.object(preview, 'verify_snapshot', return_value=m.SNAPSHOT)
        )

    def build(self) -> tuple[Path, str, str, str]:
        digest = preview.build(self.root, m.TARGET)
        return self.root, digest, m.TARGET, 'simsong'

    def test_one_build_three_fonts_and_one_verified_package(self):
        args = self.build()
        self.replay.assert_called_once()
        data = m.verify(*args)
        self.assertFalse(data['release_ready'])
        self.assertEqual(set(data['profiles']), set(m.COMMITS))
        self.assertEqual(
            data['profiles']['simsong']['data/sample.txt']['owner'], 'mapped_file'
        )
        receipt = preview.package(*args, self.out, kind='zip')
        self.assertEqual(receipt['manifest_sha256'], args[1])
        self.assertFalse(receipt['release_ready'])
        with zipfile.ZipFile(self.out / receipt['file']) as z:
            self.assertEqual(
                json.loads(z.read('localization/localization_version.json'))['branch'],
                'font-simsong',
            )
        for path in (
            self.root,
            self.out,
            self.root / 'lantinghei/new',
            self.out / 'new',
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                preview.build(path, m.TARGET)
        self.replay.assert_called_once()
        self.assertEqual(set(self.temp.iterdir()), {self.root, self.out})

    def test_failure_cleanup_and_snapshot_gate(self):
        self.snapshot.return_value = dict(m.SNAPSHOT, untouched_files=[])
        with self.assertRaisesRegex(ValueError, '快照'):
            self.build()
        self.assertEqual(list(self.temp.iterdir()), [])
        self.replay.side_effect = RuntimeError('import failure')
        with self.assertRaises(RuntimeError):
            self.build()
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_temp_and_repository_alias_guard_before_replay(self):
        sub = self.temp / 'child'
        sub.mkdir()
        with (
            patch.object(m.baseline, 'ROOT', sub / '..'),
            self.assertRaises(ValueError),
        ):
            self.build()
        with (
            patch.object(tempfile, 'gettempdir', return_value=str(sub)),
            self.assertRaises(ValueError),
        ):
            self.build()
        for path in (Path('relative'), sub / '../other', self.temp / 'file:stream'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                preview.build(path, m.TARGET)
        (sub / '.git').write_text('gitdir: elsewhere', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '工作区'):
            preview.build(sub / 'result', m.TARGET)
        self.replay.assert_not_called()

    def test_gate_rejects_jar_drift_new_warnings_and_wrong_inputs(self):
        audit = replay(m.COMMITS.copy(), self.temp)
        audit['review_required'] = preview.baseline.review_findings(audit)
        m.check_audit(audit, m.SNAPSHOT)
        for row, key, value in (
            (audit['commits'], 'simsong', 'master'),
            (audit['incremental_jar_comparison'][m.JARS[0]], 'byte_identical', False),
            (audit, 'incremental_warnings', ['other']),
            (audit, 'review_required', []),
        ):
            with (
                self.subTest(key=key),
                patch.dict(row, {key: value}),
                self.assertRaises(ValueError),
            ):
                m.check_audit(audit, m.SNAPSHOT)

    def test_profile_metadata_and_font_must_agree(self):
        args = self.build()
        name = 'localization_version.json'
        (self.root / 'simsong' / name).write_bytes(
            (self.root / 'zongyi' / name).read_bytes()
        )
        with self.assertRaisesRegex(ValueError, '分支'):
            m.verify(*args)

    def test_wrong_identity_and_modified_manifest(self):
        root, digest, target, profile = self.build()
        for values in (
            ('wrong', target, profile),
            (digest, 'linux', profile),
            (digest, target, 'other'),
        ):
            with self.assertRaises(ValueError):
                m.verify(root, *values)
        path = root / 'manifest.json'
        original = path.read_bytes()
        for raw in (
            original.replace(b'"complete": true', b'"complete": false'),
            original.replace(
                b'"complete": true', b'"complete": false, "complete": true'
            ),
            original.replace(b'"release_ready": false', b'"release_ready": true'),
        ):
            path.write_bytes(raw)
            for sha in (digest, hashlib.sha256(raw).hexdigest()):
                with self.assertRaises(ValueError):
                    m.verify(root, sha, target, profile)

    def test_all_profiles_checked_before_packaging(self):
        args = self.build()
        folder = self.root / 'zongyi'
        with patch.object(preview, 'build_zip') as pack:
            extra = folder / 'empty'
            extra.mkdir()
            with self.assertRaises(ValueError):
                preview.package(*args, self.out, kind='zip')
            extra.rmdir()
            extra.write_bytes(b'file')
            with self.assertRaises(ValueError):
                preview.package(*args, self.out, kind='zip')
            extra.unlink()
            path = folder / m.JARS[0]
            path.write_bytes(b'tamper')
            with self.assertRaises(ValueError):
                preview.package(*args, self.out, kind='zip')
            path.unlink()
            with self.assertRaises(ValueError):
                preview.package(*args, self.out, kind='zip')
            pack.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_untrusted_game_and_changed_copy_never_reach_packager(self):
        args = self.build()
        game = self.temp / 'stock'
        game.mkdir()
        with patch.object(preview, 'build_zip') as pack:
            with self.assertRaises(RuntimeError):
                preview.package(*args, self.out, kind='zip', game=game)
            with (
                patch.object(
                    preview,
                    'validate_original_game_folder',
                    side_effect=[None, RuntimeError('drift')],
                ) as validate,
                self.assertRaisesRegex(RuntimeError, 'drift'),
            ):
                preview.package(*args, self.out, kind='zip', game=game)
            self.assertEqual(validate.call_count, 2)
            self.assertNotEqual(validate.call_args_list[1].args[0], game)
            with (
                patch.object(preview, 'inventory', return_value={}),
                self.assertRaisesRegex(ValueError, '副本'),
            ):
                preview.package(*args, self.out, kind='zip')
            pack.assert_not_called()
        self.assertEqual(set(self.temp.iterdir()), {self.root, game})

    def test_compiler_failure_does_not_publish_partial_result(self):
        args = self.build()

        def fail(work, output, **kwargs):
            output.write_bytes(b'partial')
            raise RuntimeError('failed')

        with (
            patch.object(preview.baseline, 'extract') as extract,
            patch.object(preview, 'build_exe', side_effect=fail),
            self.assertRaisesRegex(RuntimeError, 'failed'),
        ):
            preview.package(*args, self.out, kind='exe', iscc=self.temp / 'ISCC.exe')
        self.assertEqual(extract.call_args.args[0], m.COMMITS['lantinghei'])
        self.assertEqual(list(self.temp.iterdir()), [self.root])

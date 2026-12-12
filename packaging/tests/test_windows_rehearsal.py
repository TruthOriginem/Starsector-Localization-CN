import hashlib
import json
import sys
import tempfile
import unittest
from itertools import permutations
from pathlib import Path
from unittest.mock import patch

from test_rehearsal_settings import fixture, translated

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import windows_rehearsal as run  # noqa: E402
from game_integrity import calculate_tree_integrity  # noqa: E402
from rehearsal_audit import tree  # noqa: E402


def put(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class RehearsalTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name).resolve(strict=True)
        self.root = self.base / 'build'
        self.game = self.base / 'stock'
        self.output = self.base / 'report'
        core = self.game / run.PREFIX
        player = (
            fixture()
            .replace(b'        "Common"', b'\t\t"Common"')
            .replace(b'"custom":', b'"fps":60,\n    "custom":')
        )
        put(core / run.SETTINGS, player)
        for name in (
            'starsector.exe',
            'vmparams',
            'jre/bin/java.exe',
            'saves/old/slot',
            'mods/example/mod_info.json',
        ):
            put(self.game / name, b'protected')
        put(core / 'graphics/fonts/orbitron12_0.png', b'original shared page')
        put(core / 'native/windows/library.dll', b'native')
        descriptor = 'graphics/fonts/orbitron12condensed.fnt'
        for name in (run.COVER - run.ADDED) | {descriptor, 'starfarer.api.jar'}:
            put(core / name, b'stock')
        profiles = {}
        for font in run.COMMITS:
            files = dict.fromkeys(run.ADDED, b'new')
            files.update(dict.fromkeys(run.COVER, font.encode()))
            files[run.SETTINGS] = translated()
            files[descriptor] = b'page id=0 file="orbitron12condensed_0.png"'
            files['starfarer.api.jar'] = b'common text jar'
            profiles[font] = {}
            for name, data in files.items():
                put(self.root / font / name, data)
                profiles[font][name] = {'sha256': hashlib.sha256(data).hexdigest()}
        self.data = {'profiles': profiles}
        self.verify = self.enterContext(
            patch.object(run, 'verify', return_value=self.data)
        )
        self.original = calculate_tree_integrity(self.game)
        self.validate = self.enterContext(
            patch.object(
                run, 'validate_original_game_folder', side_effect=self.validate_game
            )
        )
        self.initial = tree(self.base)

    def validate_game(self, path, version):
        self.assertEqual(version, run.GAME)
        self.assertEqual(calculate_tree_integrity(path), self.original)
        return self.original

    def rehearse(self):
        return run.rehearse(self.root, 'digest', run.TARGET, self.game, self.output)

    def test_six_switches_recovery_and_read_only_inputs(self):
        report = self.rehearse()
        self.assertEqual(
            json.loads((self.output / 'rehearsal.json').read_bytes()), report
        )
        self.assertFalse(report['release_ready'])
        self.assertTrue(report['initial_tree_restored'])
        self.assertTrue(report['post_install_edit_refused'])
        self.assertEqual(report['repeat_writes'], 0)
        self.assertEqual(set(report['added']), run.ADDED)
        self.assertEqual(report['replaced'], 9)
        switches = report['switches']
        self.assertCountEqual(
            [(s['from'], s['to']) for s in switches], permutations(run.COMMITS, 2)
        )
        for switch in switches:
            self.assertEqual(switch['written'], sorted(run.COVER))
        self.assertEqual(self.verify.call_count, 2)
        self.assertEqual(self.validate.call_count, 3)
        self.assertEqual(
            {p: v for p, v in tree(self.base).items() if p.split('/')[0] != 'report'},
            self.initial,
        )
        self.assertEqual(list(tree(self.output)), ['rehearsal.json'])
        with self.assertRaisesRegex(ValueError, '输出已存在'):
            self.rehearse()
        self.assertEqual(
            json.loads((self.output / 'rehearsal.json').read_bytes()), report
        )

    def test_rejects_invalid_inputs_before_copy(self):
        with patch.object(run, 'copy_inputs') as copy:
            self.verify.side_effect = ValueError('manifest')
            with self.assertRaisesRegex(ValueError, 'manifest'):
                self.rehearse()
            self.verify.side_effect = None
            self.validate.side_effect = RuntimeError('stock')
            with self.assertRaisesRegex(RuntimeError, 'stock'):
                self.rehearse()
            copy.assert_not_called()
        self.assertEqual(tree(self.base), self.initial)

    def test_staging_cleans_up_copy_and_late_failures(self):
        def failed_copy(_source, destination):
            put(destination / 'partial', b'partial')
            raise OSError('copy failed')

        with (
            patch.object(run, 'copy_inputs', side_effect=failed_copy),
            self.assertRaisesRegex(OSError, 'copy failed'),
        ):
            self.rehearse()
        self.assertEqual(tree(self.base), self.initial)
        self.verify.side_effect = [self.data, ValueError('preview drift')]
        with self.assertRaisesRegex(ValueError, 'preview drift'):
            self.rehearse()
        self.assertEqual(tree(self.base), self.initial)

    def test_rejects_changed_settings_template_in_exercise(self):
        self.data['profiles']['lantinghei'][run.SETTINGS]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, '配置模板'):
            self.rehearse()
        self.assertEqual(tree(self.base), self.initial)

    def test_no_output_in_either_input(self):
        for parent in (self.game, self.root):
            with (
                self.subTest(parent=parent),
                self.assertRaisesRegex(ValueError, '输入与输出'),
            ):
                run.rehearse(
                    self.root, 'digest', run.TARGET, self.game, parent / 'report'
                )
        self.verify.assert_not_called()
        self.assertEqual(tree(self.base), self.initial)

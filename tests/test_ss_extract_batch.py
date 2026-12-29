import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.config import CONTEXT_HEADER
from ss_tool import actions, jars


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _contents(root: Path) -> dict[Path, bytes]:
    return {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}


class ExtractBatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.repo = root / 'repo'
        self.game = root / 'game'
        self.game.mkdir()
        self.snapshot = self.repo / 'para_tranz/output'
        self.output = root / 'candidate'
        _write(self.snapshot / 'other/nested.txt', '保留非 Jar 文件\n')
        self.keys = self._fixture(jars.TRANSLATABLE[0], 11) + self._fixture(
            jars.TRANSLATABLE[1], 12
        )
        self.before = _contents(self.snapshot)
        self.enterContext(patch.object(actions, '_REPO', self.repo))
        self.enterContext(
            patch(
                'ss_tool.review_groups.registry',
                return_value={'api:example': '00001', 'obf:example': '00002'},
            )
        )
        self.enterContext(
            patch.object(actions.stock, 'resolve_game_root', return_value=self.game)
        )
        self.enterContext(patch.object(actions, '_verify'))
        self.enterContext(patch.object(jars, '_prepare_java'))
        self.java = self.enterContext(patch.object(jars, '_run_java'))
        self.enterContext(patch('sys.stdout', new_callable=io.StringIO))

    def _fixture(self, jar: str, count: int) -> list[str]:
        # 同文不同位置，稳定清单带草稿；只有显式键可以决定追加哪一条。
        data = self.repo / 'para_tranz/jar_v3'
        stem = jar.removesuffix('.jar')
        owner = 'shadow/' + stem.replace('.', '_') + '/Test'
        keys = [f'{jar}#{n:06d}' for n in range(1, count + 2)]
        columns = 'key\towner\tmethod\tdescriptor\t'
        stable = columns + 'original_json\tdraft_json\n'
        bindings = columns + 'ordinal\texpected_original_json\n'
        for n, key in enumerate(keys):
            prefix = f'{key}\t{owner}\tshow\t()V\t'
            stable += prefix + '" Same "\t"映射草稿"\n'
            bindings += prefix + f'{n}\t" Same "\n'
        _write(data / 'stable' / f'{jar}.tsv', stable)
        _write(
            data / 'bindings' / jars._VERSION / 'post-display' / f'{jar}.tsv', bindings
        )
        _write(
            data / 'review_groups' / f'{jar}.tsv',
            f'group\tkey\nexample\t{keys[0]}\nexample\t{keys[1]}\n',
        )
        _write(
            data / 'numbering' / f'{jar}.json',
            json.dumps(
                {'nextEntryId': f'{count + 2:06d}', 'reserved': [], 'retired': []}
            ),
        )
        _write(
            self.repo
            / 'jar_pre_processing/mappings'
            / jars._VERSION
            / 'display'
            / f'{jar}.tiny',
            f'tiny\t2\t0\tobf\tintermediary\nc\tExample\t{owner}\n\tm\t()V\trender\tshow\n',
        )
        existing = {
            'key': keys[0],
            'original': ' Same ',
            'translation': '保留本地草稿',
            'stage': 0,
            'context': CONTEXT_HEADER + '\n人工附注',
        }
        _write(self.snapshot / f'{stem}.json', json.dumps([existing]))
        return keys[1:]

    def test_joint_validation_and_complete_copy(self):
        keys = self.keys[::-1]
        with (
            patch.object(jars, 'validate_jars', wraps=jars.validate_jars) as validate,
            patch.object(actions, '_publish', wraps=actions._publish) as publish,
        ):
            self.assertEqual(actions.run('extract', key=keys, output=self.output), 0)
        validate.assert_called_once()
        self.java.assert_called_once()
        publish.assert_called_once()
        self.assertEqual(_contents(self.snapshot), self.before)
        result = _contents(self.output)
        self.assertEqual(result.keys(), self.before.keys())
        for path, before in self.before.items():
            if path.suffix != '.json':
                self.assertEqual(result[path], before)
                continue
            first, *added = json.loads(result[path])
            self.assertEqual([first], json.loads(before))
            expected = [k for k in keys if k.startswith(path.stem + '.jar#')]
            self.assertEqual([r['key'] for r in added], expected)
            for row in added:
                self.assertEqual(
                    (row['original'], row['translation'], row['stage']),
                    (' Same ', '', 0),
                )
                self.assertTrue(row['context'].startswith(CONTEXT_HEADER + '\n'))
                self.assertIn('Example.render', row['context'])
                self.assertEqual(
                    '关联词条组：' in row['context'], row['key'].endswith('#000002')
                )

                if row['key'].endswith('#000002'):
                    number = '00001' if path.stem == 'starfarer.api' else '00002'
                    self.assertTrue(row['context'].endswith(f'>{number}</a>'))

    def test_reject_invalid_existing_duplicate_and_unlisted_keys(self):
        for key, message in [
            ('../x.jar#000001', '有效的 Jar 键'),
            ('starfarer_obf.jar#000001', '已存在'),
            (self.keys[0], '重复'),
            ('starfarer_obf.jar#999999', '未找到'),
        ]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, message):
                actions.run('extract', key=[*self.keys, key], output=self.output)
            self.assertFalse(self.output.exists())
            self.assertEqual(_contents(self.snapshot), self.before)
        self.java.assert_not_called()

    def test_missing_key_is_not_inferred_from_same_text(self):
        with self.assertRaisesRegex(ValueError, self.keys[-1]):
            actions.run('extract', key=self.keys[:-1], output=self.output)
        self.java.assert_not_called()
        self.assertFalse(self.output.exists())
        self.assertEqual(_contents(self.snapshot), self.before)

    def test_failed_validation_does_not_publish(self):
        self.java.side_effect = RuntimeError('验证中断')
        with self.assertRaisesRegex(RuntimeError, '验证中断'):
            actions.run('extract', key=self.keys, output=self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(_contents(self.snapshot), self.before)

    def test_no_in_place_batch_or_unsafe_output(self):
        with self.assertRaisesRegex(ValueError, '--output'):
            actions.run('extract', key=self.keys)
        _write(self.output / 'keep', '原有文件')
        for target in (self.game / 'new', self.snapshot / 'new', self.output):
            with self.subTest(target=target), self.assertRaises(ValueError):
                actions.run('extract', key=self.keys, output=target)
        self.assertEqual(_contents(self.snapshot), self.before)
        self.assertEqual(
            _contents(self.output), {Path('keep'): '原有文件'.encode('utf-8')}
        )
        self.assertFalse((self.game / 'new').exists())

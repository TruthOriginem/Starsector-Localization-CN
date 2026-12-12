import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rc8_baseline  # noqa: E402


class BaselineTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, content=b''):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_compare_refs_real_git_diff(self):
        repo = self.root / 'repo'
        repo.mkdir()
        env = os.environ.copy()
        env.update(
            GIT_CONFIG_NOSYSTEM='1',
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT='0',
        )

        def git(*args):
            return (
                subprocess.check_output(
                    [
                        'git',
                        '-c',
                        'user.name=Test',
                        '-c',
                        'user.email=test@example.com',
                        '-c',
                        'commit.gpgsign=false',
                        '-c',
                        'core.autocrlf=false',
                        '-c',
                        f'core.hooksPath={self.root / "no-hooks"}',
                        *args,
                    ],
                    cwd=repo,
                    env=env,
                    stderr=subprocess.STDOUT,
                )
                .decode('utf-8')
                .strip()
            )

        git('init', '-q')
        paths = rc8_baseline.OVERLAY | {'README.md'}
        refs = {}
        for profile in ('lantinghei', 'simsong', 'zongyi'):
            for name in paths:
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(profile, encoding='utf-8')
            git('add', '--all')
            git('commit', '-q', '-m', profile)
            refs[profile] = git('rev-parse', 'HEAD')

        def real_diff(*args, **kwargs):
            return rc8_baseline_git(*args, repo=repo, **kwargs)

        rc8_baseline_git = rc8_baseline.git
        with mock.patch.object(rc8_baseline, 'git', side_effect=real_diff):
            rc8_baseline.compare_refs(refs)
            (repo / 'unexpected.txt').write_text('extra', encoding='utf-8')
            git('add', '--all')
            git('commit', '-q', '-m', 'unexpected')
            refs['zongyi'] = git('rev-parse', 'HEAD')
            with self.assertRaisesRegex(ValueError, 'unexpected.txt'):
                rc8_baseline.compare_refs(refs)

    def test_compare_refs_rejects_missing_or_non_modified_overlay(self):
        expected = sorted(rc8_baseline.OVERLAY | {'README.md'})
        refs = {'a': 'one', 'b': 'two', 'c': 'three'}
        for missing, status in ((True, 'M'), (False, 'D')):
            rows = [('M', name) for name in expected]
            if missing:
                rows.pop()
            else:
                rows[-1] = (status, rows[-1][1])
            output = ''.join(f'{state}\0{name}\0' for state, name in rows)
            with (
                self.subTest(missing=missing),
                mock.patch.object(rc8_baseline, 'git', return_value=output),
                self.assertRaisesRegex(ValueError, 'unexpected differences'),
            ):
                rc8_baseline.compare_refs(refs)

    def test_inventory_missing_snapshot_and_ambiguous_mapping(self):
        for jar in rc8_baseline.JARS[:2]:
            self.write(f'original/{jar}', b'jar')
        self.write('original/data/test.csv', b'csv')
        rules = [
            {'path': jar, 'type': 'jar', 'combined_output': f'{jar}.json'}
            for jar in rc8_baseline.JARS[:2]
        ] + [{'path': 'data/test.csv', 'type': 'csv'}]
        mapping = self.root / 'para_tranz/para_tranz_map.json'
        mapping.parent.mkdir(parents=True)

        def save_rules():
            mapping.write_text(json.dumps(rules), encoding='utf-8')

        save_rules()
        for jar in rc8_baseline.JARS[:2]:
            self.write(f'para_tranz/output/{jar}.json', b'[{}]')
        with self.assertRaisesRegex(ValueError, 'Missing snapshots.*data/test.json'):
            rc8_baseline.inventory(self.root)
        self.write('para_tranz/output/data/test.json', b'[{}, {}]')
        self.write('para_tranz/output/extra.json', b'[{}]')
        summary, mapped = rc8_baseline.inventory(self.root)
        self.assertEqual(mapped, set(rc8_baseline.JARS[:2]) | {'data/test.csv'})
        self.assertEqual(summary['mapped_files'], {'jar': 2, 'csv': 1})
        self.assertEqual(summary['snapshot_entries']['data/test.json'], 2)
        self.assertEqual(summary['unmapped_snapshots'], ['extra.json'])
        rules.append({'path': 'data/*.csv', 'type': 'csv'})
        save_rules()
        with self.assertRaisesRegex(ValueError, 'Ambiguous mapping.*data/test.csv'):
            rc8_baseline.inventory(self.root)
        rules[-1]['path'] = 'missing/*'
        save_rules()
        with self.assertRaisesRegex(ValueError, 'Empty mapping'):
            rc8_baseline.inventory(self.root)

    def test_compare_data_line_endings_binary_and_inventory(self):
        contents = {
            'data/text.csv': (b'a\r\nb\r\n', b'a\nb\n'),
            'data/binary.bin': (b'\0a\r\n', b'\0a\n'),
            'image.PNG': (b'a\r\n', b'a\n'),
            'localization_license.txt': (b'same', b'same'),
        }
        for name, (left, right) in contents.items():
            self.write(f'left/{name}', left)
            self.write(f'right/{name}', right)
        self.write(f'left/{rc8_baseline.JARS[0]}', b'ignored')
        result = rc8_baseline.compare_data(
            self.root / 'left', self.root / 'right', {'data/text.csv'}
        )
        self.assertEqual(
            result['counts'], {'different': 2, 'line_endings': 1, 'identical': 1}
        )
        self.assertEqual(
            result['files']['data/text.csv'],
            {'source': 'mapped_file', 'comparison': 'line_endings'},
        )
        self.assertEqual(
            result['files']['localization_license.txt']['source'], 'static'
        )
        self.assertEqual(result['files']['image.PNG']['source'], 'unmapped_file')
        self.write('right/extra.txt', b'extra')
        with self.assertRaisesRegex(ValueError, 'inventory mismatch.*extra.txt'):
            rc8_baseline.compare_data(self.root / 'left', self.root / 'right', set())

    def test_extract_rejects_links(self):
        for link_type in (tarfile.SYMTYPE, tarfile.LNKTYPE):

            def archive_git(*args, **kwargs):
                archive = Path(args[args.index('-o') + 1])
                with tarfile.open(archive, 'w') as stream:
                    directory = tarfile.TarInfo('folder/')
                    directory.type = tarfile.DIRTYPE
                    stream.addfile(directory)
                    member = tarfile.TarInfo('folder/link')
                    member.type = link_type
                    member.linkname = '../outside'
                    stream.addfile(member)
                return ''

            with (
                self.subTest(link_type=link_type),
                mock.patch.object(rc8_baseline, 'git', side_effect=archive_git),
                self.assertRaisesRegex(ValueError, 'Unexpected link: folder/link'),
            ):
                rc8_baseline.extract('ref', self.root / 'target', 'folder')
        self.assertFalse((self.root / 'outside').exists())


if __name__ == '__main__':
    unittest.main()

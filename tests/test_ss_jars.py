import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.config import require_sort_key
from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import export_snapshot, import_snapshot
from ss_tool.jars import (
    _check_numbering,
    _run_java,
    build_jars,
    extract_entry,
    validate_jars,
)
from ss_tool.paths import RepoPaths

REPO = Path(__file__).resolve().parents[1]
PATHS = RepoPaths(REPO)


class JarAdapterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='test-jars-')
        cls.root = Path(cls.temp.name)
        cls.snapshot = cls.root / 'snapshot'
        cls.snapshot.mkdir()
        data = PATHS.jar_data
        bindings = data / 'bindings/0.98.5a-RC10/windows/post-display'
        for jar in ('starfarer.api.jar', 'starfarer_obf.jar'):
            manifest = cls.root / f'{jar}.tsv'
            merge_manifest(
                data / 'stable' / f'{jar}.tsv', bindings / f'{jar}.tsv', manifest
            )
            export_snapshot(
                manifest,
                cls.snapshot / f'{jar.removesuffix(".jar")}.json',
                reference_version='0.98.5a-RC10',
                mappings=PATHS.mappings,
            )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_jar_local_names_and_real_display_bindings(self):
        contexts = {
            row['key']: row['context']
            for file in self.snapshot.iterdir()
            for row in json.loads(file.read_text(encoding='utf-8'))
        }
        for key, symbol, original in [
            (
                'starfarer.api.jar#000049',
                'starfarer_api.class_000006#method_000011',
                'com.fs.starfarer.api.campaign.impl.items.BaseSpecialItemPlugin$1.getNoun',
            ),
            (
                'starfarer_obf.jar#000027',
                'starfarer_obf.class_000006#method_000011',
                'com.fs.starfarer.campaign.CampaignClock.getMonthString',
            ),
            (
                'starfarer.api.jar#003099',
                'starfarer_api.class_000275#method_000759',
                'com.fs.starfarer.api.impl.campaign.intel.events.BaseEventIntel$2.createTooltip',
            ),
            (
                'starfarer_obf.jar#000897',
                'starfarer_obf.class_000095#method_000188',
                'com.fs.starfarer.campaign.save.CampaignGameManager.o00000',
            ),
            (
                'starfarer_obf.jar#002422',
                'starfarer_obf.class_000233#method_000411',
                'com.fs.starfarer.codex2.CodexDetailPanel.showDetail',
            ),
            (
                'starfarer_obf.jar#003191',
                'starfarer_obf.hullmodCommonRow#patch_hullmodCommonCreateRow',
                'com.fs.starfarer.coreui.refit.L.createRow',
            ),
        ]:
            order = require_sort_key(contexts[key])
            self.assertTrue(order.startswith('api ' if '.api.jar' in key else 'obf '))
            self.assertEqual(
                contexts[key],
                f'版本：0.98.5a-RC10/v3\n排序键：{order}\n中间名：{symbol}\n原始名：{original}',
            )

    def test_current_control_ids_are_retired_but_display_neighbors_stay_bound(self):
        # 同一窗口内，存档契约、判等和显示文本可能共用相同的英文字面量。
        cases = {
            'starfarer.api.jar': (
                {
                    625,
                    626,
                    627,
                    *range(1018, 1024),
                    1370,
                    1691,
                    1742,
                    3021,
                    3055,
                    3056,
                    3065,
                    3089,
                    3090,
                    3093,
                    3094,
                    *range(4775, 4779),
                    *range(5108, 5114),
                    *range(5855, 5864),
                    5865,
                    5866,
                    5868,
                },
                {857, 4027, 4028, 4030, 4032, 4034, 4036, 5864, 5867, 5869},
            ),
            'starfarer_obf.jar': (
                {
                    1,  # 启动日志
                    5,  # 抗锯齿采样日志
                    126,
                    129,
                    712,
                    1227,
                    1268,
                    1474,
                    1951,
                    2051,
                    2052,
                    2053,
                    *range(2066, 2072),
                    2161,
                    2184,
                    2248,
                    2419,
                    *range(3438, 3443),  # 开发者变体编辑器的性格弹窗
                    3797,  # 开发者变体编辑器入口
                    3865,
                    3866,
                    4450,
                    4574,
                    4635,
                    4671,
                    4716,
                    4934,
                    *range(5044, 5048),
                    *range(5065, 5069),
                },
                {127, 128, 835, 836, 897, 924, *range(2072, 2077), 4740},
            ),
        }
        for jar, (controls, displays) in cases.items():
            with self.subTest(jar=jar):
                book = PATHS.jar_numbering(jar)
                retired = json.loads(book.read_text(encoding='utf-8'))['retired']
                snapshot = self.snapshot / f'{jar.removesuffix(".jar")}.json'
                active = {
                    row['key']
                    for row in json.loads(snapshot.read_text(encoding='utf-8'))
                }
                self.assertLessEqual({f'{n:06}' for n in controls}, set(retired))
                self.assertTrue(active.isdisjoint(f'{jar}#{n:06}' for n in controls))
                self.assertLessEqual({f'{jar}#{n:06}' for n in displays}, active)

    def test_rc10_distinct_display_sites(self):
        rows = {
            key: (owner, method, int(ordinal))
            for jar in ('starfarer.api.jar', 'starfarer_obf.jar')
            for line in (self.root / f'{jar}.tsv')
            .read_text(encoding='utf-8')
            .splitlines()
            for key, owner, method, _, ordinal, _, _ in [line.split('\t')]
        }
        picker = ('shadow/starfarer_obf/class_000343', 'method_000592')
        self.assertEqual(rows['starfarer_obf.jar#003226'], (*picker, 286))
        self.assertEqual(rows['starfarer_obf.jar#005060'], (*picker, 105))
        panel = ('shadow/starfarer_obf/class_000106', '<init>')
        for number, ordinal in [(1148, 595), (5061, 575), (5062, 559), (5063, 570)]:
            self.assertEqual(rows[f'starfarer_obf.jar#{number:06}'], (*panel, ordinal))
        self.assertEqual(
            rows['starfarer_obf.jar#005064'],
            ('shadow/starfarer_obf/class_000368', 'method_000627', 167),
        )
        for number in range(5065, 5069):
            self.assertNotIn(f'starfarer_obf.jar#{number:06}', rows)
        self.assertFalse(
            any(method == 'patch_intelTagDisplay' for _, method, _ in rows.values())
        )
        for owner, method, sites in [
            (95, 'method_000188', [(897, 366), (924, 652), (949, 1091)]),
            (119, 'method_000228', [(1231, 145), (1237, 532)]),
            (132, 'method_000243', [(1269, 102), (1283, 901)]),
            (214, 'method_000373', [(2160, 358), (2165, 418)]),
            (216, 'method_000377', [(2183, 375), (2247, 1627), (2263, 1767)]),
            (233, 'method_000411', [(2422, 1592), (2423, 1601)]),
            (282, '<init>', [(2807, 31)]),
            (282, 'method_000491', [(2808, 373)]),
            (316, 'method_000542', [(2972, 268)]),
            (327, 'method_000559', [(3073, 217), (3086, 365)]),
            (447, 'method_000746', [(3828, 2)]),
            (510, 'method_000843', [(4554, 294), (4568, 1564)]),
            (525, 'method_000863', [(4718, 686), (4743, 2780)]),
            (572, 'method_000942', [(5034, 137), (5036, 200)]),
        ]:
            for number, ordinal in sites:
                self.assertEqual(
                    rows[f'starfarer_obf.jar#{number:06}'],
                    (f'shadow/starfarer_obf/class_{owner:06}', method, ordinal),
                )
        for ordinal in (42, 155):
            self.assertNotIn(
                ('shadow/starfarer_obf/class_000094', '<init>', ordinal), rows.values()
            )
        header = ('shadow/starfarer_obf/class_000525', 'method_000863')
        for number, ordinal in [(4726, 1394), (4729, 1559)]:
            self.assertNotIn(f'starfarer_obf.jar#{number:06}', rows)
            self.assertNotIn((*header, ordinal), rows.values())
        self.assertEqual(
            rows['starfarer.api.jar#000061'],
            ('shadow/starfarer_api/class_000010', 'method_000017', 99),
        )
        self.assertEqual(
            rows['starfarer.api.jar#008199'],
            ('shadow/starfarer_api/class_001075', 'review_site_008199', 40),
        )
        self.assertNotIn('starfarer.api.jar#004976', rows)
        bounty = ('shadow/starfarer_api/class_000220', 'method_000534')
        self.assertNotIn((*bounty, 38), rows.values())
        self.assertEqual(rows['starfarer.api.jar#007477'], (*bounty, 45))
        self.assertEqual(
            rows['starfarer.api.jar#007478'],
            ('shadow/starfarer_api/sdRaoSupportTooltip', 'createRaoSupportTooltip', 56),
        )

    def test_design_size_bindings_preserve_prefix_and_exclude_comparisons(self):
        for jar, method, numbers, ordinals in (
            (
                'starfarer.api.jar',
                'review_site_007494',
                range(7494, 7506),
                [9, 12, 15, 18, 21, 26, 28, 35, 53, 83, 87, 91],
            ),
            (
                'starfarer_obf.jar',
                'review_site_004592',
                [*range(5107, 5116), 4592, 5116, 5117],
                [15, 18, 21, 24, 27, 32, 34, 41, 58, 88, 92, 96],
            ),
        ):
            entries = (
                (self.root / f'{jar}.tsv').read_text(encoding='utf-8').splitlines()
            )
            self.assertEqual(
                {
                    key: int(at)
                    for line in entries
                    for key, _, name, _, at, _, _ in [line.split('\t')]
                    if name == method
                },
                {f'{jar}#{n:06}': at for n, at in zip(numbers, ordinals, strict=True)},
            )

    def test_design_size_waits_for_empty_and_nonempty_drafts(self):
        for jar, group in [
            ('starfarer.api.jar', 'codex-design-size'),
            ('starfarer_obf.jar', 'tooltip-design-size'),
        ]:
            with (
                self.subTest(jar=jar),
                tempfile.TemporaryDirectory(dir=self.root) as tmp,
            ):
                manifest = self.root / f'{jar}.tsv'
                groups = PATHS.jar_review_groups(jar)
                table = groups.read_text(encoding='utf-8').splitlines()
                members = {
                    line.split('\t')[1]
                    for line in table
                    if line.startswith(group + '\t')
                }
                original = self.snapshot / (jar.removesuffix('.jar') + '.json')
                snapshot = json.loads(original.read_bytes())
                rows = [row for row in snapshot if row['key'] in members]
                self.assertEqual(len(rows), 12)
                target, output = Path(tmp) / 'snapshot', Path(tmp) / 'writes'

                def run(review=groups):
                    target.write_text(json.dumps(snapshot), encoding='utf-8')
                    return import_snapshot(
                        manifest, target, output, review_groups=review
                    )

                prefix = next(row for row in rows if row['original'] == 'Design type: ')
                prefix.update(stage=1, translation='设计类型：{')
                self.assertEqual(run(), 0)
                for row in rows:
                    if row is not prefix:
                        row.update(stage=1, translation='译' + row['original'])
                short, long = [row for row in rows if row['original'] == ': ']
                for draft in ('', '：'):
                    short.update(stage=0, translation=draft)
                    self.assertEqual(run(), 0)
                short.update(stage=1, translation='：')
                long.update(translation='：')
                self.assertEqual(run(), 12)
                before = output.read_bytes()
                for value, reason in [
                    ('', '空白'),
                    (' ', '空白'),
                    (':  ', '冒号'),
                    ('%s', '格式参数'),
                ]:
                    short.update(translation=value)
                    with self.assertRaisesRegex(ValueError, reason):
                        run()
                review = Path(tmp) / 'review.tsv'
                review.write_text(
                    '\n'.join(
                        line for line in table if not line.endswith(short['key'])
                    ),
                    encoding='utf-8',
                )
                with self.assertRaisesRegex(ValueError, '完整的设计类型'):
                    run(review)
                self.assertEqual(output.read_bytes(), before)

    def test_story_draft_in_either_jar_defers_only_the_shared_unit(self):
        # Include the older groups that share Misc.STORY with story-* fragments.
        tables = PATHS.jar_data / 'review_groups'
        story = set()
        snapshots = {}
        for path in self.snapshot.iterdir():
            snapshots[path.name] = json.loads(path.read_text(encoding='utf-8'))
            table = tables / f'{path.stem}.jar.tsv'
            for line in table.read_text(encoding='utf-8').splitlines()[1:]:
                group, key = line.split('\t')
                if group.startswith('story-') or group in {
                    'elite-skill-cost',
                    'retrain-cost',
                    'bonus-xp-balance',
                    'max-level-bonus-xp',
                    'recover-one-point',
                    'recovery-bonus-xp',
                    'difficult-recovery-cost',
                }:
                    story.add(key)
        self.assertEqual(len(story), 163)
        self.assertEqual(sum(k.startswith('starfarer.api.jar#') for k in story), 35)
        independent = 'starfarer_obf.jar#004546'
        for pending in ('starfarer.api.jar#006029', 'starfarer_obf.jar#003081', None):
            with (
                self.subTest(pending=pending),
                tempfile.TemporaryDirectory(dir=self.root) as tmp,
            ):
                snap = Path(tmp)
                for name, rows in snapshots.items():
                    for row in rows:
                        if row['key'] in story or row['key'] == independent:
                            row.update(
                                stage=0 if row['key'] == pending else 1,
                                translation='译' + row['original'],
                            )
                    (snap / name).write_text(json.dumps(rows), encoding='utf-8')
                with patch('ss_tool.jars._run_java'):
                    validate_jars(REPO, snap, snap / 'work')
                written = {
                    line.split('\t')[0]
                    for path in (snap / 'work/writes').glob('*.writes.tsv')
                    for line in path.read_text(encoding='utf-8').splitlines()
                }
                self.assertEqual(
                    written, {independent} if pending else story | {independent}
                )

    def test_extract_only_one_missing_mapping_keep_local_draft_and_notes(self):
        snap = self.root / 'extract-snapshot'
        shutil.copytree(self.snapshot, snap)
        path = snap / 'starfarer_obf.json'
        rows = json.loads(path.read_bytes())
        new = rows.pop()
        rows[0]['context'] += '\n人工附注'
        rows[0]['translation'] = '保留草稿'
        path.write_text(json.dumps(rows), encoding='utf-8')
        before = path.read_bytes()

        def run(key):
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                extract_entry(REPO, snap, Path(tmp), key)

        with (
            patch('ss_tool.jars._run_java', side_effect=RuntimeError('验证中断')),
            self.assertRaisesRegex(RuntimeError, '验证中断'),
        ):
            run(new['key'])
        self.assertEqual(before, path.read_bytes())
        with patch('ss_tool.jars._run_java') as java:
            run(new['key'])
            java.assert_called_once()
        result = path.read_bytes()
        self.assertEqual(json.loads(result), rows + [new])
        for key in [new['key'], 'starfarer_obf.jar#999999', '../x.jar#000001']:
            with self.subTest(key=key), self.assertRaises(ValueError):
                run(key)
        self.assertEqual(result, path.read_bytes())
        path.write_text(json.dumps(rows[:-1]), encoding='utf-8')
        with patch('ss_tool.jars._run_java') as java, self.assertRaises(ValueError):
            run(new['key'])
        java.assert_not_called()
        self.assertEqual(json.loads(path.read_bytes()), rows[:-1])

    def test_validate_checks_both_plans(self):
        with patch('ss_tool.jars._run_java') as java:
            validate_jars(REPO, self.snapshot, self.root / 'validate')
            java.assert_called_once()
        self.assertFalse(list((self.root / 'validate').rglob('*.jar')))
        for path in (self.root / 'validate/writes').iterdir():
            self.assertEqual(path.read_text(encoding='utf-8'), '')
        for path in self.snapshot.iterdir():
            rows = json.loads(path.read_text(encoding='utf-8'))
            self.assertTrue(rows)
            self.assertTrue(all(row['translation'] == '' for row in rows))

    def test_numbering_requires_disjoint_complete_jar_local_ids(self):
        manifest = self.root / 'entries.tsv'
        ledger = self.root / 'numbers.json'
        data = dict(nextEntryId='000004', retired=['000001'], reserved=['000002'])
        ledger.write_text(json.dumps(data), encoding='utf-8')
        jar = 'sample.jar'
        for key in (
            'sample.jar#000001',
            'sample.jar#000002',
            'sample.jar#000004',
            'sample.jar#000000',
            'another.jar#000003',
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                manifest.write_text(key + '\t...\n', encoding='utf-8')
                _check_numbering(jar, manifest, ledger)
        manifest.write_text('sample.jar#000003\t...\n', encoding='utf-8')
        _check_numbering(jar, manifest, ledger)
        for bad in (
            {'reserved': []},
            {'retired': ['000002']},
            {'nextEntryId': 4},
            {'reserved': '000002'},
            {'nextEntryId': '000005'},
            {'retired': ['０００００１']},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ledger.write_text(json.dumps(data | bad), encoding='utf-8')
                _check_numbering(jar, manifest, ledger)

    def test_only_explicit_java_warnings_reach_the_console_once(self):
        work = self.root / 'warnings'
        boot = work / 'boot'
        boot.mkdir(parents=True)
        (boot / 'plexus-classworlds-test.jar').touch()
        with (
            patch('ss_tool.jars._cached_maven', return_value=work / 'bin/mvn'),
            patch('ss_tool.jars.shutil.which', return_value='java'),
            patch('ss_tool.jars.subprocess.run') as run,
            patch('sys.stderr', new_callable=io.StringIO) as stderr,
        ):
            run.return_value.returncode = 0
            message = 'starfarer.api.jar#002265：请核对高亮'
            run.return_value.stdout = 'Maven output\n' + f'SS_WARN: {message}\n' * 2
            for main in ('SnapshotPlanCheck', 'BuildMain'):
                _run_java(REPO, work, work, main, [], compile=False)
            self.assertEqual(stderr.getvalue(), f'警告：{message}\n')

    def test_incomplete_snapshot_stops_before_java(self):
        bad = self.root / 'bad'
        bad.mkdir()
        for file in self.snapshot.iterdir():
            (bad / file.name).write_bytes(file.read_bytes())
        path = bad / 'starfarer.api.json'
        rows = json.loads(path.read_text(encoding='utf-8'))
        rows.pop()
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        with patch('ss_tool.jars._run_java') as java:
            with self.assertRaisesRegex(ValueError, 'Jar 快照校验失败'):
                validate_jars(REPO, bad, self.root / 'bad-work')
            java.assert_not_called()

    @unittest.skipUnless(
        os.environ.get('SS_JARS_INTEGRATION') == '1', '完整构建需显式启用'
    )
    def test_real_stock_build(self):
        game_path = os.environ.get('ORIGINAL_GAME_FOLDER')
        if not game_path:
            self.fail('请通过 ORIGINAL_GAME_FOLDER 指定 RC10 原版目录')
        game = Path(game_path)
        output = build_jars(REPO, game, self.snapshot, self.root / 'build')
        self.assertEqual(
            {p.name for p in output.glob('*.jar')},
            {
                'starfarer.api.jar',
                'starfarer_obf.jar',
                'fs.common_obf.jar',
                'fs.sound_obf.jar',
            },
        )


if __name__ == '__main__':
    unittest.main()

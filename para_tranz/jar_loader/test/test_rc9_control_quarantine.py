import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import import_snapshot as current_import_snapshot
from para_tranz.temporary_scripts import rc9_control_quarantine as quarantine
from para_tranz.temporary_scripts.legacy_v3_snapshot import (
    _read_manifest,
    import_snapshot,
)
from para_tranz.temporary_scripts.rc9_control_quarantine import (
    API,
    HOLDS,
    OBF,
    quarantine_rows,
    verify_delta,
)

EXPECTED = {
    'starfarer.api.jar': frozenset(
        {
            'starfarer.api.jar#000575',
            'starfarer.api.jar#000625',
            'starfarer.api.jar#000626',
            'starfarer.api.jar#000627',
            'starfarer.api.jar#001018',
            'starfarer.api.jar#001019',
            'starfarer.api.jar#001020',
            'starfarer.api.jar#001021',
            'starfarer.api.jar#001022',
            'starfarer.api.jar#001023',
            'starfarer.api.jar#001853',
            'starfarer.api.jar#001854',
            'starfarer.api.jar#005855',
            'starfarer.api.jar#005856',
            'starfarer.api.jar#005857',
            'starfarer.api.jar#005858',
            'starfarer.api.jar#005859',
            'starfarer.api.jar#005860',
            'starfarer.api.jar#005861',
            'starfarer.api.jar#005862',
            'starfarer.api.jar#005863',
            'starfarer.api.jar#005864',
            'starfarer.api.jar#005865',
            'starfarer.api.jar#005866',
            'starfarer.api.jar#005867',
            'starfarer.api.jar#005868',
            'starfarer.api.jar#005869',
        }
    ),
    'starfarer_obf.jar': frozenset(
        {
            'starfarer_obf.jar#001951',
            'starfarer_obf.jar#002045',
            'starfarer_obf.jar#002046',
            'starfarer_obf.jar#002047',
            'starfarer_obf.jar#002048',
            'starfarer_obf.jar#002049',
            'starfarer_obf.jar#002050',
            'starfarer_obf.jar#002051',
            'starfarer_obf.jar#002052',
            'starfarer_obf.jar#002053',
            'starfarer_obf.jar#002066',
            'starfarer_obf.jar#002067',
            'starfarer_obf.jar#002068',
            'starfarer_obf.jar#002069',
            'starfarer_obf.jar#002070',
            'starfarer_obf.jar#002071',
            'starfarer_obf.jar#002072',
            'starfarer_obf.jar#002073',
            'starfarer_obf.jar#002074',
            'starfarer_obf.jar#002075',
            'starfarer_obf.jar#002076',
            'starfarer_obf.jar#002077',
            'starfarer_obf.jar#002078',
            'starfarer_obf.jar#002079',
            'starfarer_obf.jar#002080',
            'starfarer_obf.jar#002081',
            'starfarer_obf.jar#002169',
            'starfarer_obf.jar#002170',
            'starfarer_obf.jar#002171',
            'starfarer_obf.jar#002172',
        }
    ),
}


def planets(index: int) -> bytes:
    entries = {
        k: {'name': pair[index], 'isStar': True}
        for k, pair in quarantine.STAR_NAMES.items()
    }
    entries['black_hole'] = {'name': '黑洞'}
    return json.dumps(entries, ensure_ascii=False, indent=2).encode('utf-8')


class ControlQuarantineTest(unittest.TestCase):
    def rows_for(self, jar: str) -> list[dict]:
        rows = [
            {
                'key': key,
                'stage': 1 if index % 2 == 0 else 3,
                'original': 'mission' if jar == API else {'arbitrary': index},
                'translation': f'旧草稿 {index}',
                'extra': [index, {'keep': True}],
            }
            for index, key in enumerate(sorted(EXPECTED[jar]))
        ]
        rows.insert(1, {'key': f'{jar}#999998', 'stage': 0, 'extra': '保留'})
        rows.append({'key': f'{jar}#999999', 'stage': 3, 'extra': [1, 2]})
        if jar == API:
            rows.extend(
                {
                    'key': key,
                    'stage': stage,
                    'original': 'mission',
                    'translation': '任务',
                }
                for key, stage in (
                    ('starfarer.api.jar#001972', 1),
                    ('starfarer.api.jar#005096', 3),
                )
            )
        return rows

    def test_planets_preserve_non_targets_comments_and_newlines(self) -> None:
        for newline in (b'\n', b'\r\n'):

            def formatted(index: int) -> bytes:
                return (b'# star names\n' + planets(index) + b'\n').replace(
                    b'\n', newline
                )

            overlay = formatted(1).replace('黑洞'.encode(), b'untouched')
            expected = formatted(0).replace('黑洞'.encode(), b'untouched')
            self.assertEqual(
                quarantine.quarantine_planets(planets(0), overlay), expected
            )

    def test_planets_reject_drift_and_duplicate_fields(self) -> None:
        stock, translated = planets(0), planets(1)
        for source, overlay in (
            (stock, stock),
            (stock, b'# empty'),
            (stock, b'[]'),
            (stock.replace(b'Neutron Star', b'Unknown'), translated),
            (stock, translated.replace('蓝巨星'.encode(), b'Unknown')),
            (stock, translated.replace(b'star_yellow', b'other')),
            (stock, translated.replace(b'star_yellow', b'star_white')),
            (stock, translated.replace(b'"isStar"', b'"name"', 1)),
            (stock, translated.replace(b'true', b'false', 1)),
            (stock, translated.replace(b'black_hole', b'star_extra')),
            (stock, translated.replace(b'\n', b'\r\n', 1)),
        ):
            with (
                self.subTest(source=source[:80], overlay=overlay[:80]),
                self.assertRaises(ValueError),
            ):
                quarantine.quarantine_planets(source, overlay)

    def test_manifest_groups(self) -> None:
        self.assertEqual((API, OBF), ('starfarer.api.jar', 'starfarer_obf.jar'))
        self.assertEqual(HOLDS, EXPECTED)
        for keys in HOLDS.values():
            self.assertIsInstance(keys, frozenset)

    def test_quarantines_only_targets_without_mutating_input(self) -> None:
        for jar in EXPECTED:
            with self.subTest(jar=jar):
                rows = self.rows_for(jar)
                before = copy.deepcopy(rows)
                expected = copy.deepcopy(rows)
                for row in expected:
                    if row['key'] in EXPECTED[jar]:
                        row['stage'] = 0
                result = quarantine_rows(jar, rows)
                self.assertEqual(result, expected)
                self.assertEqual(rows, before)
                self.assertIsNot(result, rows)

    def test_quarantine_rejects_missing_or_duplicate_keys(self) -> None:
        for jar in EXPECTED:
            rows = self.rows_for(jar)
            target = next(row for row in rows if row['key'] in EXPECTED[jar])
            for broken in (
                [row for row in rows if row['key'] != target['key']],
                rows + [copy.deepcopy(target)],
                rows + [copy.deepcopy(next(row for row in rows if row['stage'] == 0))],
            ):
                with self.subTest(jar=jar, count=len(broken)):
                    before = copy.deepcopy(broken)
                    with self.assertRaises(ValueError):
                        quarantine_rows(jar, broken)
                    self.assertEqual(broken, before)

    def test_quarantine_rejects_invalid_target_stages(self) -> None:
        for jar in EXPECTED:
            for stage in (0, 2, -1, 4, '1', 1.0, True, None):
                with self.subTest(jar=jar, stage=stage, kind=type(stage)):
                    rows = self.rows_for(jar)
                    next(row for row in rows if row['key'] in EXPECTED[jar])[
                        'stage'
                    ] = stage
                    before = copy.deepcopy(rows)
                    with self.assertRaises(ValueError):
                        quarantine_rows(jar, rows)
                    self.assertEqual(rows, before)
            rows = self.rows_for(jar)
            del next(row for row in rows if row['key'] in EXPECTED[jar])['stage']
            with self.subTest(jar=jar, stage='missing'):
                with self.assertRaises(ValueError):
                    quarantine_rows(jar, rows)

    def test_rejects_wrong_jar(self) -> None:
        for jar, other in ((API, OBF), (OBF, API)):
            with self.subTest(jar=jar):
                with self.assertRaises(ValueError):
                    quarantine_rows(jar, self.rows_for(other))
                with self.assertRaises(ValueError):
                    quarantine_rows(jar, self.rows_for(jar) + self.rows_for(other)[:1])
                with self.assertRaises(ValueError):
                    quarantine_rows('unknown.jar', self.rows_for(jar))
                with self.assertRaises(ValueError):
                    verify_delta('unknown.jar', {}, {})
                before = {key: 'value' for key in EXPECTED[jar]}
                before[next(iter(EXPECTED[other]))] = 'foreign'
                with self.assertRaises(ValueError):
                    verify_delta(jar, before, {})

    def test_verify_delta_requires_exact_removal(self) -> None:
        for jar, targets in EXPECTED.items():
            changed = sorted(targets)[0]
            neighbor = f'{jar}#999998'
            kept = {neighbor: 'unchanged'}
            if jar == API:
                kept.update({f'{API}#001972': 'mission', f'{API}#005096': 'mission'})
            before = kept | dict.fromkeys(targets, 'control')
            verify_delta(jar, before, kept)
            incomplete = before.copy()
            del incomplete[changed]
            for old, new in (
                (incomplete, kept),
                (before, kept | {changed: 'control'}),
                (before, incomplete),
                (before, kept | {neighbor: 'changed'}),
                (before, kept | {f'{jar}#999997': 'extra'}),
            ):
                with (
                    self.subTest(jar=jar, keys=len(new)),
                    self.assertRaises(ValueError),
                ):
                    verify_delta(jar, old, new)
            for key in kept:
                dropped = kept.copy()
                del dropped[key]
                with self.subTest(key=key), self.assertRaises(ValueError):
                    verify_delta(jar, before, dropped)


class PrepareJarTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix='quarantine-test-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.v3 = self.root / 'v3'
        self.bindings = self.root / 'bindings'
        self.formal = self.root / 'formal'
        self.tmp = self.root / 'tmp'
        self.candidate = self.root / 'candidate'
        for path in (
            self.v3 / 'stable',
            self.v3 / 'review_groups',
            self.bindings,
            self.formal / 'writes',
            self.tmp / 'restored',
            self.candidate / 'snapshots',
            self.candidate / 'writes',
        ):
            path.mkdir(parents=True)
        self.enterContext(patch.object(quarantine, 'V3', self.v3))
        self.enterContext(patch.object(quarantine, 'BINDINGS', self.bindings))

    def test_build_isolated_failure_and_destination_protection(self) -> None:
        sentinel = self.candidate / 'existing.txt'
        sentinel.write_bytes(b'keep')
        for output in (
            self.candidate,
            self.formal / 'new',
            self.tmp / 'new',
            self.v3 / 'new',
        ):
            with (
                self.subTest(output=output),
                self.assertRaisesRegex(ValueError, 'isolated TEMP'),
            ):
                quarantine.build(self.formal, self.tmp, output, self.v3)
        self.assertEqual(sentinel.read_bytes(), b'keep')
        self.fixture(API)
        self.fixture(OBF)
        for directory, index in ((self.tmp, 0), (self.v3, 1)):
            file = directory / quarantine.PLANETS
            file.parent.mkdir(parents=True)
            file.write_bytes(planets(index))
        before = set(self.root.iterdir())
        with patch.object(
            quarantine, 'compile_builder', side_effect=RuntimeError('compile failed')
        ):
            with self.assertRaisesRegex(RuntimeError, 'compile failed'):
                quarantine.build(self.formal, self.tmp, self.root / 'failed', self.v3)
        self.assertEqual(set(self.root.iterdir()), before)

    def fixture(self, jar: str) -> tuple[list[dict], Path, Path]:
        keys = sorted(EXPECTED[jar]) + [f'{jar}#999998', f'{jar}#999999']
        stable = ['key\towner\tmethod\tdescriptor\toriginal_json\tdraft_json']
        binding = ['key\towner\tmethod\tdescriptor\tordinal\texpected_original_json']
        rows = []
        for index, key in enumerate(keys):
            original = '20%' if key.endswith('#999999') and jar == API else 'mission'
            draft = f'译文 {index}' + (' 20%' if original == '20%' else '')
            fields = [key, 'fixture/Owner', 'method', '()V']
            encoded_original = json.dumps(original, ensure_ascii=False)
            stable.append(
                '\t'.join(
                    fields + [encoded_original, json.dumps(draft, ensure_ascii=False)]
                )
            )
            binding.append('\t'.join(fields + [str(index), encoded_original]))
            rows.append(
                {
                    'key': key,
                    'original': original,
                    'translation': draft,
                    'stage': 0
                    if key.endswith('#999998')
                    else (1 if index % 2 == 0 else 3),
                    'context': '独立测试夹具',
                }
            )
        (self.v3 / 'stable' / f'{jar}.tsv').write_text(
            '\n'.join(stable) + '\n', encoding='utf-8'
        )
        (self.bindings / f'{jar}.tsv').write_text(
            '\n'.join(binding) + '\n', encoding='utf-8'
        )
        (self.v3 / 'review_groups' / f'{jar}.tsv').write_text(
            f'group\tkey\nfixture\t{keys[-1]}\n', encoding='utf-8'
        )
        if jar == API:
            (self.bindings / f'{jar}.literal-percent.tsv').write_text(
                binding[0] + '\n' + binding[-1] + '\n', encoding='utf-8'
            )
        manifest = self.formal / f'{jar}.tsv'
        merge_manifest(
            self.v3 / 'stable' / manifest.name, self.bindings / manifest.name, manifest
        )
        snapshot = self.formal / f'{jar}.guard-pass-preview.json'
        snapshot.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        writes = self.formal / 'writes' / f'{jar}.writes.tsv'
        self.emit(jar, manifest, snapshot, writes)
        held = f'{jar}#999998'
        (self.formal / f'{jar}.held.tsv').write_text(
            f'{held}\t{held}: stage zero\n', encoding='utf-8'
        )
        return rows, manifest, snapshot

    def emit(self, jar: str, manifest: Path, snapshot: Path, writes: Path) -> None:
        import_snapshot(
            manifest,
            snapshot,
            writes,
            review_groups=self.v3 / 'review_groups' / f'{jar}.tsv',
            literal_percent_sites=self.bindings / f'{jar}.literal-percent.tsv'
            if jar == API
            else None,
        )

    def test_prepare_real_import_and_complete_rollback(self) -> None:
        for jar in EXPECTED:
            with self.subTest(jar=jar):
                rows, manifest, _ = self.fixture(jar)
                before = self.formal / 'writes' / f'{jar}.writes.tsv'
                with patch.object(
                    quarantine, 'import_snapshot', wraps=quarantine.import_snapshot
                ) as emit:
                    report = quarantine.prepare_jar(
                        jar, self.formal, self.tmp, self.candidate
                    )
                self.assertEqual(emit.call_count, 3)
                self.assertEqual(report['original_writes'], len(EXPECTED[jar]) + 1)
                self.assertEqual(report['candidate_writes'], 1)
                self.assertEqual(report['previous_holds'], 1)
                self.assertEqual(report['candidate_holds'], len(EXPECTED[jar]) + 1)
                restored = self.tmp / 'restored' / before.name
                self.assertEqual(restored.read_bytes(), before.read_bytes())
                recovered = json.loads(
                    (self.tmp / f'{jar}.restore.json').read_text(encoding='utf-8')
                )
                self.assertEqual(recovered, rows)
                staged = json.loads(
                    (self.candidate / 'snapshots' / f'{jar}.json').read_text(
                        encoding='utf-8'
                    )
                )
                self.assertEqual(staged, quarantine.quarantine_rows(jar, rows))
                current = _read_manifest(self.candidate / 'writes' / before.name)
                self.assertEqual(set(current), {f'{jar}#999999'})
                self.assertEqual(
                    _read_manifest(manifest).keys(), {row['key'] for row in rows}
                )

    def test_current_import_defers_drafts_but_requires_complete_lookup_groups(
        self,
    ) -> None:
        for jar in EXPECTED:
            with self.subTest(jar=jar):
                self.fixture(jar)
                with patch.object(
                    quarantine, 'import_snapshot', current_import_snapshot
                ):
                    # The historical API fixture only includes the producer of 'no'.
                    if jar == API:
                        with self.assertRaisesRegex(
                            ValueError, '缺少判等组 fleet-casualty-zero'
                        ):
                            quarantine.prepare_jar(
                                jar, self.formal, self.tmp, self.candidate
                            )
                    else:
                        report = quarantine.prepare_jar(
                            jar, self.formal, self.tmp, self.candidate
                        )
                        self.assertEqual(report['candidate_writes'], 1)
                        writes = self.candidate / 'writes' / f'{jar}.writes.tsv'
                        self.assertEqual(set(_read_manifest(writes)), {f'{jar}#999999'})

    def test_prepare_rejects_drift(self) -> None:
        for case in ('binding', 'preview', 'draft', 'hold'):
            for jar in EXPECTED:
                with self.subTest(case=case, jar=jar):
                    rows, manifest, snapshot = self.fixture(jar)
                    if case == 'binding':
                        manifest.write_bytes(manifest.read_bytes() + b'\n')
                    elif case in ('preview', 'draft'):
                        rows[0]['translation'] = '漂移译文'
                        snapshot.write_text(
                            json.dumps(rows, ensure_ascii=False), encoding='utf-8'
                        )
                        if case == 'draft':
                            self.emit(
                                jar,
                                manifest,
                                snapshot,
                                self.formal / 'writes' / f'{jar}.writes.tsv',
                            )
                    else:
                        (self.formal / f'{jar}.held.tsv').write_text(
                            '', encoding='utf-8'
                        )
                    with self.assertRaisesRegex(
                        ValueError, f'{case.capitalize()} drift'
                    ):
                        quarantine.prepare_jar(
                            jar, self.formal, self.tmp, self.candidate
                        )

    def test_prepare_rejects_replay_of_all_control_keys(self) -> None:
        for jar in EXPECTED:
            with self.subTest(jar=jar):
                self.fixture(jar)
                with (
                    patch.object(
                        quarantine,
                        'quarantine_rows',
                        side_effect=lambda _jar, rows: copy.deepcopy(rows),
                    ),
                    patch.object(
                        quarantine, 'verify_delta', wraps=verify_delta
                    ) as verify,
                ):
                    with self.assertRaisesRegex(ValueError, 'Unexpected write delta'):
                        quarantine.prepare_jar(
                            jar, self.formal, self.tmp, self.candidate
                        )
                verify.assert_called_once()
                old, new = verify.call_args.args[1:]
                self.assertTrue(EXPECTED[jar] <= old.keys())
                self.assertTrue(EXPECTED[jar] <= new.keys())


if __name__ == '__main__':
    unittest.main()

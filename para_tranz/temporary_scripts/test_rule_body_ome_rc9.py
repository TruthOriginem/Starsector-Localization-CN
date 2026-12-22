import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts import rule_body_ome_rc9 as ome
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class OmeBodiesTest(unittest.TestCase):
    def test_manifest_covers_only_7_active_ome_text_targets(self) -> None:
        witness = ome.read_witness()
        manifest = ome.read_manifest(witness=witness)
        self.assertEqual([a.rule_id for a in manifest.approvals], list(ome.TARGET_IDS))
        self.assertEqual(len(manifest.routes), 22)
        self.assertEqual(witness['bucket_counts'], ome.BUCKETS)
        self.assertEqual(
            sum(witness['variants'][rid]['alt_count'] for rid in ome.TARGET_IDS), 9
        )
        self.assertTrue(
            set(witness['retired_publishers']).isdisjoint(manifest.routes.keys())
        )
        self.assertNotIn('ome_greetingMercPlayerWasJerkReject', set(ome.TARGET_IDS))

    def test_or_variant_newline_and_variable_guards_reject_drift(self) -> None:
        witness = ome.read_witness()
        with ome.MANIFEST.open(encoding='utf-8', newline='') as stream:
            template = list(csv.reader(stream, delimiter='\t'))
        cases = [
            (
                'ome_greetingMerc',
                lambda s: s.split('\nOR\n')[0],
                'OR 备选数量',
            ),
            (
                'ome_greetingMercPlayerWasJerk',
                lambda s: s.replace('$playerName', '玩家'),
                '变量拼写或次数不同',
            ),
            (
                'ome_greetingMerc',
                lambda s: s.replace('$heOrShe', '$HeOrShe'),
                '变量拼写或次数不同',
            ),
            (
                'ome_greetingAdmin',
                lambda s: s.replace('\n\n', '\n', 1),
                '段落或换行数量变化',
            ),
            (
                'ome_hireNoSel',
                lambda s: s + '[highlight]',
                '显示文本含控制标记',
            ),
        ]
        for rid, mutate, msg in cases:
            with self.subTest(rid=rid, msg=msg), tempfile.TemporaryDirectory() as tmp:
                rows = [row.copy() for row in template]
                row = next(r for r in rows if r[1] == rid)
                zh = mutate(json.loads(row[5]))
                row[4] = json.dumps(zh, ensure_ascii=False)
                row[5] = json.dumps(zh, ensure_ascii=False)
                edited = Path(tmp) / 'manifest.tsv'
                with edited.open('w', encoding='utf-8', newline='') as stream:
                    csv.writer(stream, delimiter='\t').writerows(rows)
                with self.assertRaisesRegex(ReviewRequired, msg):
                    ome.read_manifest(edited, witness)

    def test_retired_publishers_and_legacy_text_rejected(self) -> None:
        witness = ome.read_witness()
        manifest = ome.read_manifest(witness=witness)
        base_rows = {
            rid: {
                **row,
                'text': manifest.old_texts.get(rid, ''),
                'notes': '',
            }
            for rid, row in manifest.routes.items()
        }
        ome.check_retired_publishers(base_rows, witness)
        for retired in ('ome_cantHire', 'ome_wontHireMerc'):
            with self.subTest(retired=retired):
                bad = {
                    **base_rows,
                    retired: {
                        'id': retired,
                        'trigger': 'PopulateOptionsHire',
                        'conditions': '',
                        'script': '',
                        'text': '',
                        'options': '0:ome_convEnd:Leave',
                        'notes': '',
                    },
                }
                with self.assertRaisesRegex(ReviewRequired, retired):
                    ome.check_retired_publishers(bad, witness)
        ref_rows = {k: dict(v) for k, v in base_rows.items()}
        ref_rows['ome_greeting']['script'] += '\nFireAll ome_wontHireMerc'
        with self.assertRaisesRegex(ReviewRequired, 'ome_greeting'):
            ome.check_retired_publishers(ref_rows, witness)
        legacy_rows = {k: dict(v) for k, v in base_rows.items()}
        legacy_rows['ome_hireNoSel']['text'] = (
            "I can't hire on any more officers at the moment."
        )
        with self.assertRaisesRegex(ReviewRequired, 'ome_hireNoSel'):
            ome.check_retired_publishers(legacy_rows, witness)

    def test_runtime_bucket_and_closure_probe_builder(self) -> None:
        witness = ome.read_witness()
        manifest = ome.read_manifest(witness=witness)
        stock = {
            rid: {**row, 'text': manifest.old_texts.get(rid, ''), 'notes': ''}
            for rid, row in manifest.routes.items()
        }
        stock |= witness['external_refs']
        stock['gaATGkantasDenHostileOverride1'] = {
            'id': 'gaATGkantasDenHostileOverride1',
            'trigger': 'FireAllIntercept',
            'conditions': '',
            'script': '',
            'text': '',
            'options': '',
            'notes': '',
        }
        for trigger, count in ome.BUCKETS.items():
            present = sum(1 for r in stock.values() if r['trigger'] == trigger)
            for idx in range(count - present):
                sid = f'stub_{trigger}_{idx}'
                stock[sid] = {
                    'id': sid,
                    'trigger': trigger,
                    'conditions': '',
                    'script': '',
                    'text': '',
                    'options': '',
                    'notes': '',
                }
        base = {k: dict(v) for k, v in stock.items()}
        buckets = ome._check_closure_and_buckets(stock, base, manifest.routes, witness)
        self.assertEqual({k: len(v) for k, v in buckets.items()}, ome.BUCKETS)

        bad_ref = {k: dict(v) for k, v in base.items()}
        bad_ref['stub_PickGreeting_0']['script'] = 'FireAll PopulateOptionsHire'
        with self.assertRaisesRegex(ReviewRequired, '未建模'):
            ome._check_closure_and_buckets(stock, bad_ref, manifest.routes, witness)

        bad_cond = {k: dict(v) for k, v in base.items()}
        bad_cond['stub_DialogOptionSelected_0']['conditions'] = '$changed == true'
        with self.assertRaisesRegex(ReviewRequired, '全桶条件或选项结构漂移'):
            ome._check_closure_and_buckets(stock, bad_cond, manifest.routes, witness)

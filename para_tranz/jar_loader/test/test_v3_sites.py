import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.v3_sites import read_evidence, resolve


def encoded(value):
    return base64.b64encode(value.encode('utf-8')).decode('ascii')


def anchor(before=None, uses=None):
    return {
        'kind': 'ldc-context',
        'before': [42] if before is None else before,
        'after': [182],
        'uses': ['182:0:false'] if uses is None else uses,
    }


def site(original='原文', evidence=None):
    return {
        'owner': 'a/Owner',
        'method': 'show',
        'descriptor': '()V',
        'writer': 'ldc-string',
        'expectedOriginal': original,
        'anchor': anchor() if evidence is None else evidence,
    }


def candidate(*sites):
    return {'state': 'candidate', 'sites': list(sites)}


class SiteResolutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def scan(self, rows):
        path = self.root / 'scan.tsv'
        lines = []
        for ordinal, original, evidence in rows:
            lines.append(
                '\t'.join(
                    (
                        'a/Owner',
                        'show',
                        '()V',
                        str(ordinal),
                        encoded(original),
                        encoded(json.dumps(evidence, ensure_ascii=False)),
                    )
                )
            )
        path.write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8')
        return read_evidence(path)

    def baseline(self, entries, jar='one.jar'):
        return {
            'schemaVersion': 1,
            'status': 'provisional_shadow_only',
            'jar': jar,
            'version': '0.98',
            'platform': 'windows',
            'nextEntryId': 10,
            'entries': entries,
        }

    def resolve(self, data, loads, jar='one.jar'):
        path = self.root / (jar + '.sites.json')
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        return resolve(path, loads, jar=jar, version='0.98', platform='windows')

    def test_jar_identity_and_moved_position(self):
        loads = self.scan([(2, '原文', anchor())])
        for jar in ('one.jar', 'two.jar'):
            with self.subTest(jar=jar):
                result = self.resolve(
                    self.baseline({'000001': candidate(site())}, jar), loads, jar
                )
                self.assertEqual(result[jar + '#000001'].status, 'unique')
                self.assertEqual(result[jar + '#000001'].loads[0].ordinal, 2)
        with self.assertRaises(ValueError):
            self.resolve(self.baseline({'000001': candidate(site())}, 'two.jar'), loads)

    def test_ambiguous_shapes_never_use_text_as_tiebreaker(self):
        for originals, status in [
            (('原文', '其他'), 'ambiguous_shape'),
            (('原文', '原文'), 'ambiguous_same_text'),
            (('其他', '不同'), 'ambiguous_shape'),
        ]:
            with self.subTest(originals=originals):
                loads = self.scan(
                    [(1, originals[0], anchor()), (2, originals[1], anchor())]
                )
                result = self.resolve(
                    self.baseline({'000001': candidate(site())}), loads
                )
                self.assertEqual(result['one.jar#000001'].status, status)
                self.assertEqual(result['one.jar#000001'].loads, ())

    def test_missing_changed_and_no_consumer(self):
        for evidence, original, expected in [
            (anchor([99]), '原文', 'missing_anchor'),
            (anchor(), '变更', 'changed_source'),
            (anchor(uses=[]), '原文', 'no_consumer'),
        ]:
            with self.subTest(expected=expected):
                loads = self.scan([(1, original, evidence)])
                requested = site(
                    evidence=evidence if expected == 'no_consumer' else anchor()
                )
                result = self.resolve(
                    self.baseline({'000001': candidate(requested)}), loads
                )
                self.assertEqual(result['one.jar#000001'].status, expected)
                self.assertEqual(result['one.jar#000001'].loads, ())

    def test_states_and_multiple_sites(self):
        second = anchor([43])
        loads = self.scan([(3, '原文', anchor()), (8, '原文', second)])
        entries = {
            '000001': candidate(site(), site(evidence=second)),
            '000002': {'state': 'unresolved'},
            '000003': {'state': 'retain_original'},
            '000004': {'state': 'absent'},
        }
        result = self.resolve(self.baseline(entries), loads)
        self.assertEqual(
            [load.ordinal for load in result['one.jar#000001'].loads], [3, 8]
        )
        self.assertEqual(result['one.jar#000001'].status, 'unique')
        for number, state in [
            ('000002', 'unresolved'),
            ('000003', 'retain_original'),
            ('000004', 'absent'),
        ]:
            self.assertEqual(result['one.jar#' + number].status, state)
            self.assertEqual(result['one.jar#' + number].loads, ())
        loads = self.scan([(3, '原文', anchor()), (8, '漂移', second)])
        failed = self.resolve(self.baseline({'000001': entries['000001']}), loads)[
            'one.jar#000001'
        ]
        self.assertEqual(failed.status, 'changed_source')
        self.assertEqual(failed.loads, ())

    def test_duplicate_claims_and_inconsistent_originals_rejected(self):
        loads = self.scan([(1, '原文', anchor())])
        for entries in [
            {'000001': candidate(site(), site())},
            {'000001': candidate(site()), '000002': candidate(site())},
            {'000001': candidate(site(), site('不同', anchor([43])))},
        ]:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.resolve(self.baseline(entries), loads)

    def test_rejects_injected_fields_states_and_ordinals(self):
        loads = self.scan([(1, '原文', anchor())])
        base = self.baseline({'000001': candidate(site())})
        variants = []
        for target, key, value in [
            ('root', 'extra', 1),
            ('root', 'schemaVersion', True),
            ('root', 'status', 'approved'),
            ('root', 'nextEntryId', True),
            ('entry', 'stage', 2),
            ('entry', 'state', 'approved'),
            ('site', 'ordinal', 1),
            ('site', 'extra', 1),
            ('anchor', 'extra', 1),
            ('anchor', 'before', [True]),
        ]:
            data = copy.deepcopy(base)
            entry = data['entries']['000001']
            targets = {
                'root': data,
                'entry': entry,
                'site': entry['sites'][0],
                'anchor': entry['sites'][0]['anchor'],
            }
            targets[target][key] = value
            variants.append(data)
        for number in ('000000', '000010', '1', '-00001'):
            data = copy.deepcopy(base)
            data['entries'] = {number: candidate(site())}
            variants.append(data)
        for data in variants:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.resolve(data, loads)

    def test_duplicate_json_and_scan_locations_rejected(self):
        loads = self.scan([(1, '原文', anchor())])
        path = self.root / 'one.jar.sites.json'
        raw = json.dumps(
            self.baseline({'000001': candidate(site())}), ensure_ascii=False
        )
        path.write_text(
            raw.replace('"schemaVersion": 1', '"schemaVersion": 1, "schemaVersion": 1'),
            encoding='utf-8',
        )
        with self.assertRaises(ValueError):
            resolve(path, loads, jar='one.jar', version='0.98', platform='windows')
        with self.assertRaises(ValueError):
            self.scan([(1, '原文', anchor()), (1, '不同', anchor([43]))])
        for ordinal in ('01', '-1', '2147483648'):
            with self.subTest(ordinal=ordinal), self.assertRaises(ValueError):
                self.scan([(ordinal, '原文', anchor())])


if __name__ == '__main__':
    unittest.main()

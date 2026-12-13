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

    def scan(self, rows, method='show', descriptor='()V'):
        path = self.root / 'scan.tsv'
        lines = []
        for ordinal, original, evidence in rows:
            lines.append(
                '\t'.join(
                    (
                        'a/Owner',
                        method,
                        descriptor,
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

    def test_flow_refines_only_explicit_candidates(self):
        first = dict(
            anchor(), kind='ldc-flow', flow=['D:182:0:false:()T', 'F:176:0:false:-']
        )
        second = dict(first, flow=['D:182:0:false:()T', 'F:184:0:false:(T[R)V'])
        original = site(evidence=first)
        requested = self.baseline({'000001': candidate(original)})
        loads = self.scan([(43, '原文', second), (99, '原文', first)])
        resolved = self.resolve(requested, loads)['one.jar#000001']
        self.assertEqual(resolved.proof, 'flow')
        self.assertEqual(resolved.loads, (loads[1],))
        self.assertEqual(json.loads(json.dumps(loads[1].candidate())), original)
        old = self.baseline({'000001': candidate(site())})
        self.assertEqual(
            self.resolve(old, loads)['one.jar#000001'].status, 'ambiguous_same_text'
        )
        self.assertEqual(
            self.resolve(requested, loads[:1])['one.jar#000001'].status,
            'missing_anchor',
        )
        changed = self.scan([(99, '改源', first), (43, '原文', second)])
        self.assertEqual(
            self.resolve(requested, changed)['one.jar#000001'].status, 'changed_source'
        )

    @staticmethod
    def vip(slot, pool='pirates:subjects:2'):
        return dict(
            kind='ldc-flow',
            before=[89, 16],
            after=[83],
            uses=['83:2:false'],
            flow=['D:83:2:false:-'],
            vipPool=f'{pool}:{slot}',
        )

    def resolve_rc8(self, data, loads, *, jar='starfarer.api.jar', version='0.98a-RC8'):
        path = self.root / (jar + '.sites.json')
        baseline = dict(data, jar=jar, version=version)
        path.write_text(json.dumps(baseline, ensure_ascii=False), encoding='utf-8')
        return resolve(path, loads, jar=jar, version=version, platform='windows')

    @staticmethod
    def postfix(slot, *, faction=False):
        size = 78 if faction else 22
        before = [187, 89, 183, 58] + [25, 18, 182] * slot + [25]
        after = [182] + [25, 18, 182] * (size - slot - 1) + [25, 182, 192, 176]
        shape = dict(
            kind='ldc-flow',
            before=before[-6:],
            after=after[:6],
            uses=['182:1:false'],
            flow=['D:182:1:false:(R)V'],
        )
        if faction:
            return dict(shape, factionPostfix=f'faction:78:{slot}')
        return dict(shape, basePostfix=f'luddic_path:22:{slot}')

    @staticmethod
    def slipsurge(row, column):
        if row == 'header':
            if column == 'type':
                before, after = [25, 18, 7, 189, 89, 3], [83, 89, 4, 23, 23, 102]
            else:
                before, after = [23, 102, 184, 83, 89, 5], [83, 89, 6, 23, 184, 83]
        elif column == 'type':
            before, after = [89, 4, 25, 83, 89, 5], [83, 89, 6, 178, 83, 89]
        else:
            before = [89, 7, 25, 83, 89, 8]
            tail = {'giant.3': [167, 25, 16], 'all.5': [25, 18, 3]}
            after = [83, 185, 87, *tail.get(row, [25, 16, 189])]
        return dict(
            kind='ldc-flow',
            before=before,
            after=after,
            uses=['83:2:false'],
            flow=['D:83:2:false:-'],
            slipsurgeCell=f'slipsurge:{row}.{column}',
        )

    def test_slipsurge_requires_both_branches_and_the_unmanaged_cell(self):
        desc = '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V'
        rows = [
            'header',
            *(f'giant.{i}' for i in range(4)),
            *(f'all.{i}' for i in range(6)),
        ]
        cells = [
            self.slipsurge(row, col) for row in rows for col in ('type', 'strength')
        ]
        # Even identical values cannot merge rows, columns or the two modes.
        raw = [
            (100 - i, '---' if i == 9 else 'same', cell) for i, cell in enumerate(cells)
        ]
        loads = self.scan(raw, descriptor=desc)
        entries = {
            f'{i:06}': candidate(load.candidate())
            for i, load in enumerate(loads, 1)
            if i != 10
        }
        data = dict(self.baseline(entries), nextEntryId=23)
        results = self.resolve_rc8(data, loads[::-1])
        self.assertEqual([r.loads[0] for r in results.values()], loads[:9] + loads[10:])
        self.assertEqual(sum(r.proof == 'slipsurge' for r in results.values()), 18)
        for options in ({'jar': 'starfarer_obf.jar'}, {'version': '0.98.5a-RC9'}):
            with self.assertRaisesRegex(ValueError, 'RC8 API Jar'):
                self.resolve_rc8(data, loads, **options)
        marker = loads[9].candidate()
        claimed = dict(data, entries=entries | {'000010': candidate(marker)})
        with self.assertRaisesRegex(ValueError, 'Unmanaged slipsurge cell'):
            self.resolve_rc8(claimed, loads)
        del marker['anchor']['slipsurgeCell']
        self.assertEqual(
            self.resolve_rc8(claimed, loads)['starfarer.api.jar#000010'].status,
            'missing_anchor',
        )
        old = dict(cells[2])
        del old['slipsurgeCell']
        for scan in (
            loads[:9] + loads[10:],
            self.scan(
                [*raw[:9], (91, 'changed', cells[9]), *raw[10:]], descriptor=desc
            ),
            self.scan([*raw, (101, '---', cells[9])], descriptor=desc),
            self.scan([*raw, (101, 'unknown', old)], descriptor=desc),
            self.scan([*raw[:3], (97, 'changed', cells[3]), *raw[4:]], descriptor=desc),
        ):
            self.assertFalse(
                any(r.loads for r in self.resolve_rc8(data, scan).values())
            )
        del entries['000001']
        self.assertFalse(any(r.loads for r in self.resolve_rc8(data, loads).values()))

    def test_slipsurge_rejects_malformed_role_consumer_and_method(self):
        cell = self.slipsurge('all.0', 'type')
        for bad in (
            dict(cell, slipsurgeCell='slipsurge:giant.4.type'),
            dict(cell, slipsurgeCell='slipsurge:all.0.strength'),
            dict(cell, slipsurgeCell='slipsurge:header.type'),
            dict(cell, slipsurgeCell='other:all.0.type'),
            dict(cell, after=[83]),
            dict(cell, uses=['83:1:false'], flow=['D:83:1:false:-']),
        ):
            with self.assertRaisesRegex(ValueError, 'slipsurge cell'):
                self.scan([(1, 'x', bad)])
        loads = self.scan([(1, 'x', cell)])
        with self.assertRaisesRegex(ValueError, 'outside tooltip method'):
            self.resolve_rc8(
                self.baseline({'000001': candidate(loads[0].candidate())}), loads
            )

    @staticmethod
    def monthly_cells():
        # Contexts and flows from RC8 Windows API sites 789-808, excluding
        # 794, 801 and 802. Repeated text and shapes remain distinct roles.
        roles = (
            'FLEET',
            'OUTPOSTS',
            'PRODUCTION_WEAPONS',
            'PRODUCTION.cargo',
            'PRODUCTION.ships',
            'STOCKPILING',
            'STOCKPILING.cargo',
            'STOCKPILING.ships',
            'RESTOCKING',
            'RESTOCKING.cargo',
            'RESTOCKING.ships',
            'CREW',
            'MARINES',
            'LAST_MONTH_DEBT',
            'INDUSTRIES',
            'INCENTIVES',
            'EXPORTS',
        )
        cells = []
        for role in roles:
            if role.endswith('.cargo'):
                before = [192, 58, 25, 185, 154, 25]
            elif role.endswith('.ships'):
                before = [185, 87, 25, 185, 154, 25]
            elif role in ('STOCKPILING', 'RESTOCKING'):
                before = [153, 25, 180, 193, 153, 25]
            else:
                before = [178, 25, 180, 182, 153, 25]
            if '.' in role:
                after = [25, 25, 178, 23, 185, 87]
                flow = 'D:185:1:false:(TRRRF)R'
            elif role in ('CREW', 'MARINES'):
                after = [11, 25, 4, 189, 89, 3]
                flow = 'D:185:1:false:(TFR[T)R'
            elif role in ('STOCKPILING', 'RESTOCKING'):
                after = [11, 185, 87, 25, 180, 192]
                flow = 'D:185:1:false:(TF)R'
            else:
                after = [11, 185, 87, 167, 178, 25]
                flow = 'D:185:1:false:(TF)R'
            cells.append(
                dict(
                    kind='ldc-flow',
                    before=before,
                    after=after,
                    uses=['185:1:false'],
                    flow=[flow],
                    monthlyReport='monthly:' + role,
                )
            )
        return cells

    def test_monthly_report_requires_the_complete_unchanged_group(self):
        desc = '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/Object;)V'
        cells = self.monthly_cells()
        # Identical strings ensure matching cannot use text to distinguish roles.
        rows = [(100 - i, '同文', cell) for i, cell in enumerate(cells)]
        loads = self.scan(rows, descriptor=desc)
        self.assertEqual(loads[0].anchor.monthly_report, 'monthly:FLEET')
        self.assertEqual(
            json.loads(json.dumps(loads[0].candidate()['anchor'])), cells[0]
        )
        entries = {
            f'{i:06}': candidate(load.candidate()) for i, load in enumerate(loads, 1)
        }
        data = dict(self.baseline(entries), nextEntryId=18)
        results = self.resolve_rc8(data, loads[::-1])
        self.assertEqual([r.loads[0] for r in results.values()], loads)
        self.assertGreater(sum(r.proof == 'monthly' for r in results.values()), 0)
        for options in ({'jar': 'starfarer_obf.jar'}, {'version': '0.98.5a-RC9'}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.resolve_rc8(data, loads, **options)
        path = self.root / 'starfarer.api.jar.sites.json'
        linux = dict(
            data, jar='starfarer.api.jar', version='0.98a-RC8', platform='linux'
        )
        path.write_text(json.dumps(linux, ensure_ascii=False), encoding='utf-8')
        with self.assertRaises(ValueError):
            resolve(
                path,
                loads,
                jar='starfarer.api.jar',
                version='0.98a-RC8',
                platform='linux',
            )

        unknown = dict(cells[1])
        del unknown['monthlyReport']
        for scan in (
            loads[1:],
            self.scan([*rows[:1], (99, '改源', cells[1]), *rows[2:]], descriptor=desc),
            self.scan([*rows, (101, '同文', cells[1])], descriptor=desc),
            self.scan([*rows, (101, '未知', unknown)], descriptor=desc),
        ):
            with self.subTest(scan=scan):
                self.assertFalse(
                    any(r.loads for r in self.resolve_rc8(data, scan).values())
                )
        partial = dict(
            data, entries={k: v for k, v in entries.items() if k != '000001'}
        )
        self.assertFalse(
            any(r.loads for r in self.resolve_rc8(partial, loads).values())
        )

    def test_monthly_report_rejects_invalid_witnesses_and_methods(self):
        body, title = self.monthly_cells()[0], self.monthly_cells()[3]
        for bad in (
            dict(body, monthlyReport=None),
            dict(body, monthlyReport='monthly:UNKNOWN'),
            dict(body, monthlyReport='other:FLEET'),
            dict(body, monthlyReport='monthly:PRODUCTION.cargo'),
            dict(title, monthlyReport='monthly:FLEET'),
            dict(body, before=[178, 25, 180, 182, 154, 25]),
            dict(title, after=[25, 25, 178, 23, 185]),
            dict(body, uses=['185:2:false'], flow=['D:185:2:false:(TF)R']),
            dict(body, missionStage='FLEET'),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.scan([(1, 'x', bad)])
        loads = self.scan([(1, 'x', body)])
        with self.assertRaises(ValueError):
            self.resolve_rc8(
                self.baseline({'000001': candidate(loads[0].candidate())}), loads
            )

    @staticmethod
    def cost_cells():
        # RC8 Windows API sites 001110-22 and 001124-34, in instruction order.
        groups = (
            'codex.both',
            'codex.cr',
            'codex.fuel',
            'fleet.both',
            'fleet.cr',
            'fleet.fuel',
        )
        parts = ('initial', 'joined', 'body', 'tail', 'deployment')
        before_body = [25, 187, 89, 25, 184, 183]
        before_tail = [89, 25, 184, 183, 18, 182]
        end = [182, 25, 182, 182, 23, 25]
        shapes = (
            (
                [182, 25, 182, 18, 182, 18],
                [184, 183, 18, 182, 25, 182],
                [182, 18, 182, 25, 182, 182],
            ),
            ([182, 18, 182, 25, 182, 182], before_tail, end),
            ([182, 25, 182, 18, 182, 25], [184, 183, 18, 182, 25, 182], end),
            ([182, 18, 182, 25, 182, 182], before_tail, end),
            ([182, 18, 182, 25, 182, 182], before_tail, end),
            (end, None, None),
        )
        initial_flow = [
            'D:184:0:true:(R)T',
            'F:182:0:false:()T',
            'F:183:1:false:(T)V',
            'F:185:1:false:(TFR[T)R',
        ]
        joined_flow = [
            'D:182:1:false:(T)R',
            'F:182:0:false:()T',
            'F:182:0:false:()T',
            'F:183:1:false:(T)V',
            'F:184:0:true:(R)T',
            'F:185:1:false:(TFR[T)R',
        ]
        body_flow = [
            'D:182:1:false:(T)R',
            'F:182:0:false:()T',
            'F:185:1:false:(TFR[T)R',
        ]
        result = []
        for group, name in enumerate(groups):
            body_after, tail_before, tail_after = shapes[group]
            contexts = [
                (
                    [182 if group < 3 else 23, 11, 149, 158, 25, 199],
                    [58, 167, 187, 89, 25, 184],
                    ['184:0:true'],
                    initial_flow,
                ),
                (
                    [167, 187, 89, 25, 184, 183],
                    [182, 182, 58, 25, 187, 89],
                    ['182:1:false'],
                    joined_flow,
                ),
                (before_body, body_after, ['182:1:false'], body_flow),
            ]
            if tail_before is not None and tail_after is not None:
                contexts.append((tail_before, tail_after, ['182:1:false'], body_flow))
            if group == 0:
                contexts.append(
                    ([18, 182, 25, 182, 18, 182], end, ['182:1:false'], body_flow)
                )
            for part, (before, after, uses, flow) in zip(parts, contexts):
                result.append(
                    dict(
                        kind='ldc-flow',
                        before=before[:],
                        after=after[:],
                        uses=uses[:],
                        flow=flow[:],
                        sentencePart=f'cost:{name}.{part}',
                    )
                )
        return result

    def sentence_fixture(self, desc, cells):
        # Matching text and reversed scan order must not disambiguate roles.
        rows = [(100 - i, '同文', cell) for i, cell in enumerate(cells)]
        loads = self.scan(rows, descriptor=desc)
        entries = {
            f'{i:06}': candidate(load.candidate()) for i, load in enumerate(loads, 1)
        }
        data = dict(self.baseline(entries), nextEntryId=len(cells) + 1)
        return desc, cells, rows, loads, data

    def cost_fixture(self):
        desc = '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/String;)V'
        return self.sentence_fixture(desc, self.cost_cells())

    def delivery_fixture(self):
        return self.sentence_fixture('()Ljava/lang/String;', self.delivery_cells())

    def test_cost_requires_complete_declared_group(self):
        fixture = self.cost_fixture()
        self.assertEqual(len(fixture[1]), 24)
        self.check_sentence_group(fixture, 'cost', 18, (0, 1, 2, 23))

    def test_delivery_requires_complete_declared_group(self):
        fixture = self.delivery_fixture()
        self.assertEqual(len(fixture[1]), 19)
        self.check_sentence_group(fixture, 'delivery', 19, (0, 6, 14, 16))

    def check_sentence_group(self, fixture, label, expected, competitors):
        desc, cells, rows, loads, data = fixture
        for load, cell in zip(loads, cells):
            self.assertEqual(load.anchor.sentence_part, cell['sentencePart'])
            self.assertEqual(json.loads(json.dumps(load.candidate()['anchor'])), cell)
        results = self.resolve_rc8(data, loads[::-1])
        self.assertEqual([r.loads[0] for r in results.values()], loads)
        self.assertEqual(sum(r.proof == label for r in results.values()), expected)

        for options in ({'jar': 'starfarer_obf.jar'}, {'version': '0.98.5a-RC9'}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.resolve_rc8(data, loads, **options)
        path = self.root / 'starfarer.api.jar.sites.json'
        linux = dict(
            data, jar='starfarer.api.jar', version='0.98a-RC8', platform='linux'
        )
        path.write_text(json.dumps(linux, ensure_ascii=False), encoding='utf-8')
        with self.assertRaises(ValueError):
            resolve(
                path,
                loads,
                jar='starfarer.api.jar',
                version='0.98a-RC8',
                platform='linux',
            )

        for index in range(len(cells)):
            with self.subTest(missing_scan=index):
                self.assertFalse(
                    any(
                        r.loads
                        for r in self.resolve_rc8(
                            data, loads[:index] + loads[index + 1 :]
                        ).values()
                    )
                )
            partial = dict(
                data,
                entries={
                    k: v for k, v in data['entries'].items() if k != f'{index + 1:06}'
                },
            )
            with self.subTest(missing_declaration=index):
                self.assertFalse(
                    any(r.loads for r in self.resolve_rc8(partial, loads).values())
                )
            changed = self.scan(
                [
                    *rows[:index],
                    (100 - index, '改源', cells[index]),
                    *rows[index + 1 :],
                ],
                descriptor=desc,
            )
            with self.subTest(changed_source=index):
                self.assertFalse(
                    any(r.loads for r in self.resolve_rc8(data, changed).values())
                )

        for index in competitors:
            unknown = dict(cells[index])
            del unknown['sentencePart']
            for text, shape in (
                ('同文', cells[index]),
                ('同文', unknown),
                ('未知', unknown),
            ):
                scan = self.scan([*rows, (101, text, shape)], descriptor=desc)
                with self.subTest(competitor=index, text=text, shape=shape):
                    self.assertFalse(
                        any(r.loads for r in self.resolve_rc8(data, scan).values())
                    )
            old = copy.deepcopy(data)
            del old['entries'][f'{index + 1:06}']['sites'][0]['anchor']['sentencePart']
            with self.subTest(old_candidate=index):
                self.assertFalse(
                    any(r.loads for r in self.resolve_rc8(old, loads).values())
                )

    def test_cost_rejects_invalid_role_context_flow_and_method(self):
        desc, cells, rows, loads, data = self.cost_fixture()
        initial, joined, body, tail = cells[:4]
        bad_cases = (
            dict(initial, sentencePart=None),
            dict(initial, sentencePart='cost:unknown.both.initial'),
            dict(initial, sentencePart='cost:codex.both.unknown'),
            dict(initial, sentencePart='cost:fleet.fuel.tail'),
            dict(initial, sentencePart='cost:codex.cr.deployment'),
            dict(initial, sentencePart='other:codex.both.initial'),
            dict(initial, sentencePart='cost:codex.both.body'),
            dict(body, sentencePart='cost:codex.both.initial'),
            dict(body, before=[25, 187, 89, 25, 184, 182]),
            dict(tail, after=tail['after'][:-1]),
            dict(body, uses=['182:0:false'], flow=['D:182:0:false:(T)R']),
            dict(body, flow=body['flow'][:-1]),
            dict(body, flow=[*body['flow'][:-1], 'F:185:1:true:(TFR[T)R']),
            dict(
                initial,
                uses=['184:0:false'],
                flow=['D:184:0:false:(R)T', *initial['flow'][1:]],
            ),
            dict(joined, flow=joined['flow'][:-1]),
            dict(body, monthlyReport='monthly:FLEET'),
        )
        self.check_bad_sentences(desc, rows, data, bad_cases)

    @staticmethod
    def delivery_cells():
        # RC8 Windows API sites 2301-02, 2306-11, 2316-21, 2328, 2330,
        # 2332, 2335 and 2341. Repeated flow tokens are distinct real edges.
        base = [182, 18, 182, 25, 182, 182]
        urgent = [25, 180, 180, 185, 185, 182]
        destination = [180, 185, 185, 182, 18, 182]
        location = [185, 182, 18, 182, 18, 182]
        risk = [153, 187, 89, 25, 184, 183]
        capacity = [164, 187, 89, 25, 184, 183]
        offer = [18, 182, 25, 182, 184, 182]
        a = [182, 25, 182, 182, 18, 182]
        b = [182, 18, 182, 18, 182, 25]
        c = [182, 18, 182, 25, 180, 180]
        e = [182, 25, 180, 180, 185, 185]
        f = [182, 182, 58, 25, 180, 180]
        g = [182, 182, 58, 167, 25, 180]
        h = [182, 182, 58, 167, 187, 89]
        context = (
            (base, a),
            (base, a),
            (urgent, b),
            (destination, c),
            (location, e),
            (urgent, f),
            (risk, g),
            (risk, h),
            (urgent, b),
            (destination, c),
            (location, e),
            (urgent, f),
            (risk, g),
            (risk, h),
            (capacity, h),
            (capacity, h),
            (offer, a),
            (offer, a),
            (offer, a),
        )
        roles = (
            'owned.exclaims',
            'owned.composure',
            'owned.urgent',
            'owned.destination',
            'owned.location',
            'owned.period',
            'owned.pirates',
            'owned.cells',
            'other.urgent',
            'other.destination',
            'other.location',
            'other.period',
            'other.pirates',
            'other.cells',
            'capacity.fuel.spaceAvailable',
            'capacity.cargo.spaceAvailable',
            'offer.playerOwned.checksPad',
            'offer.escrow.checksPad',
            'offer.noEscrow.checksPad',
        )

        def flow(returns, tostring, constructors, plain, merged):
            return (
                ['D:182:1:false:(T)R']
                + ['F:176:0:true:-'] * returns
                + ['F:182:0:false:()T'] * tostring
                + ['F:183:1:false:(T)V'] * constructors
                + ['F:184:0:false:(R)T'] * plain
                + ['F:184:0:true:(R)T'] * merged
            )

        long = flow(3, 12, 11, 7, 15)
        risk_flow = flow(3, 9, 8, 4, 13)
        capacity_flow = flow(3, 4, 3, 0, 3)
        offer_flow = flow(1, 1, 0, 0, 0)
        flows = (
            [long] * 6
            + [risk_flow] * 2
            + [long] * 4
            + [risk_flow] * 2
            + [capacity_flow] * 2
            + [offer_flow] * 3
        )
        return [
            dict(
                kind='ldc-flow',
                before=before[:],
                after=after[:],
                uses=['182:1:false'],
                flow=edges[:],
                sentencePart='delivery:' + role,
            )
            for role, (before, after), edges in zip(roles, context, flows)
        ]

    def test_delivery_rejects_invalid_role_context_flow_and_method(self):
        desc, cells, rows, loads, data = self.delivery_fixture()
        body, risk, capacity, offer = cells[0], cells[6], cells[14], cells[16]
        bad_cases = (
            dict(body, sentencePart=None),
            dict(body, sentencePart='delivery:owned.unknown'),
            dict(body, sentencePart='other:owned.exclaims'),
            dict(body, sentencePart='delivery:capacity.fuel.spaceAvailable'),
            dict(capacity, sentencePart='delivery:owned.exclaims'),
            dict(body, before=[182, 18, 182, 25, 182, 183]),
            dict(risk, after=risk['after'][:-1]),
            dict(offer, uses=['182:0:false'], flow=['D:182:0:false:(T)R']),
            dict(body, flow=body['flow'][:-1]),
            dict(risk, flow=risk['flow'][:1] + risk['flow'][2:]),
            dict(capacity, flow=[*capacity['flow'][:-1], 'F:184:0:false:(R)T']),
            dict(offer, flow=[offer['flow'][0], 'F:176:0:false:-', offer['flow'][2]]),
            dict(body, monthlyReport='monthly:FLEET'),
        )
        self.check_bad_sentences(desc, rows, data, bad_cases)

    def check_bad_sentences(self, desc, rows, data, bad_cases):
        for bad in bad_cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.scan([(1, 'x', bad)], descriptor=desc)
        other = self.scan(rows, method='other', descriptor=desc)
        self.assertTrue(
            all(
                r.status == 'missing_anchor'
                for r in self.resolve_rc8(data, other).values()
            )
        )
        for options in (
            {'method': '<init>', 'descriptor': desc},
            {'descriptor': '()V'},
        ):
            wrong = self.scan(rows, **options)
            wrong_data = dict(
                data,
                entries={
                    f'{i:06}': candidate(load.candidate())
                    for i, load in enumerate(wrong, 1)
                },
            )
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.resolve_rc8(wrong_data, wrong)

    def test_faction_pool_preserves_both_unmanaged_competitors(self):
        jar = 'starfarer_obf.jar'
        desc = '()Ljava/lang/String;'
        unmanaged = {52: 'Inc', 56: 'MC'}
        rows = [
            (100 - i, unmanaged.get(i, str(i)), self.postfix(i, faction=True))
            for i in range(78)
        ]
        loads = self.scan(rows, descriptor=desc)
        selected = [load for i, load in enumerate(loads) if i not in unmanaged]
        entries = {
            f'{i:06}': candidate(load.candidate()) for i, load in enumerate(selected, 1)
        }
        data = dict(self.baseline(entries), nextEntryId=78)
        results = self.resolve_rc8(data, loads[::-1], jar=jar)
        self.assertEqual([r.loads[0] for r in results.values()], selected)
        self.assertEqual(sum(r.proof == 'faction' for r in results.values()), 72)
        for target in ({}, {'jar': jar, 'version': '0.98.5a-RC9'}):
            with self.assertRaisesRegex(ValueError, 'RC8 obfuscated Jar'):
                self.resolve_rc8(data, loads, **target)
        for i in unmanaged:
            claimed = dict(
                data, entries=entries | {'000077': candidate(loads[i].candidate())}
            )
            with self.assertRaisesRegex(ValueError, 'Unmanaged faction postfix'):
                self.resolve_rc8(claimed, loads, jar=jar)
            ordinal, _, slot = rows[i]
            changed = [*rows[:i], (ordinal, '改源', slot), *rows[i + 1 :]]
            for scan in (
                loads[:i] + loads[i + 1 :],
                self.scan(changed, descriptor=desc),
                self.scan([*rows, (101, '其他', slot)], descriptor=desc),
            ):
                rejected = self.resolve_rc8(data, scan, jar=jar)
                self.assertEqual(
                    {r.status for r in rejected.values()}, {'missing_anchor'}
                )
        # Removing evidence from the middle of the pool must not eliminate a competitor.
        old = dict(rows[52][2])
        del old['factionPostfix']
        extra = self.scan([*rows, (101, '未知', old)], descriptor=desc)
        self.assertFalse(
            any(r.loads for r in self.resolve_rc8(data, extra, jar=jar).values())
        )
        changed = self.scan([(100, '改源', rows[0][2]), *rows[1:]], descriptor=desc)
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, changed, jar=jar).values()],
            ['changed_source'] + ['missing_anchor'] * 75,
        )

    def test_faction_pool_rejects_cross_jar_role_and_wrong_shape(self):
        shape = self.postfix(5, faction=True)
        for invalid in (
            dict(shape, factionPostfix='luddic_path:22:5'),
            dict(self.postfix(5), basePostfix='faction:78:5'),
            dict(shape, factionPostfix='faction:78:78'),
            dict(shape, factionPostfix='faction:78:77'),
            dict(shape, basePostfix='luddic_path:22:5'),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.scan([(1, 'x', invalid)])

    def test_postfix_slots_bind_only_as_one_complete_unchanged_pool(self):
        rows = [
            (100 - i, '同文' if i in (4, 5) else str(i), self.postfix(i))
            for i in range(22)
        ]
        desc = '()Ljava/lang/String;'
        loads = self.scan(rows, descriptor=desc)
        entries = {
            f'{i:06}': candidate(load.candidate()) for i, load in enumerate(loads, 1)
        }
        data = dict(self.baseline(entries), nextEntryId=23)
        found = list(self.resolve_rc8(data, loads[::-1]).values())
        self.assertEqual([r.loads[0] for r in found], loads)
        self.assertEqual(
            [r.proof for r in found],
            ['context'] * 2 + ['postfix'] * 18 + ['context'] * 2,
        )
        for target in ({'version': '0.98.5a-RC9'}, {'jar': 'starfarer_obf.jar'}):
            with self.assertRaisesRegex(ValueError, 'RC8 API Jar'):
                self.resolve_rc8(data, loads, **target)
        changed = self.scan(
            [(100, '改源', self.postfix(0)), *rows[1:]], descriptor=desc
        )
        rejected = list(self.resolve_rc8(data, changed).values())
        self.assertEqual(
            [r.status for r in rejected], ['changed_source'] + ['missing_anchor'] * 21
        )
        partial = dict(
            data, entries={k: v for k, v in entries.items() if k != '000001'}
        )
        old = dict(self.postfix(4))
        del old['basePostfix']
        for baseline, scan in (
            (partial, loads),
            (data, loads[1:]),
            (data, self.scan([*rows, (101, '其他', self.postfix(4))], descriptor=desc)),
            (data, self.scan([*rows, (101, '其他', old)], descriptor=desc)),
        ):
            self.assertFalse(
                any(r.loads for r in self.resolve_rc8(baseline, scan).values())
            )
        legacy = self.baseline(
            {'000001': candidate(dict(site('同文', old), descriptor=desc))}
        )
        self.assertEqual(
            next(iter(self.resolve_rc8(legacy, loads).values())).status,
            'ambiguous_same_text',
        )

    def test_postfix_rejects_wrong_pool_window_consumer_and_method(self):
        shape = self.postfix(5)
        for override in (
            {'basePostfix': None},
            {'basePostfix': 'pirates:22:5'},
            {'basePostfix': 'luddic_path:22:05'},
            {'basePostfix': 'luddic_path:22:22'},
            {'basePostfix': 'luddic_path:22:0'},
            {'basePostfix': 'luddic_path:22:21'},
            {'flow': ['D:182:1:false:(T)V']},
            {'departmentTags': 'social'},
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.scan([(7, 'x', shape | override)])
        data = self.baseline({'000001': candidate(site('x', shape))})
        with self.assertRaisesRegex(ValueError, 'outside string picker'):
            self.resolve_rc8(data, self.scan([(7, 'x', shape)]))

    @staticmethod
    def department(tags='science/social/science/science+weird/industrial'):
        return dict(
            kind='ldc-flow',
            before=[189, 89, 3, 178, 83, 184],
            after=[4, 189, 89, 3, 178, 83],
            uses=['184:0:false'],
            flow=['D:184:0:false:(T[T)V'],
            departmentTags=tags,
        )

    def test_department_tag_window_not_name_or_position(self):
        first = self.department()
        second = self.department('social/social/science/science+weird/science+weird')
        loads = self.scan([(7, '甲', first), (9, '甲', second)], '<clinit>')
        target = loads[0].candidate()
        data = self.baseline({'000001': candidate(target)})

        def match(rows):
            found = self.resolve_rc8(data, self.scan(rows, '<clinit>'))
            return found['starfarer.api.jar#000001']

        moved = match([(9, '甲', second), (17, '甲', first)])
        self.assertEqual((moved.proof, moved.loads[0].ordinal), ('department', 17))
        self.assertEqual(
            match([(9, '甲', second), (17, '乙', first)]).status, 'changed_source'
        )
        self.assertEqual(match([(9, '甲', second)]).status, 'missing_anchor')
        self.assertEqual(
            match([(9, '甲', first), (17, '乙', first)]).status, 'ambiguous_shape'
        )
        old = self.department()
        del old['departmentTags']
        self.assertEqual(
            match([(9, '甲', first), (17, '甲', old)]).status, 'ambiguous_same_text'
        )
        self.assertEqual(match([(17, '甲', old)]).status, 'missing_anchor')
        for target_jar in ({'jar': 'starfarer_obf.jar'}, {'version': '0.98.5a-RC9'}):
            with self.assertRaisesRegex(ValueError, 'RC8 API Jar'):
                self.resolve_rc8(data, loads, **target_jar)
        target['anchor'] = old
        self.assertEqual(
            match([(9, '甲', first), (17, '甲', second)]).status, 'ambiguous_same_text'
        )

    def test_department_rejects_invalid_tags_windows_and_consumers(self):
        shape = self.department()
        for tags in (
            None,
            'social',
            '_/_/social/_/_',
            'social/_/science/social/social',
            'social/social/_/social/social',
            'social/social/science/_/social',
            'social/social/science/extra/social',
            'social/social/science/weird+science/social',
            'social/social/science/science+science/social',
            'social/social/science+weird/social/social',
            '_/_/social/social/science',
        ):
            with (
                self.subTest(tags=tags),
                self.assertRaisesRegex(ValueError, 'department tag witness'),
            ):
                self.scan([(7, 'x', dict(shape, departmentTags=tags))])
        for bad in (
            dict(shape, before=[]),
            dict(shape, after=[4, 189, 89, 4, 178, 83]),
            dict(shape, flow=['D:184:0:false:(T)V']),
            dict(shape, field='field_000001'),
        ):
            with self.assertRaises(ValueError):
                self.scan([(7, 'x', bad)])
        data = self.baseline({'000001': candidate(site(evidence=shape))})
        with self.assertRaisesRegex(ValueError, 'outside class initializer'):
            self.resolve_rc8(data, [])

    @staticmethod
    def sim(field, role):
        pattern = role == 'pattern'
        operand = 1 if pattern else 2
        return dict(
            kind='ldc-flow',
            simText=f'field_{field:06}:{role}',
            before=[187, 89, 184, 18, 185, 185]
            if pattern
            else [89, 184, 18, 185, 185, 18],
            after=[18, 182, 184, 183, 25, 182]
            if pattern
            else [182, 184, 183, 25, 182, 182],
            uses=[f'182:{operand}:false'],
            flow=[f'D:182:{operand}:false:(TT)T'],
        )

    def sim_scan(self, rows):
        return self.scan(
            rows,
            'options',
            '(Lcom/fs/starfarer/api/plugins/SimulatorPlugin$SimCategoryData;)Ljava/util/List;',
        )

    def test_sim_regex_pairs_require_complete_unchanged_operands(self):
        rows = [
            (7, 'x', self.sim(42, 'pattern')),
            (8, 'y', self.sim(42, 'replacement')),
            (12, 'x', self.sim(44, 'pattern')),
            (13, 'y', self.sim(44, 'replacement')),
        ]
        loads = self.sim_scan(rows)
        data = self.baseline(
            {f'{i:06}': candidate(load.candidate()) for i, load in enumerate(loads, 1)}
        )
        moved = self.sim_scan([(n + 20, text, a) for n, text, a in rows])
        found = list(self.resolve_rc8(data, moved).values())
        self.assertEqual([r.proof for r in found], ['sim'] * 4)
        self.assertEqual([r.loads[0] for r in found], moved)
        changed = self.sim_scan([(7, 'z', rows[0][2]), *rows[1:]])
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, changed).values()],
            ['changed_source', 'missing_anchor', 'unique', 'unique'],
        )
        single = self.baseline({'000001': candidate(loads[0].candidate())})
        self.assertEqual(
            self.resolve_rc8(single, loads)['starfarer.api.jar#000001'].status,
            'missing_anchor',
        )
        with self.assertRaisesRegex(ValueError, 'RC8 API Jar'):
            self.resolve_rc8(data, loads, version='0.98.5a-RC9')
        with self.assertRaisesRegex(ValueError, 'outside option builder'):
            self.resolve_rc8(
                self.baseline({'000001': candidate(self.scan(rows)[0].candidate())}),
                loads,
            )

    def test_sim_unknown_competitors_and_legacy_sites(self):
        rows = [
            (7, 'x', self.sim(42, 'pattern')),
            (8, 'y', self.sim(42, 'replacement')),
        ]
        old = self.sim(42, 'pattern')
        del old['simText']
        loads = self.sim_scan([*rows, (9, 'z', old)])
        data = self.baseline(
            {
                '000001': candidate(loads[0].candidate()),
                '000002': candidate(loads[1].candidate()),
            }
        )
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, loads).values()],
            ['ambiguous_shape', 'missing_anchor'],
        )
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, loads[1:]).values()],
            ['missing_anchor'] * 2,
        )
        legacy = self.baseline({'000001': candidate(loads[2].candidate())})
        both = self.sim_scan([*rows, (10, 'z', self.sim(44, 'pattern'))])
        self.assertEqual(
            self.resolve_rc8(legacy, both)['starfarer.api.jar#000001'].status,
            'ambiguous_shape',
        )

    def test_sim_rejects_invalid_field_role_and_flow(self):
        pattern = self.sim(42, 'pattern')
        for value in (
            None,
            'AGGRO_DEFAULT:pattern',
            'field_42:pattern',
            'field_000047:pattern',
            'field_000042:replacement',
            'field_000060:pattern',
            'field_000042:icon',
            'field_000042:regex:pattern',
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, 'simulator text witness'),
            ):
                self.scan([(7, 'x', dict(pattern, simText=value))])
        for shape in (
            dict(pattern, before=[]),
            dict(pattern, flow=['D:182:1:false:(T)T']),
            dict(pattern, field='field_000042'),
        ):
            with self.assertRaises(ValueError):
                self.scan([(7, 'x', shape)])

    def test_vip_addresses_do_not_travel_between_targets(self):
        loads = self.scan([(7, '甲', self.vip(0, 'persean:subjects:1'))], '<clinit>')
        data = self.baseline({'000001': candidate(loads[0].candidate())})
        for target in ({'version': '0.98.5a-RC9'}, {'jar': 'starfarer_obf.jar'}):
            with (
                self.subTest(target=target),
                self.assertRaisesRegex(ValueError, 'RC8 API Jar'),
            ):
                self.resolve_rc8(data, loads, **target)

    def test_vip_slots_are_addresses_not_load_order_or_text(self):
        rows = [
            (7, '甲', self.vip(0)),
            (9, '乙', self.vip(1)),
            (12, '甲', self.vip(0, 'persean:subjects:1')),
        ]
        loads = self.scan(rows, '<clinit>')
        data = self.baseline(
            {f'{i:06}': candidate(load.candidate()) for i, load in enumerate(loads, 1)}
        )
        moved = self.scan([(2, *rows[1][1:]), (6, *rows[0][1:]), rows[2]], '<clinit>')
        found = list(self.resolve_rc8(data, moved).values())
        self.assertEqual([r.loads[0].ordinal for r in found], [6, 2, 12])
        self.assertEqual([r.proof for r in found], ['pool'] * 3)
        changed = self.scan([(7, '乙', self.vip(0)), *rows[1:]], '<clinit>')
        rejected = list(self.resolve_rc8(data, changed).values())
        self.assertEqual(
            [r.status for r in rejected], ['changed_source', 'missing_anchor', 'unique']
        )
        self.assertFalse(rejected[0].loads or rejected[1].loads)
        swapped = self.scan(
            [(7, '乙', self.vip(0)), (9, '甲', self.vip(1)), rows[2]], '<clinit>'
        )
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, swapped).values()],
            ['changed_source', 'changed_source', 'unique'],
        )

    def test_vip_requires_all_slots_and_does_not_prune_unknown_competitors(self):
        rows = [(7, '甲', self.vip(0)), (9, '甲', self.vip(1))]
        loads = self.scan(rows, '<clinit>')
        one, two = (load.candidate() for load in loads)
        data = self.baseline({'000001': candidate(one), '000002': candidate(two)})
        single = self.baseline({'000001': candidate(one)})
        self.assertEqual(
            self.resolve_rc8(single, loads)['starfarer.api.jar#000001'].status,
            'missing_anchor',
        )
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, loads[:1]).values()],
            ['missing_anchor'] * 2,
        )
        duplicate = self.scan(
            [*rows, (15, '乙', dict(self.vip(0), before=[89, 17]))], '<clinit>'
        )
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, duplicate).values()],
            ['missing_anchor'] * 2,
        )
        old = copy.deepcopy(one)
        del old['anchor']['vipPool']
        extra = self.scan([*rows, (15, '乙', old['anchor'])], '<clinit>')
        self.assertEqual(
            [r.status for r in self.resolve_rc8(data, extra).values()],
            ['ambiguous_shape'] * 2,
        )
        legacy = self.baseline({'000001': candidate(old)})
        self.assertEqual(
            self.resolve_rc8(legacy, loads)['starfarer.api.jar#000001'].status,
            'ambiguous_same_text',
        )
        with self.assertRaisesRegex(ValueError, 'individual keys'):
            self.resolve_rc8(self.baseline({'000001': candidate(one, two)}), loads)

    def test_vip_rejects_malformed_addresses_and_non_array_uses(self):
        for bad in (
            self.vip(2),
            self.vip('01'),
            self.vip(0, 'all:events:1'),
            self.vip(0, 'other:subjects:2'),
            self.vip(0, 'pirates:name:2'),
            dict(self.vip(1), before=[89, 3]),
            dict(self.vip(1), after=[87]),
            dict(self.vip(1), uses=['83:1:false'], flow=['D:83:1:false:-']),
            dict(self.vip(1), vipPool=None),
        ):
            with (
                self.subTest(bad=bad),
                self.assertRaisesRegex(ValueError, 'VIP pool witness'),
            ):
                self.scan([(2, '甲', bad)], '<clinit>')
        with self.assertRaisesRegex(ValueError, 'outside class initializer'):
            self.resolve(
                self.baseline({'000001': candidate(site(evidence=self.vip(0)))}), []
            )

    def test_patrol_requires_both_fleet_side_and_target_role(self):
        shape = dict(
            anchor(before=[25, 18, 185, 153, 187, 89], uses=['183:1:false']),
            kind='ldc-flow',
            after=[183, 25, 182, 182, 176, 25],
            flow=['D:183:1:false:(T)V', 'F:176:0:false:-', 'F:182:0:false:()T'],
        )
        roles = [
            dict(shape, patrolAction=f'{side}:{role}')
            for side in ('regular', 'pirate')
            for role in ('objective', 'jumpPoint')
        ]
        key = 'one.jar#000001'
        desired = roles[-1]
        requested = self.baseline({'000001': candidate(site(evidence=desired))})
        old = self.baseline({'000001': candidate(site(evidence=shape))})
        loads = self.scan(
            [(i, '原文', role) for i, role in enumerate(reversed(roles), 1)]
        )
        result = self.resolve(requested, loads)[key]
        self.assertEqual((result.proof, result.loads), ('patrol', (loads[0],)))
        self.assertEqual(
            json.loads(json.dumps(loads[0].candidate())), site(evidence=desired)
        )
        self.assertEqual(self.resolve(old, loads)[key].status, 'ambiguous_same_text')
        for rows, status in (
            ([(1, '原文', roles[0]), (2, '原文', shape)], 'missing_anchor'),
            ([(1, '原文', desired), (2, '其他', shape)], 'ambiguous_shape'),
            ([(1, '原文', desired), (2, '原文', desired)], 'ambiguous_same_text'),
            ([(1, '原文', roles[2]), (2, '改源', desired)], 'changed_source'),
        ):
            rejected = self.resolve(requested, self.scan(rows))[key]
            self.assertEqual((rejected.status, rejected.loads), (status, ()))

    def test_patrol_rejects_control_keys_and_wrong_return_shapes(self):
        plain = dict(
            anchor(uses=['176:0:false']),
            kind='ldc-flow',
            after=[176],
            flow=['D:176:0:false:-'],
            patrolAction='regular:travel',
        )
        self.assertEqual(
            self.scan([(2, '原文', plain)])[0].anchor.patrol_action, 'regular:travel'
        )
        for name in (
            None,
            1,
            'pirate',
            'regular:d',
            'regular:travelTo',
            'pirate:$isPirate',
            'other:travel',
        ):
            with self.assertRaisesRegex(ValueError, 'patrol action witness'):
                self.scan([(2, '原文', dict(plain, patrolAction=name))])
        for bad in (
            dict(plain, after=[182]),
            dict(plain, missionStage='TRAVEL'),
            dict(plain, uses=['182:0:false'], flow=['D:182:0:false:(R)Z']),
            dict(plain, uses=['176:0:true'], flow=['D:176:0:true:-']),
            dict(
                plain,
                patrolAction='pirate:market',
                uses=['183:1:false'],
                flow=['D:183:1:false:(T)V', 'F:176:0:false:-', 'F:182:0:false:()T'],
            ),
        ):
            with self.assertRaises(ValueError):
                self.scan([(2, '原文', bad)])

    def test_mission_stage_only_excludes_proven_other_stages(self):
        shape = dict(
            anchor(uses=['185:1:false']), kind='ldc-flow', flow=['D:185:1:false:(TRF)R']
        )
        first = dict(shape, missionStage='GO_TO_LOCATION')
        other = dict(shape, missionStage='ABYSS_NO_ELEK')
        requested = self.baseline({'000001': candidate(site(evidence=first))})
        old = self.baseline({'000001': candidate(site(evidence=shape))})
        key = 'one.jar#000001'
        loads = self.scan([(5, '原文', other), (91, '原文', first)])
        result = self.resolve(requested, loads)[key]
        self.assertEqual((result.proof, result.loads), ('stage', (loads[1],)))
        self.assertEqual(
            json.loads(json.dumps(loads[1].candidate())), site(evidence=first)
        )
        self.assertEqual(self.resolve(old, loads)[key].status, 'ambiguous_same_text')
        for rows, status in (
            ([(1, '原文', other)], 'missing_anchor'),
            ([(1, '原文', shape)], 'missing_anchor'),
            ([(1, '原文', first), (2, '原文', first)], 'ambiguous_same_text'),
            ([(1, '原文', first), (2, '其他', shape)], 'ambiguous_shape'),
            ([(1, '改源', first), (2, '原文', other)], 'changed_source'),
        ):
            with self.subTest(rows=rows):
                rejected = self.resolve(requested, self.scan(rows))[key]
                self.assertEqual((rejected.status, rejected.loads), (status, ()))

    def test_mission_stage_requires_a_single_display_path(self):
        direct = dict(
            anchor(uses=['185:1:false']),
            kind='ldc-flow',
            flow=['D:185:1:false:(TF)R'],
            missionStage='WAITING',
        )
        builder = dict(
            direct,
            uses=['183:1:false'],
            flow=['D:183:1:false:(T)V', 'F:182:0:false:()T', 'F:184:0:false:(TRRF)V'],
        )
        loaded = self.scan([(6, '原文', builder)])[0]
        self.assertEqual(
            json.loads(json.dumps(loaded.candidate())), site(evidence=builder)
        )
        for name in (None, 1, '', '1', 'go_to_site', 'A-B', 'Ａ'):
            with self.assertRaisesRegex(ValueError, 'mission stage witness'):
                self.scan([(2, '原文', dict(direct, missionStage=name))])
        for extra in (
            {'argument': '$name'},
            {'field': 'field_000001'},
            {'enumName': 'A'},
        ):
            with self.assertRaises(ValueError):
                self.scan([(2, '原文', dict(direct, **extra))])
        for invalid in (
            dict(direct, uses=['185:2:false'], flow=['D:185:2:false:(TRF)R']),
            dict(direct, uses=['185:1:true'], flow=['D:185:1:true:(TF)R']),
            dict(direct, flow=['D:185:1:false:(TF)V']),
            dict(builder, flow=builder['flow'][:2]),
            dict(
                builder,
                flow=[builder['flow'][0], 'F:182:0:true:()T', builder['flow'][2]],
            ),
            dict(builder, flow=[*builder['flow'][:2], 'F:184:1:false:(TRRF)V']),
        ):
            with self.assertRaisesRegex(ValueError, 'mission stage witness'):
                self.scan([(2, '原文', invalid)])

    def test_event_and_mission_stages_do_not_substitute_for_each_other(self):
        shape = dict(
            anchor(uses=['185:1:false']),
            kind='ldc-flow',
            flow=['D:185:1:false:(TFR[T)R'],
        )
        first = dict(shape, eventStage='REVERSE_POLARITY')
        other = dict(shape, eventStage='GENERATE_SLIPSURGE')
        mission = dict(shape, missionStage='REVERSE_POLARITY')
        requested = self.baseline({'000001': candidate(site(evidence=first))})
        key = 'one.jar#000001'
        loads = self.scan([(1, '原文', other), (2, '原文', first)])
        resolved = self.resolve(requested, loads)[key]
        self.assertEqual((resolved.proof, resolved.loads), ('event', (loads[1],)))
        old = self.baseline({'000001': candidate(site(evidence=shape))})
        self.assertEqual(self.resolve(old, loads)[key].status, 'ambiguous_same_text')
        for unknown in (mission, shape):
            missing = self.scan([(1, '原文', unknown)])
            self.assertEqual(
                self.resolve(requested, missing)[key].status, 'missing_anchor'
            )
            tied = self.scan([(1, '原文', unknown), (2, '改源', first)])
            self.assertEqual(
                self.resolve(requested, tied)[key].status, 'ambiguous_shape'
            )
        with self.assertRaises(ValueError):
            self.scan([(1, '原文', dict(first, missionStage='OTHER'))])

    def test_tutorial_stage_keeps_unknown_and_same_stage_competitors(self):
        shape = dict(
            anchor(uses=['185:1:false']),
            kind='ldc-flow',
            flow=['D:185:1:false:(TFR[T)R'],
        )
        first = dict(shape, tutorialStage='GOT_DATA')
        other = dict(shape, tutorialStage='GOT_AI_CORE')
        key = 'one.jar#000001'
        requested = self.baseline({'000001': candidate(site(evidence=first))})
        old = self.baseline({'000001': candidate(site(evidence=shape))})
        loads = self.scan([(2, '原文', other), (19, '原文', first)])
        result = self.resolve(requested, loads)[key]
        self.assertEqual((result.proof, result.loads), ('tutorial', (loads[1],)))
        self.assertEqual(
            json.loads(json.dumps(loads[1].candidate())), site(evidence=first)
        )
        self.assertEqual(self.resolve(old, loads)[key].status, 'ambiguous_same_text')
        for missing in (
            shape,
            dict(shape, missionStage='GOT_DATA'),
            dict(shape, eventStage='GOT_DATA'),
        ):
            self.assertEqual(
                self.resolve(requested, self.scan([(1, '原文', missing)]))[key].status,
                'missing_anchor',
            )
            tied = self.scan([(1, '原文', first), (2, '其他', missing)])
            self.assertEqual(
                self.resolve(requested, tied)[key].status, 'ambiguous_shape'
            )
        for second, status in (
            (first, 'ambiguous_same_text'),
            (other, 'changed_source'),
        ):
            rows = [
                (1, '原文', second),
                (2, '原文' if second == first else '改源', first),
            ]
            self.assertEqual(
                self.resolve(requested, self.scan(rows))[key].status, status
            )

    def test_tutorial_requires_named_stage_and_paragraph_body(self):
        direct = dict(
            anchor(uses=['185:1:false']),
            kind='ldc-flow',
            flow=['D:185:1:false:(TRF)R'],
            tutorialStage='INIT',
        )
        for invalid in (
            dict(direct, tutorialStage=None),
            dict(direct, tutorialStage='1'),
            dict(direct, tutorialStage='go'),
            dict(direct, missionStage='INIT'),
            dict(direct, eventStage='INIT'),
            dict(direct, uses=['184:0:false'], flow=['D:184:0:false:(TRRF)V']),
            dict(direct, uses=['83:2:false'], flow=['D:83:2:false:-']),
        ):
            with self.assertRaises(ValueError):
                self.scan([(1, '原文', invalid)])

    def test_event_argument_requires_a_single_element_array_at_the_call(self):
        value = dict(
            anchor(uses=['83:2:false']),
            kind='ldc-flow',
            before=[25, 25, 4, 189, 89, 3],
            after=[83, 185, 87],
            flow=['D:83:2:false:-'],
            eventStage='REVERSE_POLARITY',
        )
        loaded = self.scan([(1, '原文', value)])[0]
        self.assertEqual(
            json.loads(json.dumps(loaded.candidate())), site(evidence=value)
        )
        for invalid in (
            dict(value, before=[5, 189, 89, 3]),
            dict(value, before=[4, 189, 89, 4]),
            dict(value, after=[83, 89, 185]),
            dict(value, uses=['83:2:true'], flow=['D:83:2:true:-']),
            dict(value, uses=['185:1:false'], flow=['D:185:1:false:(TF)R']),
            dict(value, eventStage='Reverse Polarity'),
            dict(value, eventStage=None),
        ):
            with self.assertRaisesRegex(ValueError, 'event stage witness'):
                self.scan([(2, '原文', invalid)])

    def test_field_requires_the_same_use_and_does_not_break_a_repeated_field_tie(self):
        shape = dict(
            anchor(uses=['183:2:false']),
            kind='ldc-flow',
            flow=['D:183:2:false:(TTTT)V'],
        )
        first = dict(shape, field='field_000042')
        other = dict(shape, field='field_000043')

        def lookup(evidence, rows):
            data = self.baseline({'000001': candidate(site(evidence=evidence))})
            return self.resolve(data, self.scan(rows))['one.jar#000001']

        rows = [(111, '原文', other), (4, '原文', first)]
        self.assertEqual(lookup(shape, rows).status, 'ambiguous_same_text')
        result = lookup(first, rows)
        self.assertEqual((result.proof, result.loads[0].ordinal), ('field', 4))
        self.assertEqual(lookup(first, rows[:1]).status, 'missing_anchor')
        self.assertEqual(lookup(first, [(4, '原文', shape)]).status, 'missing_anchor')
        rows[1] = (4, '改源', first)
        self.assertEqual(lookup(first, rows).status, 'changed_source')
        self.assertEqual(
            lookup(first, rows + [(5, '原文', first)]).status, 'ambiguous_shape'
        )

    def test_field_schema_rejects_invalid_ids_and_non_display_arguments(self):
        store = dict(
            anchor(uses=['179:0:false']),
            kind='ldc-flow',
            flow=['D:179:0:false:T'],
            field='field_000001',
        )
        data = self.baseline({'000001': candidate(site(evidence=store))})
        with self.assertRaisesRegex(ValueError, 'outside class initializer'):
            self.resolve(data, self.scan([(2, '原文', store)]))
        for invalid in (
            None,
            1,
            'field_000000',
            'field_1',
            'AGGRO_DEFAULT',
            'field_１２３４５６',
        ):
            with self.assertRaisesRegex(ValueError, 'field witness'):
                self.scan([(2, '原文', dict(store, field=invalid))])
        for use, shape in (
            ('179:0:true', 'T'),
            ('181:1:false', 'T'),
            ('179:0:false', 'R'),
            ('183:1:false', '(TTTT)V'),
            ('183:4:false', '(TTTT)V'),
            ('183:5:false', '(TTTZTT)V'),
            ('183:3:false', '(TTZT)V'),
        ):
            bad = dict(store, uses=[use], flow=[f'D:{use}:{shape}'])
            with self.assertRaisesRegex(ValueError, 'field witness'):
                self.scan([(2, '原文', bad)])
        with self.assertRaisesRegex(ValueError, 'exactly'):
            self.scan([(2, '原文', dict(store, argument='$token'))])

    def test_enum_identity_ignores_order_and_rejects_missing_proof(self):
        left = dict(
            anchor(uses=['183:3:false']),
            kind='ldc-flow',
            flow=['D:183:3:false:(TIT[R)V'],
            enumName='ORBIT_PASSIVE',
        )
        right = dict(left, enumName='ORBIT_AGGRESSIVE')
        item = dict(site(evidence=left), method='<clinit>')
        request = self.baseline({'000001': candidate(item)})
        for a, b in ((5, 10), (10, 5)):
            loads = self.scan([(a, '原文', left), (b, '原文', right)], '<clinit>')
            match = self.resolve(request, loads)['one.jar#000001']
            self.assertEqual(match.proof, 'enum')
            self.assertEqual(match.loads[0].ordinal, a)
        self.assertEqual(
            self.resolve(request, loads[1:])['one.jar#000001'].status, 'missing_anchor'
        )
        changed = self.scan([(10, '改源', left), (5, '原文', right)], '<clinit>')
        self.assertEqual(
            self.resolve(request, changed)['one.jar#000001'].status, 'changed_source'
        )
        weak = {k: v for k, v in left.items() if k != 'enumName'}
        unproven = self.scan([(10, '原文', weak), (5, '原文', weak)], '<clinit>')
        self.assertEqual(
            self.resolve(request, unproven)['one.jar#000001'].status, 'missing_anchor'
        )
        item = dict(site(evidence=weak), method='<clinit>')
        request = self.baseline({'000001': candidate(item)})
        self.assertEqual(
            self.resolve(request, loads)['one.jar#000001'].status, 'ambiguous_same_text'
        )

    def test_argument_and_predicate_are_independent_required_evidence(self):
        basic = dict(
            anchor(uses=['185:2:false']), kind='ldc-flow', flow=['D:185:2:false:(RR)R']
        )
        keyed = dict(basic, argument='$PlayerSirOrMadam')
        yes, no = dict(keyed, isMale=True), dict(keyed, isMale=False)
        other = dict(no, argument='$playerSirOrMadam')
        loads = self.scan([(48, '原文', yes), (37, '原文', no), (1, '原文', other)])

        def lookup(witness, scan):
            request = self.baseline({'000001': candidate(site(evidence=witness))})
            return self.resolve(request, scan)['one.jar#000001']

        for weak in basic, keyed:
            self.assertEqual(lookup(weak, loads).status, 'ambiguous_same_text')
        self.assertEqual(lookup(other, loads).proof, 'argument')
        self.assertEqual(lookup(no, loads).proof, 'branch')
        self.assertEqual(lookup(no, loads).loads, (loads[1],))
        self.assertEqual(json.loads(json.dumps(loads[1].anchor.render())), no)
        self.assertEqual(lookup(no, loads[::2]).status, 'missing_anchor')
        self.assertEqual(
            lookup(no, self.scan([(37, '原文', keyed)])).status, 'missing_anchor'
        )
        changed = self.scan([(37, '改源', no), (48, '原文', yes)])
        self.assertEqual(lookup(no, changed).status, 'changed_source')
        duplicate = self.scan([(37, '改源', no), (48, '原文', no)])
        self.assertEqual(lookup(no, duplicate).status, 'ambiguous_shape')

    def test_argument_schema_checks_origin_and_branch_type(self):
        token = dict(
            anchor(uses=['185:2:false']), kind='ldc-flow', flow=['D:185:2:false:(TRF)V']
        )
        resource = dict(
            anchor(uses=['183:2:false']),
            kind='ldc-flow',
            flow=['D:183:2:false:(TT)V'],
            argument='deposit:ore',
        )
        sim = dict(
            resource, flow=['D:183:2:false:(TTTZTT)V'], argument='sim:AGGRO_DEFAULT'
        )
        for good in (dict(token, argument='$name', isMale=False), resource, sim):
            self.assertEqual(
                self.scan([(1, '原文', good)])[0].anchor.argument, good['argument']
            )
        for bad in (
            dict(token, isMale=True),
            dict(token, argument='$'),
            dict(token, argument=None),
            dict(token, argument='$name', isMale=0),
            dict(token, argument='$name', isMale=None),
            dict(token, argument='$name', enumName='X'),
            dict(token, argument='deposit:ore'),
            dict(resource, isMale=False),
            dict(resource, argument='deposit:Rare Ore'),
            dict(resource, argument='$name'),
            dict(sim, argument='sim:lower'),
            dict(sim, uses=['183:1:false'], flow=['D:183:1:false:(TTTZTT)V']),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.scan([(1, '原文', bad)])

    def test_bad_flow_evidence_is_rejected(self):
        for flow in (
            [],
            ['D:182:0:false:()Lgame/Secret;'],
            ['D:182:1:false:()T'],
            ['F:182:0:false:()T'],
            ['D:182:0:false:()T', 'F:176:0:false:()V'],
        ):
            with self.subTest(flow=flow), self.assertRaises(ValueError):
                self.scan([(1, '原文', dict(anchor(), kind='ldc-flow', flow=flow))])
        for name, token in (
            ('UPPER', 'D:183:3:false:(TIR)V'),
            ('UPPER', 'D:183:3:false:(TI[T)V'),
            ('not-an-id', 'D:183:3:false:(TIT)V'),
        ):
            with self.subTest(name=name, token=token), self.assertRaises(ValueError):
                self.scan(
                    [
                        (
                            1,
                            '原文',
                            dict(
                                anchor(uses=['183:3:false']),
                                kind='ldc-flow',
                                flow=[token],
                                enumName=name,
                            ),
                        )
                    ]
                )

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

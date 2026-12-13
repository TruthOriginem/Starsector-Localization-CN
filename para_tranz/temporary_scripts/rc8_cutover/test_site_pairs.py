"""The offline RC8 bridge must neither seed from drafts nor publish partial pairs."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.jar_loader import v3_sites
from para_tranz.temporary_scripts.rc8_cutover import site_pairs as sp


class SitePairTest(unittest.TestCase):
    def test_second_scan_failure_leaves_no_partial_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'input'
            source.mkdir()
            output = root / 'output'
            with (
                patch.object(sp, '_bootstrap', return_value={}),
                patch.object(sp, '_rescan', side_effect=ValueError('bad scan')),
                self.assertRaisesRegex(ValueError, 'bad scan'),
            ):
                sp.replay(
                    source,
                    output,
                    str(source),
                    shadow=source,
                    api_report=source / 'a',
                    obf_report=source / 'b',
                )
            self.assertEqual(list(root.iterdir()), [source])
            with self.assertRaisesRegex(ValueError, 'Rescan takes only'):
                sp.replay(source, output, str(source), pairs=source, shadow=source)

    def test_no_partial_snapshot_for_multiple_sites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            anchor = v3_sites.Anchor((), (176,), ('176:0:false',))
            loads = tuple(
                v3_sites.Load(('A', name, '()Ljava/lang/String;'), 0, 'text', anchor)
                for name in ('show', 'other')
            )
            with self.assertRaisesRegex(ValueError, 'single-site bridge'):
                sp._round_trip(
                    root, sp.API, {sp.API + '#000001': v3_sites.Result('unique', loads)}
                )
            self.assertEqual(list(root.iterdir()), [])

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_SITE_PAIRS') == '1',
        'requires sealed RC8 inputs and TargetSiteEvidence',
    )
    def test_offline_pairs_without_legacy_and_with_translated_negative(self):
        shadow, patched, api, obf = (
            Path(os.environ['RC8_' + name])
            for name in ('SHADOW', 'PATCHED', 'API_REPORT', 'OBF_REPORT')
        )
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            output = root / 'first'
            first = sp.replay(
                patched, output, cp, shadow=shadow, api_report=api, obf_report=obf
            )
            pairs = output / 'mappings' / '0.98a-RC8' / 'windows'
            self.assertEqual(
                {p.name for p in pairs.iterdir()},
                {
                    jar + suffix
                    for jar in (sp.API, sp.OBF)
                    for suffix in ('.tiny', '.sites.json')
                },
            )
            with patch.object(sp, '_bootstrap', side_effect=AssertionError):
                again = sp.replay(patched, root / 'again', cp, pairs=pairs)
                negative = sp.replay(
                    shadow / 'result', root / 'negative', cp, pairs=pairs
                )
            self.assertEqual(first, again)
            self.assertFalse(
                first['releaseReady'] or first['writes'] or negative['writes']
            )
            for jar, scanned, unique, shape, same, unused, proofs in (
                (
                    sp.API,
                    13470,
                    6570,
                    553,
                    327,
                    18,
                    dict(
                        context=5936,
                        flow=36,
                        enum=19,
                        argument=18,
                        branch=56,
                        field=92,
                        stage=127,
                        event=12,
                        tutorial=27,
                        patrol=14,
                        pool=42,
                        sim=22,
                        department=31,
                        postfix=66,
                        slipsurge=18,
                        monthly=17,
                        cost=18,
                        delivery=19,
                    ),
                ),
                (
                    sp.OBF,
                    8789,
                    3876,
                    835,
                    295,
                    44,
                    dict(context=3674, flow=17, enum=111, argument=2, faction=72),
                ),
            ):
                positive = first['jars'][jar]
                self.assertEqual(positive['uniqueBy'], proofs)
                self.assertEqual(positive['scanned'], scanned)
                self.assertEqual(positive['stageZeroChecked'], unique)
                self.assertEqual(
                    positive['counts'],
                    dict(
                        unique=unique,
                        ambiguous_shape=shape,
                        ambiguous_same_text=same,
                        no_consumer=unused,
                    ),
                )
                rejected = negative['jars'][jar]
                self.assertEqual(rejected['stageZeroChecked'], 0)
                for key, row in positive['entries'].items():
                    if row['status'] == 'unique':
                        self.assertEqual(
                            rejected['entries'][key]['status'], 'changed_source', key
                        )
            api_entries = first['jars'][sp.API]['entries']
            for n, index, proof in (
                ('000201', 171, 'argument'),
                ('000283', 219, 'field'),
                ('000315', 458, 'field'),
                ('000330', 659, 'field'),
                ('006965', 152, 'field'),
                ('007005', 232, 'field'),
                ('007369', 76, 'field'),
                ('000456', 158, 'branch'),
                ('000466', 209, 'branch'),
                ('005115', 16, 'branch'),
                ('005125', 67, 'branch'),
            ):
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[index], proof=proof),
                )
            for n, index in (('000011', 84), ('000012', 92)):
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[index], proof='enum'),
                )
            sites = sp.read_json(pairs / f'{sp.API}.sites.json')['entries']
            # The original pool slot (:0) was decoupled. Equal translations hide
            # off-by-one errors, so check the actual legacy loads and bridge too.
            old_keys = {
                r['newKey']: r['oldKey']
                for r in sp.read_json(shadow / 'paratranz-v3-keys.provisional.json')
            }
            legacy = {r['oldKey']: r for r in sp.read_json(api)['entries']}
            # Independent RC8 instruction positions and v2 keys from the two
            # real-jar witnesses. Some prefix translations intentionally are empty.
            cost_owner = (
                'com/fs/starfarer/api/impl/campaign/abilities/'
                'ToggleAbilityWithCost.class'
            )
            delivery_owner = (
                'com/fs/starfarer/api/impl/campaign/intel/bar/events/'
                'DeliveryBarEvent.class'
            )
            cost = (
                (1110, 63, 'codex.both.initial', 'C', 1),
                (1111, 71, 'codex.both.joined', ' c', 1),
                (1112, 81, 'codex.both.body', 'onsumes %s light ', 1),
                (
                    1113,
                    85,
                    'codex.both.tail',
                    ' worth of fuel and reduces the combat readiness ',
                    None,
                ),
                (
                    1114,
                    87,
                    'codex.both.deployment',
                    'of all ships by %s of a combat deployment.',
                    1,
                ),
                (1115, 135, 'codex.cr.initial', 'R', 1),
                (1116, 143, 'codex.cr.joined', ' r', 1),
                (1117, 153, 'codex.cr.body', 'educes the combat readiness ', None),
                (
                    1118,
                    155,
                    'codex.cr.tail',
                    'of all ships by %s of a combat deployment.',
                    2,
                ),
                (1119, 203, 'codex.fuel.initial', 'C', 2),
                (1120, 211, 'codex.fuel.joined', ' c', 2),
                (1121, 221, 'codex.fuel.body', 'onsumes %s light ', 2),
                (1122, 225, 'codex.fuel.tail', ' worth of fuel.', None),
                (1124, 278, 'fleet.both.initial', 'C', 3),
                (1125, 286, 'fleet.both.joined', ' c', 3),
                (
                    1126,
                    296,
                    'fleet.both.body',
                    'onsumes %s fuel and reduces the combat readiness',
                    None,
                ),
                (
                    1127,
                    298,
                    'fleet.both.tail',
                    ' of all ships, costing up to %s supplies to recover.',
                    1,
                ),
                (1128, 326, 'fleet.cr.initial', 'R', 2),
                (1129, 334, 'fleet.cr.joined', ' r', 2),
                (1130, 344, 'fleet.cr.body', 'educes the combat readiness', None),
                (
                    1131,
                    346,
                    'fleet.cr.tail',
                    ' of all ships, costing up to %s supplies to recover.',
                    2,
                ),
                (1132, 369, 'fleet.fuel.initial', 'C', 4),
                (1133, 377, 'fleet.fuel.joined', ' c', 4),
                (1134, 387, 'fleet.fuel.body', 'onsumes %s fuel.', None),
            )
            delivery = (
                (
                    2301,
                    25,
                    'owned.exclaims',
                    ' exclaims. Taking a moment to recover ',
                    None,
                ),
                (2302, 30, 'owned.composure', ' composure, ', None),
                (2306, 47, 'owned.urgent', ' that urgently need to be delivered ', 1),
                (2307, 49, 'owned.destination', ' to %s', 1),
                (2308, 51, 'owned.location', ', in the ', 1),
                (2309, 59, 'owned.period', '. ', 1),
                (
                    2310,
                    76,
                    'owned.pirates',
                    (
                        'However, recent pirate activity has been making '
                        'that difficult, '
                        'and the regular trade fleets aren\'t quite up to the task."'
                    ),
                    None,
                ),
                (
                    2311,
                    94,
                    'owned.cells',
                    (
                        'However, recent Pather cell activity has been making '
                        'that difficult, '
                        'and the regular trade fleets aren\'t quite up to the task."'
                    ),
                    None,
                ),
                (2316, 126, 'other.urgent', ' that urgently need to be delivered ', 2),
                (2317, 128, 'other.destination', ' to %s', 2),
                (2318, 130, 'other.location', ', in the ', 2),
                (2319, 138, 'other.period', '. ', 2),
                (
                    2320,
                    155,
                    'other.pirates',
                    (
                        'Recent pirate activity has been making that difficult, '
                        'but you look like someone that could get the job done."'
                    ),
                    None,
                ),
                (
                    2321,
                    173,
                    'other.cells',
                    (
                        'Recent Pather cell activity has been making that difficult, '
                        'but I\'m sure you can handle any trouble."'
                    ),
                    None,
                ),
                (
                    2328,
                    246,
                    'capacity.fuel.spaceAvailable',
                    " Your fleet's fuel tanks can hold an additional %s units of fuel.",
                    None,
                ),
                (
                    2330,
                    273,
                    'capacity.cargo.spaceAvailable',
                    (
                        " Your fleet's holds can accommodate an additional "
                        '%s units of cargo.'
                    ),
                    None,
                ),
                (
                    2332,
                    302,
                    'offer.playerOwned.checksPad',
                    ' double-checks something on ',
                    1,
                ),
                (
                    2335,
                    328,
                    'offer.escrow.checksPad',
                    ' double-checks something on ',
                    2,
                ),
                (
                    2341,
                    357,
                    'offer.noEscrow.checksPad',
                    ' double-checks something on ',
                    3,
                ),
            )
            context_cost = {1112, 1113, 1114, 1121, 1122, 1134}
            for group, owner, method, label in (
                (cost, cost_owner, 'addCostTooltipSection', 'cost'),
                (delivery, delivery_owner, 'getMainText', 'delivery'),
            ):
                for number, index, role, original, occurrence in group:
                    n = f'{number:06}'
                    key = f'{sp.API}#{n}'
                    location = sites[n]['sites'][0]
                    self.assertEqual(
                        location['anchor']['sentencePart'], f'{label}:{role}', key
                    )
                    self.assertEqual(location['expectedOriginal'], original, key)
                    proof = 'context' if number in context_cost else label
                    self.assertEqual(
                        api_entries[key],
                        dict(status='unique', ordinals=[index], proof=proof),
                        key,
                    )
                    old = legacy[old_keys[key]]
                    self.assertEqual(old['class'], owner, key)
                    self.assertEqual(old['original'], original, key)
                    self.assertEqual(old['occurrence'], occurrence, key)
                    self.assertEqual(
                        [
                            (load['method'], load['instruction'])
                            for load in old['loads']
                        ],
                        [(method, index)],
                        key,
                    )
                    prefix = f'{sp.API}:{owner}#"{original}"'
                    self.assertEqual(
                        old_keys[key],
                        prefix if occurrence is None else f'{prefix}:{occurrence}',
                        key,
                    )

            # Decoupled :0 pool entries have no load; later occurrence numbers
            # refer to distinct instructions even where v2 translations are equal.
            for group, ids in (
                (cost, (1110, 1119, 1124, 1132)),
                (cost, (1111, 1120, 1125, 1133)),
                (cost, (1115, 1128)),
                (cost, (1116, 1129)),
                (cost, (1112, 1121)),
                (cost, (1114, 1118)),
                (cost, (1127, 1131)),
                (delivery, (2306, 2316)),
                (delivery, (2307, 2317)),
                (delivery, (2308, 2318)),
                (delivery, (2309, 2319)),
                (delivery, (2332, 2335, 2341)),
            ):
                rows = {row[0]: row for row in group}
                first_key = old_keys[f'{sp.API}#{ids[0]:06}']
                prefix = first_key.rsplit(':', 1)[0]
                self.assertEqual(legacy[prefix + ':0']['loads'], [])
                translations = set()
                for occurrence, number in enumerate(ids, 1):
                    key = f'{sp.API}#{number:06}'
                    self.assertEqual(old_keys[key], f'{prefix}:{occurrence}')
                    self.assertEqual(rows[number][4], occurrence)
                    translations.add(legacy[old_keys[key]]['translation'])
                self.assertEqual(len(translations), 1, prefix)

            for number, index, role in (
                (789, 50, 'FLEET'),
                (790, 61, 'OUTPOSTS'),
                (791, 72, 'PRODUCTION_WEAPONS'),
                (792, 96, 'PRODUCTION.cargo'),
                (793, 125, 'PRODUCTION.ships'),
                (795, 179, 'STOCKPILING'),
                (796, 191, 'STOCKPILING.cargo'),
                (797, 218, 'STOCKPILING.ships'),
                (798, 242, 'RESTOCKING'),
                (799, 254, 'RESTOCKING.cargo'),
                (800, 281, 'RESTOCKING.ships'),
                (803, 359, 'CREW'),
                (804, 379, 'MARINES'),
                (805, 399, 'LAST_MONTH_DEBT'),
                (806, 410, 'INDUSTRIES'),
                (807, 421, 'INCENTIVES'),
                (808, 432, 'EXPORTS'),
            ):
                n = f'{number:06}'
                key = f'{sp.API}#{n}'
                self.assertEqual(
                    sites[n]['sites'][0]['anchor']['monthlyReport'], f'monthly:{role}'
                )
                self.assertEqual(
                    api_entries[key],
                    dict(status='unique', ordinals=[index], proof='monthly'),
                )
                self.assertEqual(
                    [load['instruction'] for load in legacy[old_keys[key]]['loads']],
                    [index],
                )
            for heading, ids in (('Ships', (793, 797, 800)), ('Resources', (796, 799))):
                prefix = old_keys[f'{sp.API}#{ids[0]:06}'].rsplit(':', 1)[0]
                self.assertTrue(prefix.endswith(f'#"{heading}"'))
                self.assertEqual(legacy[prefix + ':0']['loads'], [])
                for occurrence, number in enumerate(ids, 1):
                    self.assertEqual(
                        old_keys[f'{sp.API}#{number:06}'], f'{prefix}:{occurrence}'
                    )
            for n in ('000794', '000801', '000802', '000809'):
                self.assertNotIn('monthlyReport', sites[n]['sites'][0]['anchor'])
            for giant, unrestricted in (
                (993, 1000),
                (994, 1001),
                (995, 1002),
                (996, 1005),
                (997, 1004),
                (998, 1007),
            ):
                prefix = old_keys[f'{sp.API}#{giant:06}'].rsplit(':', 1)[0]
                self.assertEqual(legacy[prefix + ':0']['loads'], [])
                for occurrence, local_id in enumerate((giant, unrestricted), 1):
                    new_key = f'{sp.API}#{local_id:06}'
                    old_key = f'{prefix}:{occurrence}'
                    self.assertEqual(old_keys[new_key], old_key)
                    self.assertEqual(
                        [load['instruction'] for load in legacy[old_key]['loads']],
                        api_entries[new_key]['ordinals'],
                    )
            # The last giant-mode strength is an unmanaged placeholder at ordinal 195.
            number = 991
            for row, left, right in (
                ('header', 61, 72),
                ('giant.0', 96, 108),
                ('giant.1', 125, 137),
                ('giant.2', 154, 166),
                ('giant.3', 183, None),
                ('all.0', 213, 225),
                ('all.1', 242, 254),
                ('all.2', 271, 283),
                ('all.3', 300, 312),
                ('all.4', 329, 341),
                ('all.5', 358, 370),
            ):
                for column, index in (('type', left), ('strength', right)):
                    if index is None:
                        continue
                    n = f'{number:06}'
                    self.assertEqual(
                        sites[n]['sites'][0]['anchor']['slipsurgeCell'],
                        f'slipsurge:{row}.{column}',
                    )
                    proof = 'context' if number in (991, 992, 1011) else 'slipsurge'
                    self.assertEqual(
                        api_entries[f'{sp.API}#{n}'],
                        dict(status='unique', ordinals=[index], proof=proof),
                    )
                    number += 1
            self.assertEqual(number, 1012)
            for n in ('000990', '001012', '001013', '001020', '001021', '001022'):
                self.assertNotIn('slipsurgeCell', sites[n]['sites'][0]['anchor'])
            for faction, first_key, size in (
                ('luddic_path', 2840, 22),
                ('pirates', 2969, 52),
            ):
                for slot in range(size):
                    n = f'{first_key + slot:06}'
                    self.assertEqual(
                        sites[n]['sites'][0]['anchor']['basePostfix'],
                        f'{faction}:{size}:{slot}',
                    )
                    proof = 'postfix' if 2 <= slot < size - 2 else 'context'
                    self.assertEqual(
                        api_entries[f'{sp.API}#{n}'],
                        dict(status='unique', ordinals=[5 + 3 * slot], proof=proof),
                    )
            # Independent transcription of registration tags, not display names.
            tags = dict(
                s='social', i='industrial', m='military', c='science', w='weird'
            )
            registry = (
                's s cw s ic c cwm s is cs s s s i iw icm c s c cw '
                'i icw cw ims s s c cw cw sicwm cw w w c c'
            ).split()
            sets = ['+'.join(sorted(tags[t] for t in row)) for row in registry]
            window = ['_', '_', *sets, '_', '_']
            ordinal = 14
            self.assertEqual(len(registry), 35)
            for offset, row in enumerate(registry):
                number = 4712 + offset
                n = f'{number:06}'
                self.assertEqual(
                    sites[n]['sites'][0]['anchor']['departmentTags'],
                    '/'.join(window[offset : offset + 5]),
                )
                proof = (
                    'context' if number in (4712, 4734, 4741, 4742) else 'department'
                )
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[ordinal], proof=proof),
                )
                ordinal += 4 + 4 * len(row)
            for field, roles, locations in (
                (42, ('description',), ((282, 205),)),
                (63, ('description',), ((342, 766),)),
                (42, ('pattern', 'replacement'), ((279, 184), (280, 185))),
                (43, ('pattern', 'replacement'), ((284, 226), (285, 227))),
                (44, ('pattern', 'replacement'), ((287, 250), (288, 251))),
                (45, ('pattern', 'replacement'), ((290, 274), (291, 275))),
                (46, ('pattern', 'replacement'), ((293, 298), (294, 299))),
                (60, ('description', 'punctuation'), ((333, 683), (334, 687))),
                (61, ('description', 'punctuation'), ((336, 712), (337, 716))),
                (62, ('description', 'punctuation'), ((339, 737), (340, 741))),
                (78, ('title', 'description'), ((344, 795), (345, 798))),
                (79, ('title', 'description'), ((358, 884), (359, 887))),
            ):
                for role, (number, ordinal) in zip(roles, locations, strict=True):
                    n = f'{number:06}'
                    self.assertEqual(
                        sites[n]['sites'][0]['anchor']['simText'],
                        f'field_{field:06}:{role}',
                    )
                    self.assertEqual(
                        api_entries[f'{sp.API}#{n}'],
                        dict(status='unique', ordinals=[ordinal], proof='sim'),
                    )
            for faction, first_key, sizes, starts in (
                ('all', 4635, (6, 7), (67, 95)),
                ('luddic_church', 4648, (4, 12), (136, 156)),
                ('hegemony', 4664, (1, 7), (217, 225)),
                ('tritachyon', 4672, (1, 5), (266, 274)),
                ('persean', 4678, (1, 7), (307, 315)),
                ('pirates', 4686, (2, 6), (356, 368)),
            ):
                for field, size, start in zip(
                    ('subjects', 'events'), sizes, starts, strict=True
                ):
                    for slot in range(size):
                        n = f'{first_key + slot:06}'
                        self.assertEqual(
                            sites[n]['sites'][0]['anchor']['vipPool'],
                            f'{faction}:{field}:{size}:{slot}',
                        )
                        self.assertEqual(
                            api_entries[f'{sp.API}#{n}']['ordinals'], [start + 4 * slot]
                        )
                    first_key += size
            for side, first_key, ordinals in (
                ('pirate', 1835, (47, 63, 73, 87, 99, 110, 116, 129, 139)),
                ('regular', 1844, (145, 161, 171, 185, 197, 208, 214, 227, 237)),
            ):
                roles = (
                    'prepare',
                    'travelTo',
                    'travel',
                    'objective',
                    'jumpPoint',
                    'market',
                    'patrol',
                    'returnTo',
                    'standDown',
                )
                for num, (role, index) in enumerate(
                    zip(roles, ordinals, strict=True), first_key
                ):
                    n = f'{num:06}'
                    self.assertEqual(
                        sites[n]['sites'][0]['anchor']['patrolAction'], f'{side}:{role}'
                    )
                    proof = 'context' if role in ('prepare', 'standDown') else 'patrol'
                    self.assertEqual(
                        api_entries[f'{sp.API}#{n}'],
                        dict(status='unique', ordinals=[index], proof=proof),
                    )
            for stage, locations in (
                ('INIT', [(6834, 38), (6859, 31)]),
                ('GOT_DATA', [(6838, 80), (6839, 85), (6867, 80), (6868, 85)]),
                ('GO_GET_AI_CORE', [(6840, 94), (6869, 93), (6874, 120)]),
                ('GOT_AI_CORE', [(6841, 103), (6842, 108), (6875, 128), (6876, 133)]),
                ('GO_RECOVER_SHIPS', [(6877, 141), (6878, 146)]),
                (
                    'RECOVERED_SHIPS',
                    [(6844, 133), (6845, 138), (6879, 154), (6880, 159)],
                ),
                ('GO_STABILIZE', [(6846, 147), (6881, 167)]),
                ('STABILIZED', [(6847, 154), (6883, 178), (6884, 183)]),
                ('DELIVER_REPORT', [(6848, 163), (6849, 168)]),
                ('DONE', [(6889, 216)]),
            ):
                for number, index in locations:
                    n = f'{number:06}'
                    self.assertEqual(
                        sites[n]['sites'][0]['anchor']['tutorialStage'], stage
                    )
                    self.assertEqual(
                        api_entries[f'{sp.API}#{n}'],
                        dict(status='unique', ordinals=[index], proof='tutorial'),
                    )
            # Go Dark and Emergency Burn are highlight arguments, not paragraph bodies.
            for n in ('006865', '006866', '006872'):
                self.assertNotIn('tutorialStage', sites[n]['sites'][0]['anchor'])
            for stage, locations in (
                ('SLIPSTREAM_NAVIGATION', [(3518, 36), (3528, 74)]),
                ('HYPERFIELD_OPTIMIZATION', [(3519, 65), (3533, 134)]),
                (
                    'REVERSE_POLARITY',
                    [(3520, 88), (3521, 96), (3529, 102), (3530, 109)],
                ),
                (
                    'GENERATE_SLIPSURGE',
                    [(3522, 105), (3523, 113), (3531, 118), (3532, 125)],
                ),
            ):
                for number, index in locations:
                    number_key = f'{number:06}'
                    self.assertEqual(
                        sites[number_key]['sites'][0]['anchor']['eventStage'], stage
                    )
                    self.assertEqual(
                        api_entries[f'{sp.API}#{number_key}'],
                        dict(status='unique', ordinals=[index], proof='event'),
                    )
            # A multi-element highlight array is deliberately outside this proof.
            self.assertNotIn('eventStage', sites['003527']['sites'][0]['anchor'])
            for n, index, stage in (
                ('004328', 17, 'WAITING'),
                ('004333', 90, 'PAYING'),
                ('004546', 15, 'TALK_TO_YARIBAY'),
                ('004549', 44, 'TALK_TO_HEGEMON'),
                ('004787', 101, 'GO_TO_LOCATION'),
                ('004788', 111, 'ARRAY_THEN_ABYSS'),
                ('004789', 121, 'ABYSS_NO_ELEK'),
                ('004807', 91, 'ARRAY_THEN_ABYSS'),
                ('004808', 103, 'ABYSS_NO_ELEK'),
            ):
                self.assertEqual(sites[n]['sites'][0]['anchor']['missionStage'], stage)
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[index], proof='stage'),
                )
            # Shared Yaribay body and nested gathering conditions lack stage proof.
            for n in ('004568', '005171', '005172'):
                self.assertNotIn('missionStage', sites[n]['sites'][0]['anchor'])
            for n in ('004810', '005171', '005172'):
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}']['status'], 'ambiguous_shape'
                )
            for n in ('004806', '004813', '004811', '004815', '004812', '004816'):
                expected = (
                    'GO_TO_LOCATION' if n in ('004806', '004813') else 'RETURN_TO_ELEK'
                )
                self.assertEqual(
                    sites[n]['sites'][0]['anchor']['missionStage'], expected
                )
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}']['status'], 'ambiguous_same_text'
                )
            # Both AGGRO_DEFAULT options already differ by context.
            for n in ('000278', '000281'):
                self.assertEqual(
                    sites[n]['sites'][0]['anchor']['field'], 'field_000042'
                )
                self.assertEqual(api_entries[f'{sp.API}#{n}']['proof'], 'context')
            # OFFICERS_NONE and AI_CORES_NONE both hold "none" but are different fields.
            self.assertNotEqual(
                sites['000313']['sites'][0]['anchor']['field'],
                sites['000320']['sites'][0]['anchor']['field'],
            )
            self.assertEqual(api_entries[sp.API + '#006958']['ordinals'], [5])
            obf_entries = first['jars'][sp.OBF]['entries']
            obf_sites = sp.read_json(pairs / f'{sp.OBF}.sites.json')['entries']
            managed = [slot for slot in range(78) if slot not in (52, 56)]
            for number, slot in enumerate(managed, 1967):
                n = f'{number:06}'
                location = obf_sites[n]['sites'][0]
                self.assertEqual(
                    location['anchor']['factionPostfix'], f'faction:78:{slot}'
                )
                self.assertNotIn(location['expectedOriginal'], ('Inc', 'MC'))
                proof = 'faction' if 2 <= slot < 76 else 'context'
                self.assertEqual(
                    obf_entries[f'{sp.OBF}#{n}'],
                    dict(status='unique', ordinals=[5 + 3 * slot], proof=proof),
                )
            self.assertEqual(
                obf_entries[sp.OBF + '#003881'],
                dict(status='unique', ordinals=[202], proof='enum'),
            )
            for n, index in ((6, 8), (7, 13), (8, 24), (4217, 60), (4887, 340)):
                self.assertEqual(obf_entries[f'{sp.OBF}#{n:06}']['ordinals'], [index])

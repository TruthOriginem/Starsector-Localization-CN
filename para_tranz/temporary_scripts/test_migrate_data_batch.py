import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from para_tranz.temporary_scripts import rule_data_guards
from para_tranz.temporary_scripts.design_type_aliases import SETTINGS
from para_tranz.temporary_scripts.migrate_data_batch import (
    MANTICORE,
    RULES,
    Candidate,
    ReviewRequired,
    bornanew_body_witness,
    cargo_body_witnesses,
    fire_all_route_witnesses,
    materialize,
    verify_rule_batch_delta,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    BORNANEW_BODY_ROUTES,
    BORNANEW_TRIGGER,
    CARGO_BODY_RULES,
    CARGO_SHUTTLE_TRIGGER,
    FIRE_ALL_INTERCEPT,
    FIRE_ALL_LEAVES,
    RuleDispatchAudit,
    body_command_family,
    cargo_special_items_match,
    check_options,
    check_rule_text,
    check_script_display,
    guard_rule,
    repair_person_token_case,
    script_witnesses,
)
from para_tranz.utils.mapping import CsvMapItem, JavaMapItem, JsonMapItem, TxtMapItem


class FireAllBatchTest(unittest.TestCase):
    @staticmethod
    def _rows():
        def row(ident, trigger, conditions='', script='', text='', options=''):
            return dict(
                id=ident,
                trigger=trigger,
                conditions=conditions,
                script=script,
                text=text,
                options=options,
            )

        items = [
            row('LKEbornanewVisitOption', 'PopulateOptions', '$market.id == mazalot'),
            row(
                'LKEbornanewShuttle5',
                'DialogOptionSelected',
                script='BeginConversation bornanew\nFireAll LKEjethroOptions',
            ),
            row(
                'LKEjethroIntroA',
                'DialogOptionSelected',
                '$option == lke_jethroIntro',
                'FireAll LKEjethroOptions',
                'Hello',
            ),
            row(
                'outside', 'OtherRoot', script='FireAll LKEjethroOptions', text='Hello'
            ),
            row(
                'aiCores_turnInOptionSelPerseanKazeron',
                'DialogOptionSelected',
                '$market.id == kazeron',
                'FireAll PopulateCoresTurnInOptions',
                'Hello',
            ),
            row(
                'gaATGscavScanDialog',
                'OpenCommLink',
                '$entity.gaATG_scavScanFleet',
                '$menuState = fleetConvMain 0\nFireAll GAATGscavScanHub',
                'Hello',
            ),
            row(
                'gaATGkantasDenHostileOverride1',
                FIRE_ALL_INTERCEPT,
                '$fireAllTrigger == PopulateOptions\n$menuState == main\n'
                '$market.id == kantas_den\nCall $global.gaATG_ref updateData\n'
                '$gaATG_stage == GO_TO_MAGEC_GATE score:1000',
                'ClearText',
                options='defaultLeave:Leave',
            ),
        ]
        items.extend(
            row(f'{trigger}{i}', trigger, options=f'opt{i}:Continue')
            for trigger, count in FIRE_ALL_LEAVES.items()
            for i in range(count)
        )
        return {item['id']: item for item in items}

    @staticmethod
    def _pin(rows):
        # Pin the synthetic dispatch metadata only in tests; production needs stock RC9.
        return patch.object(
            rule_data_guards,
            '_RC9_STOCK_RULE_LAYOUT',
            rule_data_guards._rule_layout_digest(rows),
        )

    def test_fire_all_only_accepts_reviewed_root_bodies_and_keeps_bytes(self):
        stock = self._rows()
        roots = {
            'LKEjethroIntroA',
            'gaATGscavScanDialog',
            'aiCores_turnInOptionSelPerseanKazeron',
        }
        keys = {f'rules.csv#{ident}$text' for ident in roots}
        item = CsvMapItem('csv', RULES, 'id', ['text'])

        def write(table):
            with io.StringIO(newline='') as output:
                writer = csv.DictWriter(
                    output, fieldnames=list(next(iter(table.values())))
                )
                writer.writeheader()
                writer.writerows(table.values())
                return output.getvalue()

        archived = {
            ident: dict(row, text='你好') if row['text'] else row.copy()
            for ident, row in stock.items()
        }
        plan = [
            Candidate(
                'csv',
                RULES,
                f'rules.csv#{ident}$text',
                'same_key_same_source_candidate',
                'Hello',
                '你好',
                'Hello',
            )
            for ident in sorted(roots | {'outside'})
        ]
        base_csv, archive_csv = write(stock), write(archived)
        with self._pin(stock):
            audit = RuleDispatchAudit(stock)
            audit_result = materialize(
                base_csv, archive_csv, base_csv, RULES, item, plan
            )
            result, written, held = audit_result
            self.assertEqual(set(written), keys)
            self.assertEqual(set(held), {'rules.csv#outside$text'})
            self.assertEqual(result.replace('你好', 'Hello'), base_csv)
            self.assertFalse(
                audit.script_is_independent('FireBest DialogOptionSelected')
            )
            for ident in roots:
                root = stock[ident]
                self.assertFalse(audit.script_is_independent(root['script']))
                self.assertIsNotNone(
                    guard_rule(root, archived[ident], root, 'script', audit)
                )
                changed = dict(
                    archived[ident], script=root['script'] + '\nShowLargePlanet'
                )
                self.assertIsNotNone(guard_rule(root, changed, root, 'text', audit))
                changed = dict(archived[ident], text='你好 $unverified')
                self.assertIsNotNone(guard_rule(root, changed, root, 'text', audit))
            witnesses = fire_all_route_witnesses(
                audit, rule_data_guards.rule_rows(result), roots
            )
            self.assertEqual({r['id'] for r in witnesses if r['candidate']}, roots)
            self.assertEqual(len(witnesses), len(roots) + 22 + 1)

    def test_fire_all_fails_closed_for_changed_dispatch_or_new_entry(self):
        for ident, field, changed in (
            (
                'gaATGscavScanDialog',
                'script',
                '$entity.menuState = fleetConvMain 0\nFireAll GAATGscavScanHub',
            ),
            (
                'gaATGkantasDenHostileOverride1',
                'conditions',
                '$menuState == fleetConvMain',
            ),
            ('GAATGscavScanHub0', 'script', 'ClearText'),
            ('LKEjethroOptions0', 'text', 'Unexpected downstream body'),
            ('LKEjethroOptions1', 'options', 'opt0:Repeated ID'),
        ):
            with self.subTest(ident=ident, field=field):
                stock = self._rows()
                stock[ident][field] = changed
                # Repin just the synthetic fixture to isolate the semantic checks.
                with self._pin(stock):
                    root = (
                        stock[ident]
                        if ident == 'gaATGscavScanDialog'
                        else stock['LKEjethroIntroA']
                    )
                    self.assertFalse(
                        RuleDispatchAudit(stock).allows_fire_all_body(root)
                    )
        for change in ('entry', 'new-producer', 'new-target-row', 'new-interceptor'):
            with self.subTest(change=change):
                stock = self._rows()
                with self._pin(stock):
                    if change == 'entry':
                        stock['LKEbornanewVisitOption']['conditions'] = (
                            '$market.id == kantas_den'
                        )
                    elif change == 'new-producer':
                        stock['outside']['options'] = 'lke_jethroIntro:Introduction'
                    else:
                        copy = (
                            'LKEjethroOptions0'
                            if change == 'new-target-row'
                            else 'gaATGkantasDenHostileOverride1'
                        )
                        stock['new'] = dict(stock[copy], id='new')
                    audit = RuleDispatchAudit(stock)
                    self.assertFalse(
                        audit.allows_fire_all_body(stock['LKEjethroIntroA'])
                    )


class CargoBatchTest(unittest.TestCase):
    _LOCALIZED = '中文正文 $person'
    _STOCK = 'Original prose $person'
    _ITEM = CsvMapItem('csv', RULES, 'id', ['text', 'options', 'script'])

    @classmethod
    def _rows(cls):
        def row(ident, trigger, conditions, script='', text='', options=''):
            return dict(
                id=ident,
                trigger=trigger,
                conditions=conditions,
                script=script,
                text=text,
                options=options,
                notes='untouched',
            )

        roots = {
            ident: row(ident, *layout, text=cls._STOCK)
            for ident, layout in CARGO_BODY_RULES.items()
        }
        outside = dict(roots['salSMOLstory1'], id='outside', text='Outside')
        return roots | {
            'outside': outside,
            'kdSKnowStartShuttle': row(
                'kdSKnowStartShuttle',
                CARGO_SHUTTLE_TRIGGER,
                '!$market.alreadyOnShuttle',
                options='kantasDen_visit1:Shuttle',
            ),
            'kdSKkeepTakingShuttle': row(
                'kdSKkeepTakingShuttle',
                CARGO_SHUTTLE_TRIGGER,
                '$market.alreadyOnShuttle',
                options='kd_landing1:Dock',
            ),
        }

    @staticmethod
    def _csv(table):
        with io.StringIO(newline='') as output:
            writer = csv.DictWriter(output, fieldnames=list(next(iter(table.values()))))
            writer.writeheader()
            writer.writerows(table.values())
            return output.getvalue()

    def test_only_opted_in_bodies_are_written_and_byte_delta_is_strict(self):
        stock = self._rows()
        texts = {ident: self._LOCALIZED for ident in CARGO_BODY_RULES} | {
            'outside': '另一个'
        }
        translated = {
            ident: dict(row, text=texts[ident]) if ident in texts else row
            for ident, row in stock.items()
        }
        plan = [
            Candidate(
                'csv',
                RULES,
                f'rules.csv#{ident}$text',
                'same_key_same_source_candidate',
                stock[ident]['text'],
                value,
                stock[ident]['text'],
            )
            for ident, value in texts.items()
        ]
        stock_csv, translation_csv = map(self._csv, (stock, translated))
        args = (stock_csv, translation_csv, stock_csv, RULES, self._ITEM, plan)
        prior, unchanged, prior_holds = materialize(*args)
        actual, written, holds = materialize(*args, cargo=True)
        self.assertEqual(prior, stock_csv)
        self.assertFalse(unchanged)
        self.assertEqual(len(prior_holds), 19)
        self.assertEqual(
            set(written), {f'rules.csv#{ident}$text' for ident in CARGO_BODY_RULES}
        )
        self.assertEqual(set(holds), {'rules.csv#outside$text'})
        self.assertEqual(actual, prior.replace(self._STOCK, self._LOCALIZED))
        patched = rule_data_guards.rule_rows(actual)
        witnesses = cargo_body_witnesses(RuleDispatchAudit(stock), patched, written)
        self.assertEqual(len(witnesses), 18)
        self.assertEqual(sum(w[0] == 'amount_scope' for w in witnesses), 5)
        self.assertIn(
            (
                'amount_scope',
                'gaRRMissionReturnPlayerOwes',
                'RemoveCommodity credits $global.gaRR_failedCredits',
                self._STOCK,
                self._LOCALIZED,
            ),
            witnesses,
        )

        old_report = [[p.kind, p.path, p.key, prior_holds[p.key]] for p in plan]
        report = [
            [p.kind, p.path, p.key, holds.get(p.key, 'verified_write')] for p in plan
        ]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_file = root / 'overlay' / RULES
            csv_file.parent.mkdir(parents=True)
            csv_file.write_bytes(prior.encode('utf-8'))
            (root / 'result.json').write_text(json.dumps(old_report), encoding='utf-8')

            def verify(text: str, ledger: list[list[str]]) -> None:
                verify_rule_batch_delta(
                    root,
                    text,
                    self._ITEM,
                    ledger,
                    batch='交易',
                    version='v12',
                    writes=0,
                    rule_ids=CARGO_BODY_RULES,
                )

            verify(actual, report)
            for bad in (
                actual.replace('AddCommodity drugs 100', 'AddCommodity drugs 101', 1),
                actual.replace('kantasDen_visit1:Shuttle', 'kantasDen_visit1:Board', 1),
                actual.replace('untouched', 'changed', 1),
                actual.replace('\r\n', '\n', 1),
                actual.replace(self._LOCALIZED, self._STOCK, 1),
            ):
                with self.assertRaisesRegex(ValueError, '字节差异'):
                    verify(bad, report)
            outside_written = [*report[:-1], [*report[-1][:3], 'verified_write']]
            with self.assertRaisesRegex(ValueError, '恰好写入 18 条'):
                verify(actual, outside_written)

    def test_rejects_scope_entry_hook_and_dispatch_drift(self):
        for ident, field, text in (
            (
                'gaRRMissionReturnPlayerOwes',
                'script',
                CARGO_BODY_RULES['gaRRMissionReturnPlayerOwes'][2].replace(
                    '$global.gaRR_failedCredits', '$gaRR_failedCredits', 1
                ),
            ),
            ('gaRRMissionReturnPlayerOwes', 'trigger', 'DialogOptionSelected'),
            ('salSMOLstory1', 'conditions', '$option == unrelated'),
            ('salSMOLstory1', 'script', 'AddCommodity drugs 100\nHighlight "Original"'),
            ('kpDroneReplicatorSel2', 'script', 'AddRemoveAnyItem SPECIAL $item -1'),
            ('kdSKnowStartShuttle', 'conditions', '!$entity.alreadyOnShuttle'),
            ('kdSKnowStartShuttle', 'script', 'Highlight "Original"'),
            ('kdSKkeepTakingShuttle', 'text', 'Unexpected paragraph'),
            ('kdSKkeepTakingShuttle', 'options', 'bad_action:Dock'),
        ):
            with self.subTest(ident=ident, field=field):
                stock = self._rows()
                stock[ident][field] = text
                root = stock[
                    'kdKPAudienceAcceptSel' if ident.startswith('kdSK') else ident
                ]
                localized = dict(root, text=self._LOCALIZED)
                audit = RuleDispatchAudit(stock)
                self.assertIn(
                    '正文关联脚本',
                    guard_rule(root, localized, root, 'text', audit, cargo=True) or '',
                )
        stock = self._rows()
        stock['extra'] = dict(stock['kdSKkeepTakingShuttle'], id='extra')
        self.assertFalse(RuleDispatchAudit(stock).cargo_shuttle_bucket_matches)

    def test_cargo_does_not_widen_script_recursion_or_text_guards(self):
        stock = self._rows()
        root = stock['salSMOLstory1']
        audit = RuleDispatchAudit(stock)
        self.assertFalse(audit.script_is_independent(root['script']))
        localized = dict(root, text=self._LOCALIZED)
        for bad in (
            dict(localized, text='中文正文 $wrong'),
            dict(localized, text='中文正文 $person\nOR\n另一个'),
            dict(localized, script=root['script'] + '\nHighlight "Original"'),
        ):
            self.assertIsNotNone(guard_rule(root, bad, root, 'text', audit, cargo=True))
        self.assertIsNotNone(
            guard_rule(root, localized, root, 'script', audit, cargo=True)
        )

    def test_rejects_replaced_special_item_name_or_plugin(self):
        prefix = 'com.fs.starfarer.api.campaign.impl.items.'
        spec = (
            'id,name,plugin\n'
            'drone_replicator,Combat Drone Replicator,'
            f'{prefix}GenericSpecialItemPlugin\n'
            'dealmaker_holosuite,Dealmaker Holosuite,'
            f'{prefix}GenericSpecialItemPlugin\n'
            f'planetkiller,Planetkiller,{prefix}BaseSpecialItemPlugin\n'
        )
        self.assertTrue(cargo_special_items_match(spec))
        self.assertFalse(
            cargo_special_items_match(
                spec.replace('BaseSpecialItemPlugin', 'CustomPlugin')
            )
        )
        self.assertFalse(
            cargo_special_items_match(spec.replace('Planetkiller', 'Unverified name'))
        )
        self.assertFalse(cargo_special_items_match(spec + spec.splitlines()[1] + '\n'))
        self.assertFalse(cargo_special_items_match(spec.rsplit('\n', 2)[0]))


class BornanewBatchTest(unittest.TestCase):
    @staticmethod
    def _rows():
        def row(ident, conditions, script='', text='', options=''):
            return dict(
                id=ident,
                trigger=BORNANEW_TRIGGER,
                conditions=conditions,
                script=script,
                text=text,
                options=options,
            )

        roots = {}
        for ident, (option, target) in BORNANEW_BODY_ROUTES.items():
            conditions = f'$option == {option}'
            if ident.endswith('Inj'):
                conditions += '\n$global.bornanewWasShotBySedge'
            if ident.endswith('bb'):
                conditions += '\n$global.bornanewBadBoy > 2'
            roots[ident] = row(
                ident,
                conditions,
                f'$option = {target} 0\nFireBest {BORNANEW_TRIGGER}',
                'Hello',
            )
        destinations = [
            (
                'BFFIidolTalkOpposition',
                '$option == bffi_arrestOpposition',
                ('A', 'B', 'C', 'D'),
            ),
            (
                'BFFIidolTalkOppositionInjured',
                '$option == bffi_arrestOpposition\n$global.bornanewWasShotBySedge',
                ('E', 'A', 'C', 'D'),
            ),
            (
                'BFFIarrestOppo2',
                '$option == bffi_arrestOppo2',
                ('3a', '3d', '3b', '3c'),
            ),
            ('BFFIarrestOppo2bb', '$option == bffi_arrestOppo2', ('3a', '3b', '3c')),
        ]
        for ident, conditions, ids in destinations:
            roots[ident] = row(
                ident,
                conditions,
                options='\n'.join(f'bffi_arrestOppo{i}:Continue' for i in ids),
            )
        for ident, conditions in (
            ('GAFCSiyavongStonewall1mem', '$siyavongStonewall\n$player.isLeagueMember'),
            ('GAFCSiyavongStonewall1', '$siyavongStonewall'),
        ):
            roots[ident] = row(
                ident,
                conditions,
                'unset $siyavongStonewall',
                'Fallback',
                'cutCommLinkNoText:Leave',
            )
        roots['ttli_noRepaymentMessageMajor'] = row(
            'ttli_noRepaymentMessageMajor',
            'CallEvent $global.ttli_unpaidEventRef isMajorLoan\n'
            '$option == ttli_continue2',
        )
        roots['BFFIidolTalkInjuredMomentA'] = row(
            'BFFIidolTalkInjuredMomentA',
            '$option == bffi_idolTalkTrouble\n'
            '$global.bornanewWasShotBySedge\n!$didInjuredTalk',
            '$didInjuredTalk = true 0',
            'Injured',
            'bffi_idolTalkTrouble:Continue',
        )
        roots['unrelated'] = row(
            'unrelated',
            '$option == unrelated',
            '$option = bffi_arrestOppo2 0\nFireBest DialogOptionSelected',
            'Not in scope',
        )
        roots.update(
            {
                f'other{i}': row(f'other{i}', f'$option == stockOption{i}')
                for i in range(6546 - len(roots))
            }
        )
        return roots

    def test_only_explicit_bornanew_batch_writes_the_14_bodies(self):
        rows = self._rows()
        keys = {
            ident: f'rules.csv#{ident}$text'
            for ident in (*BORNANEW_BODY_ROUTES, 'unrelated')
        }
        old = CargoBatchTest._csv(rows)
        texts = {
            ident: dict(row, text='译文') if ident in keys else row
            for ident, row in rows.items()
        }
        item = CargoBatchTest._ITEM
        plan = [
            Candidate(
                'csv',
                RULES,
                key,
                'same_key_same_source_candidate',
                rows[ident]['text'],
                '译文',
                rows[ident]['text'],
            )
            for ident, key in keys.items()
        ]
        args = (old, CargoBatchTest._csv(texts), old, RULES, item, plan)
        with FireAllBatchTest._pin(rows):
            self.assertEqual(materialize(*args, cargo=True)[:2], (old, []))
            result, written, held = materialize(*args, bornanew=True)
            self.assertEqual(len(written), 14)
            self.assertEqual(set(written), {keys[i] for i in BORNANEW_BODY_ROUTES})
            self.assertEqual(set(held), {keys['unrelated']})
            self.assertEqual(result.replace('译文', 'Hello'), old)
            witness = bornanew_body_witness(
                RuleDispatchAudit(rows), rule_data_guards.rule_rows(result), written
            )
        self.assertEqual(len(witness['idx']), 6546)
        self.assertEqual(
            witness['routes']['bffi_arrestOppo2'],
            ['BFFIarrestOppo2', 'BFFIarrestOppo2bb'],
        )
        self.assertEqual(len(witness['roots']), 14)

    def test_rejects_scope_competitor_plugin_or_fallback_drift(self):
        stock = self._rows()
        ident = 'BFFIidolTalkBoring'
        with FireAllBatchTest._pin(stock):
            for rule, field, value in (
                (
                    ident,
                    'script',
                    '$entity.option = bffi_arrestOpposition 0\n'
                    'FireBest DialogOptionSelected',
                ),
                ('unrelated', 'conditions', '$option == bffi_arrestOppo2'),
                ('BFFIarrestOppo2', 'text', 'Unexpected body'),
                (
                    'ttli_noRepaymentMessageMajor',
                    'conditions',
                    'CallEvent $global.ttli_unpaidEventRef noPaymentMessage\n'
                    '$option == ttli_continue2',
                ),
                (
                    'GAFCSiyavongStonewall1mem',
                    'script',
                    'FireBest DialogOptionSelected',
                ),
                (
                    'BFFIidolTalkInjuredMomentA',
                    'conditions',
                    '$option == bffi_idolTalkTrouble',
                ),
            ):
                with self.subTest(rule=rule, field=field):
                    bad = stock | {rule: dict(stock[rule], **{field: value})}
                    root = bad[ident]
                    self.assertIn(
                        '正文关联脚本',
                        guard_rule(
                            root,
                            dict(root, text='译文'),
                            root,
                            'text',
                            RuleDispatchAudit(bad),
                            bornanew=True,
                        )
                        or '',
                    )
            root = stock[ident]
            audit = RuleDispatchAudit(stock)
            for body in ('译文 $wrong', '译文\nOR\n另一段', '译文 | 控制标记'):
                self.assertIsNotNone(
                    guard_rule(
                        root, dict(root, text=body), root, 'text', audit, bornanew=True
                    )
                )
            self.assertFalse(audit.script_is_independent(root['script']))


class DataBatchTest(unittest.TestCase):
    def test_person_token_case_repairs_each_alternative_without_moving_it(self):
        source = 'Did $HeOrShe see $himOrHer?\nOR\nDid $hisOrHer ship arrive?'
        old = '$heOrShe 看到了$himOrHer吗？\r\nOR\r\n$HisOrHer的船到了吗？  '
        self.assertEqual(
            repair_person_token_case(source, old, 'RemoveOption ask'),
            old.replace('$heOrShe', '$HeOrShe').replace('$HisOrHer', '$hisOrHer'),
        )

    def test_person_token_case_leaves_ambiguous_or_semantic_edits_held(self):
        for source, old, script in (
            ('$HeOrShe told $heOrShe.', '$heOrShe告诉了$heOrShe。', ''),
            ('$HeOrShe and $hisOrHer ship.', '$heOrShe来了。', ''),
            ('$HeOrShe says hi.', '$heOrshe打招呼。', ''),
            ('$HeOrShe says hi.', r'[$heOrShe]打招呼。', ''),
            ('$HeOrShe says hi.', '$heOrShe打招呼。', 'FireAll PopulateOptions'),
            ('$HeOrShe says hi.', '$heOrShe打招呼。', 'Highlight $heOrShe'),
            ('$HeOrShe says hi.', '$heOrShe打招呼。', 'RemoveOption $dynamic'),
            ('$HeOrShe says hi.', '$heOrShe打招呼。', 'ShowPersonVisual true ID true'),
        ):
            with self.subTest(source=source, old=old, script=script):
                self.assertIsNone(repair_person_token_case(source, old, script))

    def test_person_token_case_write_requires_same_old_and_target_rule(self):
        item = CsvMapItem('csv', RULES, 'id', ['text'])
        key = 'rules.csv#x$text'
        header = 'id,trigger,conditions,script,text,options\r\n'
        raw = header + 'x,Start,,RemoveOption ask,"$HeOrShe: ""Hello""",\r\n'
        translated = raw.replace('$HeOrShe: ""Hello""', '$heOrShe：""你好""')
        candidate = Candidate(
            'csv',
            RULES,
            key,
            'same_key_same_source_candidate',
            '$HeOrShe: "Hello"',
            '$heOrShe："你好"',
            '$HeOrShe: "Hello"',
        )
        self.assertEqual(
            materialize(raw, translated, raw, RULES, item, [candidate]),
            (translated.replace('$heOrShe', '$HeOrShe'), [key], {}),
        )
        for base, legacy in (
            (raw.replace('RemoveOption ask', 'RemoveOption other'), translated),
            (raw, translated.replace('RemoveOption ask', 'RemoveOption other')),
        ):
            self.assertEqual(
                materialize(raw, legacy, base, RULES, item, [candidate])[:2], (base, [])
            )

    def test_csv_only_replaces_the_target_field(self):
        path = 'example.csv'
        item = CsvMapItem('csv', path, ['id', 'variant'], ['name'])
        old = 'id,variant,name,action\r\nx,a,Name,keep\r\ny,b,Name,old\r\n'
        zh = 'id,variant,name,action\nx,a,"带逗号, 的名称",legacy\ny,b,Name,old\n'
        new = (
            'id,variant,name,action\r\n#comment,,,\r\n'
            'y,b,Name,revised\r\nx,a,Name,new\r\n'
        )
        key = "example.csv#('x', 'a')$name"
        row = Candidate(
            'csv',
            path,
            key,
            'same_key_same_source_candidate',
            'Name',
            '带逗号, 的名称',
            'Name',
        )
        result, written, held = materialize(old, zh, new, path, item, [row])
        self.assertEqual(result, new.replace('Name,new', '"带逗号, 的名称",new'))
        self.assertEqual(written, [key])
        self.assertFalse(held)

    def test_csv_rejects_duplicate_anchors(self):
        path = 'example.csv'
        item = CsvMapItem('csv', path, 'id', ['name'])
        duplicate = 'id,name\nx,One\nx,Two\n'
        with self.assertRaisesRegex(ReviewRequired, '重复 CSV 定位键'):
            materialize(duplicate, duplicate, duplicate, path, item, [])

    def test_alexson_keeps_comments_and_nonstandard_delimiters(self):
        path = 'example.json'
        item = JsonMapItem('json', path, ['$.items[*].name'])
        old = (
            '{\r\n# "keep"\r\n items:[{id:a; name:"Name"}, {id:b; name:"Name"},],\r\n}'
        )
        zh = old.replace('id:a; name:"Name"', 'id:a; name:"名称"').replace('\r\n', '\n')
        key = f'{path}$.items[0].name'
        row = Candidate(
            'json', path, key, 'unchanged_file_candidate', 'Name', '名称', 'Name'
        )
        result, written, held = materialize(old, zh, old, path, item, [row])
        self.assertEqual(result, old.replace('id:a; name:"Name"', 'id:a; name:"名称"'))
        self.assertEqual(written, [key])
        self.assertFalse(held)
        result, written, held = materialize(
            old, zh.replace('id:a', 'id:c'), old, path, item, [row]
        )
        self.assertEqual(result, old)
        self.assertEqual(written, [])
        self.assertIn(key, held)

    def test_java_verifies_source_and_does_not_change_other_literals(self):
        path = 'Example.java'
        item = JavaMapItem('java', path, ['UI'])
        old = 'class Example { String label="UI", internal="id"; }\r\n'
        zh = 'class Example { String label="界面", internal="旧ID"; }\n'
        key = 'Example.java#"UI"'
        row = Candidate(
            'java', path, key, 'unchanged_file_candidate', 'UI', '界面', 'UI'
        )
        result, written, held = materialize(old, zh, old, path, item, [row])
        self.assertEqual(result, old.replace('"UI"', '"界面"'))
        self.assertEqual(written, [key])
        self.assertFalse(held)
        with self.assertRaisesRegex(ReviewRequired, '源码不一致'):
            materialize(
                old, zh.replace('String label', 'String other'), old, path, item, [row]
            )

    def test_java_ignores_only_horizontal_whitespace_at_line_edges(self):
        path = 'Example.java'
        item = JavaMapItem('java', path, ['UI'])
        old = 'class Example {\n    String label = "UI" + "?";\n}\n'
        zh = 'class Example {\n\tString label = "界面" + "?"; \t\n}\n'
        key = 'Example.java#"UI"'
        row = Candidate(
            'java', path, key, 'unchanged_file_candidate', 'UI', '界面', 'UI'
        )
        self.assertEqual(
            materialize(old, zh, old, path, item, [row]),
            (old.replace('"UI"', '"界面"'), [key], {}),
        )
        for edited in (zh.replace(' + ', '  + '), zh.replace('}', '\n}')):
            with self.assertRaisesRegex(ReviewRequired, '源码不一致'):
                materialize(old, edited, old, path, item, [row])
        for lexical_trap in (
            'String extra = "\\u0041";',
            'String extra = """\nA\n""";',
        ):
            with (
                self.subTest(lexical_trap=lexical_trap),
                self.assertRaisesRegex(ReviewRequired, '源码不一致'),
            ):
                base, localized = (
                    text.replace('}', f'{lexical_trap}\n}}') for text in (old, zh)
                )
                materialize(base, localized, base, path, item, [row])

    def test_manticore_repairs_only_the_known_old_source_tail(self):
        item = JsonMapItem('json', MANTICORE, ['$.hullName'])
        base = (
            '{baseHullId:"manticore", skinHullId:"manticore_luddic_path", '
            'hullName:"Name",},\r\n'
        )
        old = base + '}\r\n'
        zh = base.replace('"Name"', '"名称"')
        new = base.replace('hullName:', 'parts:{"dmod":6}, hullName:')
        key = f'{MANTICORE}$.hullName'
        row = Candidate(
            'json', MANTICORE, key, 'review_parse_warning', 'Name', '名称', 'Name'
        )
        self.assertEqual(
            materialize(old, zh, new, MANTICORE, item, [row]),
            (new.replace('"Name"', '"名称"'), [key], {}),
        )
        with self.assertRaisesRegex(ReviewRequired, '皮肤 ID 不一致'):
            materialize(
                old,
                zh,
                new.replace('manticore_luddic_path', 'different_skin'),
                MANTICORE,
                item,
                [row],
            )
        with self.assertRaisesRegex(ReviewRequired, '末尾不符合'):
            materialize(old + '}\r\n', zh, new, MANTICORE, item, [row])

    def test_txt_preserves_literal_escapes_and_validates_audit_values(self):
        path = 'text.txt'
        item = TxtMapItem('txt', path)
        old = 'original\\ntext\r\n'
        zh = '中文\\n文本\r\n'
        row = Candidate(
            'txt',
            path,
            path,
            'unchanged_file_candidate',
            'original\ntext\n',
            '中文\n文本\n',
            'original\ntext\n',
        )
        self.assertEqual(materialize(old, zh, old, path, item, [row]), (zh, [path], {}))
        result, written, held = materialize(old, '其他译文', old, path, item, [row])
        self.assertEqual(result, old)
        self.assertEqual(written, [])
        self.assertIn(path, held)

    def test_rule_text_keeps_each_random_alternative_and_its_own_variables(self):
        before = 'One $first.\nOR\nTwo $second.\n'
        after = '一 $first。\nOR\n二 $second。'
        self.assertIsNone(check_rule_text(before, after))
        self.assertIn(
            '备选 1:', check_rule_text(before, '二 $second。\nOR\n一 $first。') or ''
        )
        for bad in (after.replace('\nOR\n', '\n'), f'OR\n{after}', after + '\nOR\n   '):
            with self.subTest(bad=bad):
                self.assertEqual(
                    check_rule_text(before, bad), '正文的 OR 备选数量或边界变化'
                )

    def test_rules_follow_every_static_fire_best_alternative(self):
        header = 'id,trigger,conditions,script,text,options\n'
        root = 'r1,Open,,FireBest Check,Source,\n'
        branches = (
            'r2,Check,$branch == yes score:10,FireBest End true,,\n'
            'r3,Check,!$branch,,,leave:Leave\n'
            'r4,End,,,More text,\n'
        )
        old = header + root + branches
        zh = old.replace('Source', '正文')
        item = CsvMapItem('csv', RULES, 'id', ['text', 'options', 'script'])
        key = 'rules.csv#r1$text'
        row = Candidate(
            'csv',
            RULES,
            key,
            'same_key_same_source_candidate',
            'Source',
            '正文',
            'Source',
        )
        self.assertEqual(materialize(old, zh, old, RULES, item, [row]), (zh, [key], {}))
        for branch in (
            'r3,Check,!$branch,Highlight Source,,leave:Leave\n',
            'r3,Check,Call $mission canStart,,,leave:Leave\n',
            'r3,Check,!$branch,FireBest Check,,leave:Leave\n',
            'r3,Check,!$branch,FireAll End,,leave:Leave\n',
        ):
            with self.subTest(branch=branch):
                blocked = old.replace('r3,Check,!$branch,,,leave:Leave\n', branch)
                self.assertEqual(
                    materialize(
                        blocked,
                        blocked.replace('Source,', '正文,'),
                        blocked,
                        RULES,
                        item,
                        [row],
                    ),
                    (blocked, [], {key: '正文关联脚本，需联合验证高亮和行为'}),
                )

    def test_dispatch_requires_static_known_targets(self):
        audit = RuleDispatchAudit(
            {'r1': {'trigger': 'Leaf', 'conditions': '', 'script': ''}}
        )
        self.assertTrue(audit.script_is_independent('FireBest Leaf false'))
        for script in (
            'FireBest $trigger',
            'FireBest Missing',
            'FireBest Leaf $flag',
            'FireAll Leaf',
        ):
            with self.subTest(script=script):
                self.assertFalse(audit.script_is_independent(script))

    def test_rules_copy_labels_but_not_legacy_scripts(self):
        item = CsvMapItem('csv', RULES, 'id', ['text', 'options', 'script'])
        old = (
            'id,trigger,conditions,script,text,options\r\n'
            'r1,Open,isVisible,DoIt,,100:leave:Leave\r\n'
        )
        zh = old.replace('DoIt', 'OldAction').replace(
            '100:leave:Leave', '100:leave:离开'
        )
        key = 'rules.csv#r1$options'
        row = Candidate(
            'csv',
            RULES,
            key,
            'review_rule_action_or_markup',
            '100:leave:Leave',
            '100:leave:离开',
            '100:leave:Leave',
        )
        result, written, held = materialize(old, zh, old, RULES, item, [row])
        self.assertEqual(result, old.replace('100:leave:Leave', '100:leave:离开'))
        self.assertEqual(written, [key])
        self.assertFalse(held)
        updated = old.replace('DoIt', 'NewAction')
        self.assertEqual(
            materialize(old, zh, updated, RULES, item, [row]),
            (updated, [], {key: 'RC9 同规则的 script 变化'}),
        )

    def test_rules_rejects_edits_to_option_structure_and_control_syntax(self):
        before = '1.5:leave:Talk to $person.name\n# keep\ncontinue:Continue'
        after = '1.5:leave:与$person.name交谈\n# keep\ncontinue:继续'
        self.assertIsNone(check_options(before, after))
        for bad in (
            after.replace('1.5', '1.6'),
            after.replace('leave:', 'return:'),
            after.replace('name', 'Name'),
            after.replace('交谈', '交谈$person.name'),
            after.replace('交谈', '交谈:返回'),
            after.replace('交谈', '{交谈}'),
            after.replace('# keep', '# change'),
            after.replace('\ncontinue:继续', ''),
        ):
            with self.subTest(bad=bad):
                self.assertIsNotNone(check_options(before, bad))

    def test_rules_holds_script_coupled_text_and_or_branches(self):
        en = {
            'trigger': 'Open',
            'conditions': '',
            'script': '',
            'text': 'Hello',
            'options': '',
        }
        zh = dict(en, text='你好')
        self.assertIsNone(guard_rule(en, zh, en, 'text'))
        self.assertIsNotNone(
            guard_rule(en, dict(zh, script='Highlight hello'), en, 'text')
        )
        self.assertIsNotNone(
            guard_rule(en, dict(zh, text='你好\nOR\n再见'), en, 'text')
        )

    def test_body_moves_only_with_independent_unchanged_commands(self):
        en = {
            'trigger': 'Open',
            'conditions': '',
            'script': 'ShowDefaultVisual\n'
            '$entity.ignorePlayerCommRequests = true 1\nRemoveOption leave',
            'text': 'Hello',
            'options': '',
        }
        zh = dict(en, text='你好')
        self.assertIsNone(guard_rule(en, zh, en, 'text'))
        for line in ('Highlight "Hello"', 'FireAll Extra', 'Call $mission update'):
            with self.subTest(line=line):
                source = dict(en, script=en['script'] + '\n' + line)
                self.assertIsNotNone(
                    guard_rule(source, dict(source, text='你好'), source, 'text')
                )

    def test_body_and_small_text_are_independently_written(self):
        item = CsvMapItem('csv', RULES, 'id', ['text', 'options', 'script'])
        before = 'EndConversation DO_NOT_FIRE\nAddTextSmall "Gained cargo" highlight'
        after = before.replace('Gained cargo', '已收到货物')
        csv_script = before.replace('"', '""')
        old = (
            'id,trigger,conditions,script,text,options\r\n'
            f'r1,Open,,"{csv_script}",Hello,leave:Leave\r\n'
        )
        translated_script = old.replace('Gained cargo', '已收到货物')
        translated_body = old.replace('Hello', '你好')
        both = translated_script.replace('Hello', '你好')
        zh = both.replace('leave:Leave', 'leave:离开')
        text = Candidate(
            'csv',
            RULES,
            'rules.csv#r1$text',
            'same_key_same_source_candidate',
            'Hello',
            '你好',
            'Hello',
        )
        script = Candidate(
            'csv',
            RULES,
            'rules.csv#r1$script',
            'review_rule_action_or_markup',
            before,
            after,
            before,
        )
        for candidates, expected in (
            ([text], translated_body),
            ([script], translated_script),
            ([text, script], both),
        ):
            with self.subTest(candidates=candidates):
                self.assertEqual(
                    materialize(old, zh, old, RULES, item, candidates),
                    (expected, [row.key for row in candidates], {}),
                )

    def test_body_holds_unproven_small_text_differences_and_other_commands(self):
        script = 'ShowDefaultVisual\nAddTextSmall "Use the $name now" highlight'
        before = {
            'trigger': 'Open',
            'conditions': '',
            'script': script,
            'text': 'Hello $name',
            'options': '',
        }
        after = script.replace('Use the $name now', '请使用 $name')
        zh = dict(before, text='你好 $name', script=after)
        self.assertIsNone(guard_rule(before, zh, before, 'text'))
        for bad in (
            after.replace('highlight', 'good'),
            after.replace('$name', '$other'),
            after.replace('请使用', '[请使用]'),
            after.replace('"请使用 $name"', '"请使用\nOR\n$name"'),
            after.replace('ShowDefaultVisual', 'HideVisual'),
            after.replace('AddTextSmall', 'Highlight'),
        ):
            with self.subTest(script=bad):
                self.assertIsNotNone(
                    guard_rule(before, dict(zh, script=bad), before, 'text')
                )
        for line in (
            'Highlight "Hello"',
            'SetTextHighlights "Hello"',
            'Call $mission update',
            'FireAll Leaf',
        ):
            with self.subTest(line=line):
                audit = RuleDispatchAudit(
                    {'leaf': dict(before, trigger='Leaf', script='')}
                )
                source = dict(before, script=f'{script}\n{line}')
                localized = dict(zh, script=f'{after}\n{line}')
                self.assertIsNotNone(
                    guard_rule(source, localized, source, 'text', audit)
                )
        for column in before:
            with self.subTest(column=column):
                self.assertEqual(
                    guard_rule(before, zh, before | {column: 'changed'}, 'text'),
                    f'RC9 同规则的 {column} 变化',
                )
        self.assertEqual(
            guard_rule(before, dict(zh, text='你好'), before, 'text'),
            '变量拼写或次数不同',
        )

    def test_rc9_body_families_require_literal_commands(self):
        for line, family in (
            ('MakeOtherFleetGoAway true', 'fleet'),
            ('MakeOtherFleetNonHostile gaPZ true', 'fleet'),
            ('MakeOtherFleetNoRepImpact sitm true', 'fleet'),
            ('SetPersonHidden oak false', 'person'),
            ('SetPersonPortrait cedra_keepfaith "cedra_keepfaith2"', 'person'),
            ('ShowThirdPerson zal', 'person'),
            ('HideThirdPerson', 'person'),
            ('SetHistorianBlurbShownAfterDelay historyBlurb04', 'historian'),
            ('$confrontsDone++ 0', 'memory_increment'),
            ('ResumeNormalMusic', 'music'),
        ):
            with self.subTest(line=line):
                self.assertEqual(body_command_family(f'\t{line} '), family)
                self.assertIsNotNone(check_script_display(line, line))
        for line in (
            'MakeOtherFleetGoAway $flag',
            'MakeOtherFleetImportant false',
            'MakeOtherFleetImportant gaPZ false 22',
            'MakeOtherFleetNonHostile gaPZ true # other',
            'MakeOtherFleetNonHostile gaPZ true 30',
            'MakeOtherFleetSomethingNew true',
            'SetPersonHidden false',
            'SetPersonHidden $person false',
            'SetPersonPortrait oak $portrait',
            'ShowThirdPerson $person',
            'HideThirdPerson extra',
            'SetHistorianBlurbShownAfterDelay $id',
            '$confrontsDone+++ 0',
            '$confrontsDone++ 1',
            'ResumeNormalMusic extra',
            'FireAll Leaf',
            'Call $mission action',
            'Highlight Source',
            'SetTextHighlights Source',
        ):
            with self.subTest(line=line):
                self.assertIsNone(body_command_family(line))
                self.assertFalse(RuleDispatchAudit({}).script_is_independent(line))

    def test_rc9_body_families_keep_existing_script_and_text_guards(self):
        root = dict(
            id='root',
            trigger='Open',
            conditions='',
            script='FireBest Leaf',
            text='Before $name',
            options='',
        )
        leaf = dict(root, id='leaf', trigger='Leaf', script='MakeOtherFleetGoAway true')
        audit = RuleDispatchAudit({'root': root, 'leaf': leaf})
        zh = dict(root, text='正文 $name')
        self.assertIsNone(guard_rule(root, zh, root, 'text', audit))
        self.assertEqual(
            list(audit.body_witnesses(root)), [('leaf', 'fleet', leaf['script'])]
        )
        self.assertIsNotNone(
            guard_rule(root, dict(zh, text='正文'), root, 'text', audit)
        )
        extra = dict(leaf, id='blocked', script='Highlight Before')
        blocked = RuleDispatchAudit({'root': root, 'leaf': leaf, 'blocked': extra})
        self.assertIsNotNone(guard_rule(root, zh, root, 'text', blocked))
        self.assertEqual(list(blocked.body_witnesses(root)), [])

        direct = dict(root, script='ShowThirdPerson oak\nAddTextSmall "source"')
        self.assertIsNone(
            guard_rule(direct, dict(direct, text='正文 $name'), direct, 'text')
        )
        legacy = dict(direct, script=direct['script'].replace('source', '译文'))
        self.assertIsNotNone(guard_rule(direct, legacy, direct, 'script', audit))
        self.assertIsNotNone(guard_rule(direct, legacy, direct, 'text', audit))

    def test_end_conversation_requires_exact_no_dispatch_argument(self):
        for command in (
            'EndConversation',
            'EndConversation NO_CONTINUE',
            'EndConversation $endMode',
            'EndConversation DO_NOT_FIRE true',
            'EndConversation DO_NOT_FIRE\nFireAll Leaf',
        ):
            with self.subTest(command=command):
                audit = RuleDispatchAudit(
                    {'r1': {'trigger': 'Leaf', 'conditions': '', 'script': command}}
                )
                self.assertFalse(audit.script_is_independent('FireBest Leaf'))
        audit = RuleDispatchAudit(
            {
                'r1': {
                    'trigger': 'Leaf',
                    'conditions': '',
                    'script': 'EndConversation DO_NOT_FIRE',
                }
            }
        )
        self.assertTrue(audit.script_is_independent('FireBest Leaf'))

    def test_begin_conversation_only_accepts_literal_person_and_portrait_flags(self):
        for command in (
            'BeginConversation baird',
            'BeginConversation baird true',
            '  BeginConversation\tstandfast False False  ',
            'BeginConversation baird false TRUE',
        ):
            with self.subTest(command=command):
                audit = RuleDispatchAudit(
                    {'r1': {'trigger': 'Leaf', 'conditions': '', 'script': command}}
                )
                self.assertTrue(audit.script_is_independent('FireBest Leaf'))
        for command in (
            'BeginConversation',
            'BeginConversation $npc false true',
            'BeginConversation POST:administrator false true',
            'BeginConversation "baird" false true',
            'BeginConversation baird $showName',
            'BeginConversation baird 0 true',
            'BeginConversation baird false true false',
            'BeginConversation baird false true # trailing',
            'FireAll Leaf',
            'Call $mission update',
            'Highlight "Hello"',
            'SetTextHighlights "Hello"',
        ):
            with self.subTest(command=command):
                safe = 'BeginConversation baird false true'
                audit = RuleDispatchAudit(
                    {
                        'r1': {'trigger': 'Leaf', 'conditions': '', 'script': safe},
                        'r2': {
                            'trigger': 'Leaf',
                            'conditions': '$other',
                            'script': command,
                        },
                    }
                )
                self.assertFalse(audit.script_is_independent('FireBest Leaf'))

    def test_begin_conversation_is_preserved_when_writing_body_and_small_text(self):
        command = 'BeginConversation baird false true'
        before = {
            'trigger': 'Open',
            'conditions': '',
            'script': f'{command}\nAddTextSmall "Gained cargo" good',
            'text': 'Hello',
            'options': '',
        }
        after = dict(
            before,
            text='你好',
            script=before['script'].replace('Gained cargo', '已收到货物'),
        )
        for column in ('text', 'script'):
            self.assertIsNone(guard_rule(before, after, before, column))
            for changed in (
                after['script'].replace('baird', 'standfast'),
                after['script'].replace('false true', 'true true'),
                after['script'] + '\nFireAll Leaf',
            ):
                with self.subTest(column=column, script=changed):
                    self.assertIsNotNone(
                        guard_rule(before, dict(after, script=changed), before, column)
                    )

    def test_script_copies_only_proven_display_argument(self):
        before = 'ShowDefaultVisual\nAddTextSmall "Use the $name now" highlight'
        after = 'ShowDefaultVisual\nAddTextSmall "请使用 $name" highlight'
        self.assertIsNone(check_script_display(before, after))
        self.assertEqual(
            list(script_witnesses('r1', before, after)),
            [('r1', before.splitlines()[1], after.splitlines()[1], '请使用 $name')],
        )
        for bad in (
            after.replace('highlight', 'bad'),
            after.replace('$name', '$faction'),
            after.replace('请使用', '{请使用}'),
            after + '\nFireAll Extra',
        ):
            self.assertIsNotNone(check_script_display(before, bad))
        self.assertIsNotNone(
            check_script_display(before + '\nFireAll Extra', after + '\nFireAll Extra')
        )

    def test_design_alias_uses_current_color_and_preserves_english(self):
        item = JsonMapItem('json', SETTINGS, ['$.designTypeColors.$key'])
        old = (
            '{\n "designTypeColors":{\n'
            '  "Common":[1,2,3,255],\n  "Common":[1,2,3,255],\n },\n "other":1\n}\n'
        )
        zh = old.replace('"Common"', '"普通"', 1)
        current = (
            '{\r\n "designTypeColors":{\r\n'
            '  "Common":[4,5,6,255], # Keep\r\n },\r\n "other":2\r\n}\r\n'
        )
        key = f'{SETTINGS}$.designTypeColors.Common#key'
        row = Candidate(
            'json',
            SETTINGS,
            key,
            'same_key_same_source_candidate',
            'Common',
            '普通',
            'Common',
        )
        result, written, held = materialize(old, zh, current, SETTINGS, item, [row])
        self.assertEqual(
            result,
            current.replace('  "Common"', ' \t"普通":[4,5,6,255],\r\n  "Common"'),
        )
        self.assertEqual(written, [key])
        self.assertFalse(held)
        conflict = old.replace(
            '"Common":[1,2,3,255],\n },', '"Common":[1,2,4,255],\n },'
        )
        result, written, held = materialize(
            conflict, zh, current, SETTINGS, item, [row]
        )
        self.assertEqual(result, current)
        self.assertEqual(written, [])
        self.assertIn(key, held)

import unittest
from copy import deepcopy

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    ARROYO_INESIS_DISPATCH,
    BACK_MIXED,
    BACK_NOD,
    BACK_REPLIES,
    COMMISSION_BODIES,
    COMMISSION_ROUTES,
    DIALOG_ENTRIES,
    FLEET_DISPATCH,
    FLEET_ENTRIES,
    OPENINGS,
    RELATIONSHIP,
    RETIRE_DESTINATIONS,
    SD_COMMISSION,
    SDTU_ROUTES,
    SDTU_TOOLTIPS,
    SUPPORT,
    SUPPORT_FLEET_OPTIONS,
    SUPPORT_FLEET_TOOLTIPS,
    SURVEY,
    TURN_IN,
    ZGR_ROUTES,
    ExportRejected,
    verify_array_followup,
    verify_back_replies,
    verify_book_scripts,
    verify_commission_revisions,
    verify_keys,
)
from para_tranz.temporary_scripts.rc9_andrada_office_book import guards as book
from para_tranz.temporary_scripts.rc9_dho_array import guards as dho
from para_tranz.temporary_scripts.rc9_dho_followup import guards as followup


class CommissionRevisionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old = {}
        self.localized = {}
        self.stock = {}
        self.prior: list[dict[str, object]] = []
        for trigger, (rid, condition, script, choices, _) in COMMISSION_ROUTES.items():
            self.stock[rid] = dict(
                trigger='DialogOptionSelected',
                conditions=condition,
                script=script,
                options='\n'.join(choice + ':Label' for choice in choices),
            )
            for suffix in (
                'default',
                'luddic',
                'hegemony',
                'tritachyon',
                'persean',
                'sindrian_diktat',
            ):
                faction = 'luddic_church' if suffix == 'luddic' else suffix
                self.stock[f'{trigger}_{suffix}'] = dict(
                    trigger=trigger,
                    conditions=''
                    if suffix == 'default'
                    else f'$faction.id == {faction}',
                    text='',
                    script='',
                    options='',
                )
            target = f'{trigger}_tritachyon'
            self.old[target] = {'text': 'prior ' + trigger}
            self.localized[target] = {'text': '旧译'}
            self.prior.append(
                dict(
                    key=f'rules.csv#{target}$text',
                    original=self.old[target]['text'],
                    translation='旧译',
                    stage=1,
                )
            )
            self.stock[target]['text'] = COMMISSION_BODIES[trigger]
        self.current = deepcopy(self.stock)
        self.receipts: set[str] = set()

    def verify(self) -> dict[str, str]:
        return verify_commission_revisions(
            self.old,
            self.localized,
            self.stock,
            self.current,
            self.prior,
            self.receipts,
        )

    def test_exact_revisions(self) -> None:
        self.assertEqual(set(self.verify()), {r['key'] for r in self.prior})
        self.assertIn(
            'will be be responsible', COMMISSION_BODIES['CMSNTextSuitedPart1']
        )

    def test_reject_dispatch_and_body_drift(self) -> None:
        for rid, field in (
            ('cmsn_meetsCriteria', 'options'),
            ('cmsn_meetsCriteria2', 'script'),
            ('cmsn_accept', 'conditions'),
            ('CMSNTextSuitedPart1_default', 'conditions'),
            ('CMSNTextWelcomePart1_tritachyon', 'text'),
            ('CMSNTextSuitedPart2_tritachyon', 'script'),
        ):
            self.current = deepcopy(self.stock)
            self.current[rid][field] = '!' + self.current[rid][field]
            with self.subTest(rid=rid), self.assertRaises(ExportRejected):
                self.verify()

    def test_reject_same_source_receipt_or_stale_prior(self) -> None:
        self.old['duplicate'] = {'text': COMMISSION_BODIES['CMSNTextSuitedPart1']}
        with self.assertRaises(ExportRejected):
            self.verify()
        self.old.pop('duplicate')
        self.receipts.add(str(self.prior[1]['key']))
        with self.assertRaises(ExportRejected):
            self.verify()
        self.receipts.clear()
        self.prior[2]['translation'] = '漂移'
        with self.assertRaises(ExportRejected):
            self.verify()


class BackReplyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old = {
            'PLArmadaThisIsPiracy2a': dict(text=BACK_NOD, options='', script='')
        }
        self.stock = {
            'InesisZGRhubBack': dict(
                trigger='InesisZGRhubOpts',
                conditions='',
                options='defaultBackConv:"Maybe later."',
            )
        }
        for rid, count in BACK_REPLIES.items():
            cond = '$option == defaultBackConv'
            if rid == 'RayanArroyoDefaultBack':
                cond += '\n$id == arroyo score:1000'
            elif rid != 'defaultBackConv':
                cond += '\n$voice == ' + rid.removeprefix('defaultBackConv').lower()
            parts = [f'Reply {i}' for i in range(count)]
            if rid in BACK_MIXED:
                parts[BACK_MIXED[rid]] = BACK_NOD
            self.stock[rid] = dict(
                trigger='DialogOptionSelected',
                conditions=cond,
                script='FireAll PopulateOptions',
                options='',
                text='\nOR\n'.join(parts),
            )

    def test_distinct_reply_keys_and_mixed_branches(self) -> None:
        keys = verify_back_replies(self.old, self.stock, self.stock, set())
        self.assertEqual(len(keys), 11)
        self.assertEqual(sum(BACK_REPLIES.values()), 37)
        self.assertTrue(
            {
                'rules.csv#defaultBackConvFaithful$text',
                'rules.csv#defaultBackConvPather$text',
            }
            <= keys
        )
        with self.assertRaises(ExportRejected):
            verify_back_replies(self.old, self.stock, self.stock, keys)
        other = self.old | {'legacy': dict(text='Reply 0', script='', options='')}
        with self.assertRaises(ExportRejected):
            verify_back_replies(other, self.stock, self.stock, set())

    def test_rejects_route_and_alternative_drift(self) -> None:
        for rid, field, value in (
            ('defaultBackConv', 'text', 'Reply 0\nOR\nReply 1\nOR\nReply 2'),
            ('defaultBackConvSpacer', 'text', 'Reply 0\nOR\n'),
            ('defaultBackConvAristo', 'conditions', '$option == defaultBackConv'),
            (
                'RayanArroyoDefaultBack',
                'conditions',
                '$option == defaultBackConv\n$id == arroyo',
            ),
            ('defaultBackConvPather', 'script', 'FireBest PopulateOptions'),
            ('InesisZGRhubBack', 'options', 'defaultBack:Back'),
        ):
            changed = deepcopy(self.stock)
            changed[rid][field] = value
            with self.subTest(rid=rid), self.assertRaises(ExportRejected):
                verify_back_replies(self.old, changed, changed, set())
        changed = deepcopy(self.stock)
        changed['defaultBackConvSpacer']['text'] += '!'
        with self.assertRaises(ExportRejected):
            verify_back_replies(self.old, self.stock, changed, set())


class TestExportRc9NewRuleTerms(unittest.TestCase):
    def setUp(self) -> None:
        self.stock: dict[str, dict[str, str]] = {}
        for names, trigger, conditions in (
            (RELATIONSHIP, 'RelationshipLevelDesc', '$faction.id == diktat_achilles'),
            (SUPPORT, 'RelLevelMoreDescription', '$global.sdse_achillesWon'),
            (TURN_IN, 'AiCoreResponse', '$faction.id == luddic_path'),
        ):
            for rid in names:
                self.stock[rid] = {
                    'trigger': TURN_IN.get(rid, trigger),
                    'conditions': conditions,
                    'text': 'Draft body',
                    'script': 'FireAll Internal',
                    'options': '5:unapproved:Do not export',
                }
        for rid, option in OPENINGS.items():
            self.stock[rid] = {
                'trigger': 'AddNewGameChoices',
                'conditions': '$extendedMode',
                'script': f'SetTooltip {option} "Visible tooltip"',
                'options': f'5:{option}:Visible label',
                'text': 'Do not export',
            }
        for rid, (trigger, fields) in FLEET_ENTRIES.items():
            self.stock[rid] = dict(
                trigger=trigger,
                conditions='',
                text='Fleet display body' if 'text' in fields else '',
                options='\n'.join(
                    f'{option}:Label' for option in SUPPORT_FLEET_OPTIONS.get(rid, ())
                ),
                script='',
            )
        for rid, option in SUPPORT_FLEET_TOOLTIPS.items():
            self.stock[rid]['script'] = (
                f'SetEnabled {option} false\nSetTooltip {option} "Visible reason"'
            )
        for rid, commands in FLEET_DISPATCH.items():
            self.stock.setdefault(
                rid, dict(trigger='DialogOptionSelected', conditions='')
            )
            self.stock[rid]['script'] = '\n'.join(commands)
        self.stock[SURVEY] = dict(
            trigger='CheckNoColonization',
            conditions='$tag:noColonization',
            script='RemoveOption surveyPerform',
            text='A colony cannot be established here.',
        )
        self.stock['surveyAddOptionPerformedAlready'] = dict(
            trigger='PopulateOptions',
            conditions='$market.isSurveyed',
            script='FireBest CheckNoColonization',
        )

        def retire(
            rid: str,
            trigger: str,
            script: str = '',
            options: str = '',
            conditions: str = '',
            text: str = '',
        ) -> None:
            self.stock[rid] = dict(
                trigger=trigger,
                conditions=conditions,
                script=script,
                options=options,
                text=text,
            )

        retire(
            'BeginRetirement',
            'BeginRetirement',
            'FireAll MostLuddicEthosRefresh\nSetTooltip retire_gracefully "Rest."\n'
            'SetTooltip retire_NO:"Not yet."',
            'retire_gracefully:Retire gracefully\nretire_NO:Postpone',
            'FireAll BeginRetirementCheck',
            'Retirement begins.',
        )
        retire(
            'BeginRetirementOptional',
            'BeginRetirementOptional',
            '$fromHistorian = true\nHideVisual\nFireAll RetireOptions',
            text='Optional retirement begins.',
        )
        retire(
            'retire_gracefullySel',
            'DialogOptionSelected',
            'FireAll RetireOptions',
            conditions='$option == retire_gracefully',
            text='Choose a retirement destination.',
        )
        retire(
            'retire_NOSel',
            'DialogOptionSelected',
            'SetTooltip retire_NOConfirm "Think again."',
            'retire_NOConfirm:Postpone after all\nretire_gracefully:Reconsider',
            '$option == retire_NO',
            'There is still time.',
        )
        for suffix, destination in RETIRE_DESTINATIONS.items():
            option = f'retire_opt{destination}'
            retire(
                f'retire_option{suffix}',
                'RetireOptions',
                f'SetTooltip {option} "Destination details."',
                f'{option}:Choose destination',
            )
            retire(
                f'Retire{destination}Sel',
                'DialogOptionSelected',
                options=''
                if destination == 'Coatl'
                else 'retire_gracefullyConfirm:Continue',
                conditions=f'$option == {option}',
                text='Destination selected.',
            )
        for suffix, conditions in (
            ('NoCydonia', '!$fromHistorian\n$player.metCydonia'),
            ('No', '!$fromHistorian\n!$player.metCydonia'),
        ):
            retire(
                f'retire_option{suffix}',
                'RetireOptions',
                'SetTooltip retire_NO:"Not yet."',
                'retire_NO:Postpone',
                conditions,
            )
        retire(
            'retire_optionNoHistorian',
            'RetireOptions',
            options='retire_neverMind:Return',
            conditions='$fromHistorian',
        )
        for rid, (trigger, cond, script) in (
            ARROYO_INESIS_DISPATCH | ZGR_ROUTES | SDTU_ROUTES
        ).items():
            self.stock[rid] = dict(
                trigger=trigger,
                conditions=cond,
                script=script,
                text='',
                options='',
            )
        for rid, (
            trigger,
            cond,
            script,
            columns,
            option_ids,
        ) in DIALOG_ENTRIES.items():
            col_set = set(columns.split())
            self.stock[rid] = dict(
                trigger=trigger,
                conditions=cond,
                script=script,
                text=f'Display body for {rid}' if 'text' in col_set else '',
                options='\n'.join(
                    f'{opt}:"Unique option {rid} {opt}"' for opt in option_ids
                )
                if option_ids
                else '',
            )
        for rid, (trigger, gate, targets) in SDTU_TOOLTIPS.items():
            self.stock[rid] = dict(
                trigger=trigger,
                conditions=SD_COMMISSION,
                text='',
                options='',
                script='\n'.join(
                    f'SetTooltip {opt} "Hint for {opt}"' for _, opt in targets
                ),
            )
            for publisher, opt in targets:
                self.stock[publisher] = dict(
                    trigger=trigger, conditions=gate, options=f'{opt}:Choice'
                )
        self.stock['sdtuNewsEndOptionsSD']['options'] = (
            'sdtu_returnNewsEndGlory:Glory\nsdtu_returnNewsEndLoyal:Loyal\nsdtu_returnNewsEndHull:Hull'
        )
        self.stock['sdtuNewsEndGlory']['options'] = 'sdtu_returnNewsEnd:Continue'
        self.stock['sdtuCadenAgentAsks']['options'] = (
            'sdtu_cadenMacFreelancer1:Freelancer'
        )
        self.stock['sdtuPostCadenSDcom']['options'] = 'sdtu_postCaden2:Continue'
        common = (
            'sdtu_postCadenInt2:Talk\nsdtu_postCadenIntNotCheap:Cost\n'
            'sdtu_postCadenIntBegPlease:Beg'
        )
        self.stock['sdtuPostCadenInterruptionOptsA']['options'] = common
        self.stock['sdtuPostCadenInterruptionOptsB']['options'] = (
            'sdtu_postCadenInt2sd:Serve\n' + common
        )
        self.stock['sdtuPostCadenInt2'] = dict(
            trigger='DialogOptionSelected', conditions='$option == sdtu_postCadenInt2'
        )
        self.stock['ZGRstartPitch8respA']['options'] = 'zgr_makePitch9a:Ask'
        self.stock['InesisTechTurnInResponseDefault']['text'] = '\nOR\n'.join(
            f'Repeat response {i}' for i in range(7)
        )
        self.stock['InesisOfferContact'] = dict(
            trigger='PopulateOptions',
            conditions='$id == faro_inesis\n$didFirstSale\n!$offeredContactStatus',
            script='$option = inesis_offerContactStart 0\n'
            'FireBest DialogOptionSelected',
            options='',
            text='',
        )
        self.stock['gaDHOjustFoundArray4'] = dict(
            trigger='DialogOptionSelected',
            conditions='$option == gaDHO_justFoundArray4',
            options=dho.CHOICE + ':Coordinates',
        )
        for rid, condition in dho.ROUTES.items():
            self.stock[rid] = dict(
                trigger='DialogOptionSelected',
                conditions=condition,
                script=dho.SOURCE,
                text='Array result ' + rid,
                options='gaDHO_justFoundArrayEndAbyss:Visit the coordinates',
            )
        self.stock[dho.ALT]['options'] += '\ngaDHO_justFoundArrayEndElek:Ask again'
        self.current = deepcopy(self.stock)

    def test_only_approved_fields(self) -> None:
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertEqual(152, len(keys))
        self.assertEqual(76, sum(k.endswith('$text') for k in keys))
        self.assertEqual(30, sum(k.endswith('$script') for k in keys))
        self.assertEqual(46, sum(k.endswith('$options') for k in keys))
        self.assertNotIn(f'rules.csv#{RELATIONSHIP[0]}$script', keys)
        self.assertNotIn('rules.csv#CallSupportFleetPickSize1$script', keys)
        self.assertNotIn('rules.csv#csf_supplyFleetSel$script', keys)
        self.assertIn('rules.csv#cob_disableSupport$script', keys)
        self.assertIn('rules.csv#retire_optionOwn$script', keys)
        self.assertIn('rules.csv#RetireCoatlSel$text', keys)
        self.assertNotIn('rules.csv#RetireGileadSel$options', keys)
        self.assertNotIn('rules.csv#retire_optionNo$script', keys)
        self.assertNotIn('rules.csv#retire_optionNoCydonia$script', keys)
        self.assertNotIn('rules.csv#BeginRetirementOptional$script', keys)
        self.assertIn('rules.csv#ArroyoAskAboutInesis$options', keys)
        self.assertNotIn('rules.csv#ArroyoAskAboutInesis1$script', keys)
        self.assertNotIn('rules.csv#ArroyoAskAboutInesis2b2$script', keys)
        self.assertNotIn('rules.csv#ArroyoAskAboutInesis3$script', keys)

    def test_book_scripts_only_admit_confirmed_new_display(self) -> None:
        rid = 'andradaOfficeBook'
        control = '$askedServeAndrada = true 1'
        key = f'rules.csv#{rid}$script'
        new_key = f'rules.csv#{book.TARGET_RULE_ID}$script'
        prior: dict[str, object] = dict(
            key=key, original=control, translation=control, stage=5
        )
        old = {
            rid: dict(
                trigger='DialogOptionSelected',
                conditions='$option == andradaOffice_book',
                script=control,
                text='',
                options='',
            )
        }
        stock = deepcopy(book.WITNESS_CONTROLS)
        stock['andradaOfficeServe2'] = dict(
            trigger='DialogOptionSelected',
            conditions='$option == andradaOffice_serve2\n!$player.gotAndradaBook',
            options='andradaOffice_book:Continue',
        )
        current = deepcopy(stock)
        current['andradaOfficeServe2']['options'] = 'andradaOffice_book:继续'
        current[book.TARGET_RULE_ID]['text'] = book.CHINESE_TEXT
        approved = verify_book_scripts(old, old, stock, current, [prior])
        self.assertEqual(approved, {key, new_key})
        self.assertEqual(
            len(approved | verify_keys({}, self.stock, self.current, set())), 154
        )
        for entries in (
            [],
            [prior, prior],
            [prior | {'translation': '旧译'}],
            [prior | {'original': 'other'}],
            [prior | {'stage': 0}],
            [prior, prior | {'key': new_key}],
        ):
            with self.subTest(entries=entries), self.assertRaises(ExportRejected):
                verify_book_scripts(old, old, stock, current, entries)
        for name, field in (
            ('andradaOfficeServe2', 'options'),
            (rid, 'script'),
            (rid, 'options'),
            (book.SOURCE_RULE_ID, 'conditions'),
            (book.TARGET_RULE_ID, 'script'),
        ):
            altered = deepcopy(current)
            altered[name][field] += ' bad'
            with (
                self.subTest(name=name, field=field),
                self.assertRaises(ExportRejected),
            ):
                verify_book_scripts(old, old, stock, altered, [prior])
        for script in (
            'AddTextSmall "Pledged to study the wisdom of Philip Andrada" bad',
            stock[rid]['script'].splitlines()[1],
        ):
            other = old | {'other': dict(script=script, options='', text='')}
            with self.assertRaises(ExportRejected):
                verify_book_scripts(other, old, stock, current, [prior])
        for changed in (
            {rid: old[rid] | {'script': 'other'}},
            old | {book.TARGET_RULE_ID: old[rid]},
        ):
            with self.assertRaises(ExportRejected):
                verify_book_scripts(old, changed, stock, current, [prior])

    def test_array_choices_exclude_old_label_and_scripts(self) -> None:
        for rid in dho.ROUTES:
            self.current[rid]['script'] = dho.TRANSLATION
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertEqual(
            {key for key in keys if key.startswith('rules.csv#gaDHO')},
            {
                f'rules.csv#{dho.ALT}$text',
                f'rules.csv#{dho.ALT2}$text',
                f'rules.csv#{dho.ALT2}$options',
            },
        )
        for rid, col, value in [
            (dho.ALT, 'script', dho.SOURCE),
            (dho.ALT2, 'conditions', dho.CONDITION),
            (dho.ALT, 'options', 'bad:Route'),
            ('gaDHOjustFoundArray4', 'options', 'bad:Route'),
        ]:
            with self.subTest(rid=rid, col=col), self.assertRaises(ExportRejected):
                current = deepcopy(self.current)
                current[rid][col] = value
                verify_keys({}, self.stock, current, set())
        for col in ('text', 'options'):
            old = dict(text='', options='', script='')
            old[col] = self.stock[dho.ALT2][col]
            with self.assertRaisesRegex(ExportRejected, 'RC8 同源'):
                verify_keys({'other': old}, self.stock, self.current, set())

    def test_array_followup_requires_exact_mixed_cell_and_translated_continue(
        self,
    ) -> None:
        target = followup.CONTINUE_TARGET_ID
        old = {
            dho.SOURCE_ID: dict(
                text='',
                script='',
                options=followup.WITNESS_CONTROLS[dho.ALT]['options'].splitlines()[0],
            )
        }
        stock = deepcopy(followup.WITNESS_CONTROLS)
        stock['gaDHOjustFoundArray2'] = dict(
            trigger='DialogOptionSelected',
            conditions='$option == gaDHO_justFoundArray2',
            options='gaDHO_justFoundArray3:Ask',
        )
        stock[target]['text'] = 'You met Elek and rejected his offer.'
        for rid in (target, followup.CONTINUE_SOURCE_ID):
            stock[rid]['options'] = 'gaDHO_justFoundArray3e2:Continue'
        current = deepcopy(stock)
        for rid in (target, followup.CONTINUE_SOURCE_ID):
            current[rid]['options'] = 'gaDHO_justFoundArray3e2:继续'
        expected = {f'rules.csv#{target}$text', f'rules.csv#{dho.ALT}$options'}
        self.assertEqual(verify_array_followup(old, stock, current, set()), expected)
        for rid, col in (
            (target, 'options'),
            (target, 'text'),
            (dho.ALT, 'options'),
            ('gaDHOjustFoundArray2', 'conditions'),
            ('gaDHOjustFoundArray3e2', 'script'),
        ):
            broken = deepcopy(current)
            broken[rid][col] += '!'
            with self.subTest(rid=rid, col=col), self.assertRaises(ExportRejected):
                verify_array_followup(old, stock, broken, set())
        with self.assertRaises(ExportRejected):
            verify_array_followup(old, stock, current, expected)
        for text in (
            stock[target]['text'],
            stock[dho.ALT]['options'].splitlines()[1].partition(':')[2],
        ):
            with self.assertRaises(ExportRejected):
                verify_array_followup(
                    old | {'other': dict(text=text, options='', script='')},
                    stock,
                    current,
                    set(),
                )

    def test_refuses_legacy_or_existing_key(self) -> None:
        rid = RELATIONSHIP[0]
        with self.assertRaisesRegex(ExportRejected, 'RC8 已存在'):
            verify_keys({rid: self.stock[rid]}, self.stock, self.current, set())
        with self.assertRaisesRegex(ExportRejected, '已在项目词条中'):
            verify_keys({}, self.stock, self.current, {f'rules.csv#{rid}$text'})

    def test_drift_in_current_or_added_command_is_rejected(self) -> None:
        rid = next(iter(OPENINGS))
        self.current[rid]['options'] += ' (changed)'
        with self.assertRaisesRegex(ExportRejected, '现行隔离层'):
            verify_keys({}, self.stock, self.current, set())
        self.stock[rid]['script'] += '\nFireAll Internal'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '显示脚本不匹配'):
            verify_keys({}, self.stock, self.current, set())

    def test_fleet_route_and_option_identity(self) -> None:
        self.stock['cob_supportSel']['script'] = 'FireBest OtherBucket'
        with self.assertRaisesRegex(ExportRejected, '舰队支援派发路由'):
            verify_keys({}, self.stock, self.current, set())
        self.stock = deepcopy(self.current)
        self.stock['CallSupportFleetPickSize1']['options'] = 'csf_wrong:Wrong'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '舰队支援选项 ID'):
            verify_keys({}, self.stock, self.current, set())

    def test_survey_text_requires_dispatch(self) -> None:
        self.stock['surveyAddOptionPerformedAlready']['script'] = 'FireBest OtherBucket'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '已勘探行星菜单'):
            verify_keys({}, self.stock, self.current, set())

    def test_fleet_tooltip_rejects_added_action(self) -> None:
        self.stock['cob_disableSupport']['script'] += '\nFireAll OtherBucket'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '禁用与显示提示'):
            verify_keys({}, self.stock, self.current, set())

    def test_fleet_legacy_display_with_other_key_is_not_new(self) -> None:
        for field, value in (
            ('text', ' Fleet  display body '),
            ('options', 'oldOption:Label'),
            ('script', 'SetTooltip oldOption "Visible reason"'),
        ):
            with self.subTest(field=field):
                row = dict(text='', options='', script='')
                row[field] = value
                with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
                    verify_keys({'oldRule': row}, self.stock, self.current, set())

    def test_retirement_source_and_routes(self) -> None:
        old = {'legacy': dict(text='', script='', options='old:Continue')}
        verify_keys(old, self.stock, self.current, set())
        old['legacy']['script'] = 'SetTooltip old "Destination details."'
        with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
            verify_keys(old, self.stock, self.current, set())
        for rid, field, changed in (
            ('BeginRetirementOptional', 'script', '$fromHistorian = true'),
            ('retire_optionOwn', 'options', 'other:Choose destination'),
            ('retire_optionOwn', 'script', 'SetTooltip other "Destination details."'),
            ('RetireColonySel', 'conditions', '$option == different'),
        ):
            with self.subTest(rule=rid, field=field):
                stock = deepcopy(self.stock)
                stock[rid][field] = changed
                with self.assertRaisesRegex(ExportRejected, '退役对话显示入口'):
                    verify_keys({}, stock, deepcopy(stock), set())

    def test_sdtu_commission_routes_and_mixed_options(self) -> None:
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertEqual(
            {k for k in keys if k.startswith('rules.csv#sdtu')},
            {
                'rules.csv#sdtuCadenMacFreelancer1sd$text',
                'rules.csv#sdtuPostCadenNoTrustOptsF$options',
                'rules.csv#sdtuPostCadenSDcom$text',
                'rules.csv#sdtuPostCadenInt2sd$text',
                'rules.csv#sdtuNewsEndGlory$text',
                'rules.csv#sdtuHyderTalkRound2CheckA$script',
                'rules.csv#sdtuCadenDemandOptSDcom$script',
            },
        )
        for rid, field, value in (
            ('sdtuHyderTalkRound2CheckA', 'script', 'FireAll PopulateOptions'),
            ('sdtuCadenDemandOptA', 'options', 'other:Caption'),
            ('sdtuNewsEndOptionsSD', 'options', 'other:Changed'),
            ('sdtuCadenAgentAsks', 'options', 'other:Ask'),
            (
                'sdtuCadenMacFreelancer1sd',
                'conditions',
                '$option == sdtu_cadenMacFreelancer1',
            ),
            ('sdtuPostCadenNoTrustOptsF', 'conditions', ''),
            ('sdtuPostCadenSDcom', 'script', '$hate++'),
            (
                'sdtuPostCadenInterruptionOptsB',
                'options',
                self.stock['sdtuPostCadenInterruptionOptsA']['options'],
            ),
            ('sdtuPostCadenInt2', 'conditions', '$option == other'),
        ):
            with self.subTest(rid=rid):
                stock = deepcopy(self.stock)
                stock[rid][field] = value
                with self.assertRaisesRegex(ExportRejected, 'SDTU'):
                    verify_keys({}, stock, deepcopy(stock), set())
        old = dict(
            text='',
            script='',
            options='renamed:'
            + self.stock['sdtuPostCadenNoTrustOptsF']['options'].split(':', 1)[1],
        )
        with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
            verify_keys({'legacy': old}, self.stock, self.current, set())

        old = dict(
            text='',
            options='',
            script='SetTooltip old "Hint for sdtu_hyderTalk2ToMacario"',
        )
        with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
            verify_keys({'old_hint': old}, self.stock, self.current, set())

    def test_zgr_new_bodies_exclude_the_reused_option(self) -> None:
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertIn('rules.csv#ZGRtechReturnDisableOMKIcheck$text', keys)
        self.assertIn('rules.csv#ZGRstartPitch9aNoThreat$text', keys)
        self.assertNotIn('rules.csv#ZGRtechReturnDisableOMKIcheck$options', keys)
        for rid, field, value in (
            ('ZGRtechReturnAgain', 'script', 'FireAll ZGRdisableTurnInTech'),
            ('ZGRstartPitch8respA', 'options', 'other:Ask'),
            ('ZGRtechReturnDisableOMKIcheck', 'options', 'zgr_makePitch9OMKIbuy:Buy'),
            ('ZGRstartPitch9aNoThreat', 'conditions', '$option == zgr_makePitch9a'),
        ):
            with self.subTest(rid=rid):
                stock = deepcopy(self.stock)
                stock[rid][field] = value
                with self.assertRaisesRegex(ExportRejected, 'ZGR'):
                    verify_keys({}, stock, deepcopy(stock), set())
        old = dict(
            text='Display body for ZGRstartPitch9aNoThreat', script='', options=''
        )
        with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
            verify_keys({'legacy': old}, self.stock, self.current, set())

    def test_inesis_intro_and_turn_in_routes(self) -> None:
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertNotIn('rules.csv#InesisZGRhubTurnIn$options', keys)
        self.assertNotIn('rules.csv#InesisOfferContactStart$options', keys)
        self.assertIn('rules.csv#InesisOfferContactStart$text', keys)
        self.assertNotIn('rules.csv#InesisAskWhatDoSel$script', keys)
        self.assertIn('rules.csv#InesisAskWhatDo2bNoZGR$text', keys)
        self.assertIn('rules.csv#InesisTechTurnInResponseThreat$text', keys)
        for rid, field, value in (
            ('InesisOfferContact', 'conditions', '$id == faro_inesis'),
            ('InesisOfferContactStart', 'options', 'other:Ask'),
            ('InesisTechTurnInResponseDefault', 'text', 'Only one response'),
            ('InesisAskWhatDoOpt', 'options', '51:inesis_askWhatDo:Ask'),
            ('InesisAskWhatDo2aNoZGR', 'conditions', '$option == inesis_askWhatDo2a'),
            ('SD7SInesisFromTTcontactSel', 'script', 'FireAll PopulateOptions'),
            ('InesisTechTurnInResponseMonster', 'trigger', 'Other'),
            ('InesisZGRhubAutoExit', 'conditions', 'ZGRTurnIn playerHasSellableItems'),
        ):
            with self.subTest(rid=rid):
                stock = deepcopy(self.stock)
                stock[rid][field] = value
                with self.assertRaisesRegex(ExportRejected, 'Inesis 对话'):
                    verify_keys({}, stock, deepcopy(stock), set())
        for text in (
            'Display body for InesisAskWhatDo2a',
            'Other\nOR\nRepeat response 6',
        ):
            legacy = dict(text=text, script='', options='')
            with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
                verify_keys({'other': legacy}, self.stock, self.current, set())

    def test_arroyo_inesis_source_and_routes(self) -> None:
        old = {
            'legacy': dict(
                text='Display body for ArroyoAskAboutInesis1',
                script='',
                options='',
            )
        }
        with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
            verify_keys(old, self.stock, self.current, set())
        old = {
            'legacy': dict(
                text='',
                script='',
                options='old:"Unique option ArroyoAskAboutInesis '
                'arroyo_askAboutInesis1"',
            )
        }
        with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
            verify_keys(old, self.stock, self.current, set())
        for rid, field, changed in (
            ('ArroyoAskAboutInesis1', 'script', '$askedAboutFaroInesis = false'),
            ('ArroyoAskAboutInesis', 'options', 'other:"I would like to ask."'),
            ('ArroyoAskAboutInesis3', 'conditions', '$option == other'),
        ):
            with self.subTest(rule=rid, field=field):
                stock = deepcopy(self.stock)
                stock[rid][field] = changed
                with self.assertRaisesRegex(ExportRejected, 'Arroyo 询问 Inesis'):
                    verify_keys({}, stock, deepcopy(stock), set())
        stock = deepcopy(self.stock)
        stock['RayanArroyoDefaultBack']['conditions'] = (
            '!$option == defaultBackConv\n$id == arroyo score:1000'
        )
        with self.assertRaisesRegex(ExportRejected, '上游派发路由'):
            verify_keys({}, stock, deepcopy(stock), set())
        stock = deepcopy(self.stock)
        stock['RayanArroyoDefaultGreeting']['script'] = 'ShowPersonVisual'
        with self.assertRaisesRegex(ExportRejected, '上游派发路由'):
            verify_keys({}, stock, deepcopy(stock), set())


if __name__ == '__main__':
    unittest.main()

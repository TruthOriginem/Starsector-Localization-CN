"""Isolated unit and negative-control tests for rc9_text_reorder."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import reconcile
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rc9_story_option_scripts.guards import load_manifest
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows

from . import guards
from .replay import replay

REPLAY_ENV = (
    'RC9_TEXT_REORDER_BASE',
    'RC9_TEXT_REORDER_STOCK',
    'RC9_TEXT_REORDER_INVENTORY',
)

SYNTH_STOCK_TEXTS: dict[str, str] = {
    'abyssalLight_dwellerContSel': (
        '"$PlayerSirOrMadam!" Sensors strained. "$ShipOrFleet drive bubble in red."'
    ),
    'TTmarketWeirdModsOutro2a': (
        '"Not needed," $heOrShe says.\n\n"Welcome to $marketName."\n\n'
        '$HeOrShe cuts the link.'
    ),
    'TTmarketWeirdModsOutro2c': '$HeOrShe cuts the link quickly.',
    'TTpatrolWeirdMods0': (
        'The $post halts $hisOrHer greeting.\n\n$HisOrHer eyes dart to $playerLastName.'
    ),
    'BFFIstationTalk2sedge': (
        '$HisOrHer eyes narrow.\n\n"Forgive me," $hisOrHer tone softens. '
    ),
    'BFFIstationTalk2sedgeZ': (
        '$HisOrHer eyes narrow.\n\n"Forgive me," $hisOrHer tone softens. '
    ),
    'CMSNResignAskToConfirm_default': (
        '"Are you sure? $TheFaction needs people it can rely on."'
    ),
    'gaFCFikenhildBotherVIPoptDsel': ('"A joker." $HeOrShe narrows $hisOrHer eyes.'),
    'gaFCFikenhildBotherQM2': (
        '$HeOrShe blinks.\n\nAfter a moment $heOrShe glances at you.'
    ),
    'gaFCarchonAskDemarchonAgainNo': (
        '"We discussed this," $heOrShe says.\n\n"I have a meeting." '
        '$HeOrShe looks aside.'
    ),
    'gaFCarchonAskDemOptsCsel2b': ('$HeOrShe frowns.\n\n$HisOrHer eyes glide away.'),
    'gaFCarchBeatReynard': ('$HeOrShe pauses.\n\n"So we all thought," $heOrShe says.'),
    'postGAFCretiredArchonPL1': (
        '"Yes." $HeOrShe waits.\n\n$HeOrShe shrugs.\n\n'
        '"They won," $heOrShe says, shaking $hisOrHer head.'
    ),
    'gaPZ_adminAstraia7': (
        '"Calls to make." $HeOrShe smiles.\n\nAnd with that, $heOrShe closes.'
    ),
    'gaPZ_rkAgree': (
        '"Chosen," $heOrShe says.\n\n$HeOrShe looks away.\n\n$HisOrHer face fades.'
    ),
    'gaPZmercOpenComm': ('"$PlayerName," $heOrShe says.\n\n$HeOrShe switches off.'),
    'gaCOPatherOpenCommAfter': (
        '\udc93Defiler!\udc94 $heOrShe spits.\n\nYou don\udc92t need it.'
    ),
    'gaProbeDenyAid': ('You tell $himOrHer no.\n\n"Void," $heOrShe says.'),
    'gaProbeScavCommBefore': '"Greetings," $heOrShe says.',
    'gaProbeConfront': (
        '$HeOrShe looks shocked. $heOrShe swallows.\n\n"Ours," $heOrShe stammers.'
    ),
    'gaProbeConfrontAfter': '$HeOrShe looks shocked. $heOrShe swallows.',
    'gaProbeConfrontAfter3': ('Defeated, $heOrShe turns.\n\n$HeOrShe signs off.'),
    'gaVIPPirateOpenComm': (
        '"Hurry?" $heOrShe says. $HeOrShe leans in.\n\n$HeOrShe smiles.'
    ),
    'gaVIPReturnToHubGoHostile': (
        'Finally, the dam breaks. $heOrShe roars with anger.'
    ),
    'gaVIPConMerc': ('As $heOrShe said.\n\n$HeOrShe gives a small salute.'),
    'gaBAPirateAccept1': '"At once," $heOrShe turns away.',
    'gaBAPirateAccept2': '"Wonderful!" $heOrShe says.',
    'gaBAPirateBluff': ('$HeOrShe looks confused, then $heOrShe joins in.'),
    'ttwi_accept': '"Fruitful dealings," $heOrShe says.',
    'RSOMofferTextContact2': (
        'Smile on $hisOrHer face.\n\n$HeOrShe looks as $heOrShe imagines.'
    ),
    'fwt_acceptSelPay': (
        'The $faction $personRank smiles as $heOrShe pays $playerName.'
    ),
    'fwtAcceptPirates': (
        '"$fwt_itOrThem to me?" $heOrShe mutters.\n\n'
        '$heOrShe looks away, "why back in-"'
    ),
    'fwtOpenCommPatherAggroNoPay': (
        '$faction $rank speaks of $entity.fwt_theThing. '
        '"Fanatic," $heOrShe says, destroy $entity.fwt_TheThing.'
    ),
    'fwt_acceptPather': (
        '$rank accepts $hisOrHer terms and $fwt_theThing.\n\n'
        '"Now," $heOrShe closes $hisOrHer eyes.'
    ),
    'fwt_acceptTriTach': (
        '$rank confirms. $HisOrHer arms raised, $hisOrHer face bright.\n\n'
        '"Soon," $heOrShe says.'
    ),
    'ttContactBribeRep500kAccept': (
        '$HeOrShe nods, $heOrShe looks grim.\n\n"Behave, $playerName."'
    ),
    'ttContactBribeRep1mAccept': (
        '$HeOrShe nods, $heOrShe looks grim.\n\n"Behave well, $playerName."'
    ),
    'sdPunExCommsHostile': ('The $Post looks upon you.\n\n"Hailing $PlayerName."'),
}

SYNTH_LOC_TEXTS: dict[str, str] = {
    'abyssalLight_dwellerContSel': (
        '"$PlayerSirOrMadam！" 传感器紧张。"$shipOrFleet驱动泡红区。"'
    ),
    'TTmarketWeirdModsOutro2a': (
        '"不必，" $heOrShe说道。\n\n"欢迎来到 $marketName。"\n\n$heOrShe切断链接。'
    ),
    'TTmarketWeirdModsOutro2c': '$heOrShe迅速切断链接。',
    'TTpatrolWeirdMods0': (
        '$post 停下$hisOrHer问候。\n\n$hisOrHer目光扫向 $playerLastName。'
    ),
    'BFFIstationTalk2sedge': ('$HisOrHer眯起双眼。\n\n"宽恕，" $HisOrHer语气缓和。'),
    'BFFIstationTalk2sedgeZ': ('$HisOrHer眯起双眼。\n\n"宽恕，" $HisOrHer语气缓和。'),
    'CMSNResignAskToConfirm_default': ('"确定吗？$theFaction 信赖可靠的人。"'),
    'gaFCFikenhildBotherVIPoptDsel': ('"小丑。" $heOrShe眯起$hisOrHer眼睛。'),
    'gaFCFikenhildBotherQM2': ('$heOrShe眨眼。\n\n片刻后，$heOrShe瞥向你。'),
    'gaFCarchonAskDemarchonAgainNo': (
        '"谈过了，" $heOrShe说道。\n\n"我有会。" $heOrShe看向一旁。'
    ),
    'gaFCarchonAskDemOptsCsel2b': ('$heOrShe皱眉。\n\n$hisOrHer目光游离。'),
    'gaFCarchBeatReynard': ('$heOrShe停顿。\n\n"都这么想，" $heOrShe低声道。'),
    'postGAFCretiredArchonPL1': (
        '"是。" $HeOrShe停顿。\n\n$heOrShe耸肩。\n\n'
        '"他们赢了，" $heOrShe摇了摇$hisOrHer的头。'
    ),
    'gaPZ_adminAstraia7': ('"要打电话。" $heOrShe笑了。\n\n说完，$heOrShe关闭通讯。'),
    'gaPZ_rkAgree': ('"已选，" $heOrShe说。\n\n$heOrShe转开。\n\n$hisOrHer的脸消失。'),
    'gaPZmercOpenComm': ('"$playername，" $heOrShe说。\n\n$HeOrShe关闭通讯。'),
    'gaCOPatherOpenCommAfter': ('"亵渎者！" $HeOrShe吐词。\n\n你不再需要它。'),
    'gaProbeDenyAid': ('你告诉$himOrHer拒绝。\n\n"虚空，" $HeOrShe说。'),
    'gaProbeScavCommBefore': '"你好，" $HeOrShe说。',
    'gaProbeConfront': ('$HeOrShe震惊。$HeOrShe哽咽。\n\n"为了公平，" $HeOrShe结巴。'),
    'gaProbeConfrontAfter': '$HeOrShe震惊。$HeOrShe哽咽。',
    'gaProbeConfrontAfter3': ('败退后，$HeOrShe转身。\n\n$HeOrShe然后签了字。'),
    'gaVIPPirateOpenComm': ('"赶路？" $HeOrShe说。$HeOrShe靠过来。\n\n$HeOrShe笑了。'),
    'gaVIPReturnToHubGoHostile': ('终于，他崩溃了。$HeOrShe正举拳怒吼。'),
    'gaVIPConMerc': ('正如$HeOrShe所说。\n\n$HeOrShe行了个礼。'),
    'gaBAPirateAccept1': '"立即安排，" $HeOrShe转身。',
    'gaBAPirateAccept2': '"太棒了！" $HeOrShe说。',
    'gaBAPirateBluff': ('$HeOrShe起初困惑，随后$HeOrShe跟着笑。'),
    'ttwi_accept': '"合作愉快，" $HeOrShe说。',
    'RSOMofferTextContact2': ('$hisOrHer脸上笑。\n\n$HeOrShe走神，$HeOrShe想象。'),
    'fwt_acceptSelPay': (
        '在$HeOrShe付款时，这位 $faction $personRank 对 $playerName 笑。'
    ),
    'fwtAcceptPirates': (
        '"把 $fwt_itOrThem 给我？" $HeOrShe嘟囔。\n\n$HeOrShe望远，"为什么要回到 ——"'
    ),
    'fwtOpenCommPatherAggroNoPay': (
        '$faction $rank 提到 $entity.fwt_theThing。'
        '"狂热，" $HeOrShe说，毁掉 $entity.fwt_TheThing。'
    ),
    'fwt_acceptPather': (
        '接受$hisOrHer条件后，$rank 交出 $fwt_theThing。\n\n'
        '"现在，" $HeOrShe合上$hisOrHer的眼。'
    ),
    'fwt_acceptTriTach': (
        '$rank 确认。$hisOrHer双臂高举，$hisOrHer脸上愉悦。\n\n"很快，" $HeOrShe说。'
    ),
    'ttContactBribeRep500kAccept': (
        '$HeOrShe点头，$HeOrShe脸色阴沉。\n\n"放乖点，$playerName。"'
    ),
    'ttContactBribeRep1mAccept': (
        '$HeOrShe点头，$HeOrShe脸色阴沉。\n\n"更乖点，$playerName。"'
    ),
    'sdPunExCommsHostile': ('$post 居高临下。\n\n"呼叫 $PlayerName。"'),
}


def _build_tables() -> tuple[
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
]:
    stock: dict[str, dict[str, str]] = {}
    orig: dict[str, dict[str, str]] = {}
    loc: dict[str, dict[str, str]] = {}
    base_ov: dict[str, dict[str, str]] = {}

    for rid, ctrl in guards.WITNESS_NEIGHBOR_CONTROLS.items():
        row = {
            'id': rid,
            'trigger': ctrl.get('trigger', ''),
            'conditions': ctrl.get('conditions', ''),
            'script': ctrl.get('script', ''),
            'text': '',
            'options': '',
            'notes': '',
        }
        stock[rid] = dict(row)
        orig[rid] = dict(row)
        loc[rid] = dict(row)
        base_ov[rid] = dict(row)

    # Unrelated pre-migrated rule to prove we do not pin baseline counts/other fields.
    unrelated = {
        'id': 'unrelatedMigratedRule',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == unrelated_opt',
        'script': '',
        'text': 'Hello there',
        'options': 'cutCommLink:Leave',
        'notes': '',
    }
    stock['unrelatedMigratedRule'] = dict(unrelated)
    orig['unrelatedMigratedRule'] = dict(unrelated)
    loc['unrelatedMigratedRule'] = dict(
        unrelated, text='你好', options='cutCommLink:离开'
    )
    base_ov['unrelatedMigratedRule'] = dict(
        unrelated, text='你好', options='cutCommLink:离开'
    )

    for spec in guards.SPECS:
        rid = spec.rule_id
        ctrl = guards.RULE_CONTROLS[rid]
        s_row = {
            'id': rid,
            'trigger': ctrl['trigger'],
            'conditions': ctrl['conditions'],
            'script': ctrl['script'],
            'text': SYNTH_STOCK_TEXTS[rid],
            'options': (
                'TTmarket_weirdModsFakeCutOut:Cut the link'
                if rid in ('TTmarketWeirdModsOutro2a', 'TTmarketWeirdModsOutro2c')
                else ''
            ),
            'notes': '',
        }
        o_row = dict(s_row)
        if rid == 'abyssalLight_dwellerContSel':
            o_row['conditions'] = '$option == abyssalLight_dwellerCont'
        elif rid in ('TTmarketWeirdModsOutro2a', 'TTmarketWeirdModsOutro2c'):
            o_row['options'] = 'cutCommLink:Cut the link'
        elif rid == 'ttContactBribeRep500kAccept':
            o_row['script'] = (
                'AddRemoveCommodity credits -500000 true\n'
                'AdjustRep $personFaction.id INHOSPITABLE 50\n'
                '$global.didTTrepBribe++'
            )
        elif rid == 'ttContactBribeRep1mAccept':
            o_row['script'] = (
                'AddRemoveCommodity credits -1000000 true\n'
                'AdjustRep $personFaction.id INHOSPITABLE 50\n'
                '$global.didTTrepBribe++'
            )

        l_row = dict(o_row)
        l_row['text'] = SYNTH_LOC_TEXTS[rid]
        if rid in ('TTmarketWeirdModsOutro2a', 'TTmarketWeirdModsOutro2c'):
            l_row['options'] = 'cutCommLink:切断链接'

        b_row = dict(s_row)
        if rid in ('TTmarketWeirdModsOutro2a', 'TTmarketWeirdModsOutro2c'):
            b_row['options'] = 'TTmarket_weirdModsFakeCutOut:切断链接'

        stock[rid] = s_row
        orig[rid] = o_row
        loc[rid] = l_row
        base_ov[rid] = b_row

    return orig, loc, stock, base_ov


def _encode_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    cols = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer.writerow(cols)
    for row in rows.values():
        writer.writerow([row[col] for col in cols])
    return buf.getvalue()


def _make_inventory(
    stock: dict[str, dict[str, str]],
    loc: dict[str, dict[str, str]],
) -> list[list[str]]:
    by_idx = {s.index: s for s in guards.SPECS}
    max_idx = max(by_idx)
    entries: list[list[str]] = [
        [
            'csv',
            RULES,
            'rules.csv#unrelatedMigratedRule$text',
            'same_key_same_source_candidate',
            'Hello there',
            '你好',
            'Hello there',
        ],
        [
            'csv',
            RULES,
            'rules.csv#unrelatedMigratedRule$options',
            'same_key_same_source_candidate',
            'cutCommLink:Leave',
            'cutCommLink:离开',
            'cutCommLink:Leave',
        ],
    ]
    for idx in range(2, max_idx + 1):
        spec = by_idx.get(idx)
        if spec is None:
            entries.append(
                [
                    'csv',
                    RULES,
                    f'rules.csv#pad_{idx}$text',
                    'same_key_same_source_candidate',
                    'A',
                    '甲',
                    'A',
                ]
            )
            continue
        norm_src = guards._normalize_inventory_source(stock[spec.rule_id]['text'])
        entries.append(
            [
                'csv',
                RULES,
                spec.key_str,
                'same_key_same_source_candidate',
                norm_src,
                loc[spec.rule_id]['text'],
                norm_src,
            ]
        )
    for opt_rid in ('TTmarketWeirdModsOutro2a', 'TTmarketWeirdModsOutro2c'):
        entries.append(
            [
                'csv',
                RULES,
                f'rules.csv#{opt_rid}$options',
                'same_key_same_source_candidate',
                'cutCommLink:Cut the link',
                'cutCommLink:切断链接',
                'TTmarket_weirdModsFakeCutOut:Cut the link',
            ]
        )
    return entries


def _write_csv(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode('utf-8', 'surrogateescape'))


class Rc9TextReorderTest(unittest.TestCase):
    def test_specs_partition_and_held_reasons(self) -> None:
        self.assertEqual(len(guards.SPECS), 38)
        self.assertEqual(len(guards.APPROVED_SPECS), 32)
        self.assertEqual(len(guards.HELD_SPECS), 6)
        indexes = [s.index for s in guards.SPECS]
        self.assertEqual(indexes, sorted(set(indexes)))
        self.assertEqual(
            set(guards.TARGET_KEYS) & set(guards.HELD_KEYS),
            set(),
        )
        payload = guards.held_reasons_payload()
        self.assertEqual(payload['held_count'], 6)
        self.assertEqual(payload['approved_count'], 32)
        by_reason = payload['by_reason']
        assert isinstance(by_reason, dict)
        self.assertEqual(
            set(by_reason),
            {guards.REASON_HARDCODED_GENDER, guards.REASON_SEMANTIC_MISTRANSLATION},
        )
        self.assertEqual(
            by_reason[guards.REASON_HARDCODED_GENDER]['keys'],
            ['rules.csv#gaVIPReturnToHubGoHostile$text'],
        )
        self.assertEqual(
            len(by_reason[guards.REASON_SEMANTIC_MISTRANSLATION]['keys']),
            5,
        )

    def test_align_token_case_and_negative_controls(self) -> None:
        orig, loc, stock, _ = _build_tables()
        for spec in guards.APPROVED_SPECS:
            rid = spec.rule_id
            aligned = guards.compute_translation(
                spec, stock[rid]['text'], loc[rid]['text']
            )
            norm_src = guards._normalize_inventory_source(stock[rid]['text'])
            self.assertIsNone(check_rule_text(norm_src, aligned))
            self.assertEqual(
                guards.VARIABLE.sub('', aligned),
                guards.VARIABLE.sub('', loc[rid]['text']),
            )

        for spec in guards.HELD_SPECS:
            with self.assertRaises(ReviewRequired):
                guards.compute_translation(
                    spec, stock[spec.rule_id]['text'], loc[spec.rule_id]['text']
                )

        bad_cross_var = guards.CellSpec(
            index=999,
            rule_id='gaCOPatherOpenCommAfter',
            disposition=guards.TOKEN_CASE_ALIGNED,
            held_reason_code='',
            token_edits=((0, '$HeOrShe', '$hisOrHer'),),
            non_utf8_bytes=(),
            rc9_control_diffs=(),
            reason='bad',
        )
        with self.assertRaises(ReviewRequired):
            guards.align_token_case(bad_cross_var, '"亵渎者！" $HeOrShe吐词。')

        dup_idx = guards.CellSpec(
            index=999,
            rule_id='gaCOPatherOpenCommAfter',
            disposition=guards.TOKEN_CASE_ALIGNED,
            held_reason_code='',
            token_edits=((0, '$HeOrShe', '$heOrShe'), (0, '$HeOrShe', '$heOrShe')),
            non_utf8_bytes=(),
            rc9_control_diffs=(),
            reason='dup',
        )
        with self.assertRaises(ReviewRequired):
            guards.align_token_case(dup_idx, '"亵渎者！" $HeOrShe吐词。')

        with self.assertRaises(ReviewRequired):
            guards.compute_translation(
                guards.APPROVED_SPECS[1],
                stock['TTmarketWeirdModsOutro2a']['text'],
                '"不必，" $heOrShe\udc92说道。\n\n'
                '"欢迎来到 $marketName。"\n\n$heOrShe切断。',
            )
        self.assertEqual(len(orig), len(stock))

    def test_verify_legacy_sources_and_witness_negative_controls(self) -> None:
        orig, loc, stock, _ = _build_tables()
        items = guards.approvals(orig, loc, stock)
        self.assertEqual(len(items), 32)

        bad_stock = {k: dict(v) for k, v in stock.items()}
        bad_stock['gaCOPatherOpenCommAfter']['text'] = 'Defiler! $heOrShe spits.'
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, loc, bad_stock)

        bad_hl = {k: dict(v) for k, v in stock.items()}
        bad_hl['gaPZ_adminAstraia7']['script'] += '\nSetTextHighlights foo'
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, loc, bad_hl)

        bad_ctrl = {k: dict(v) for k, v in stock.items()}
        bad_ctrl['abyssalLight_dwellerContSel']['conditions'] = orig[
            'abyssalLight_dwellerContSel'
        ]['conditions']
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, loc, bad_ctrl)

    def test_verify_b6_batch_scope_filters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'batch.json'
            good = {
                'B6_pending_text_person_case_broader': {
                    'items': [
                        {
                            'index': str(s.index),
                            'key': s.key_str,
                            'other_team': 'False',
                        }
                        for s in guards.SPECS
                    ]
                },
                'B1_other': {'items': [{'key': 'rules.csv#other$text'}]},
            }
            p.write_text(json.dumps(good), encoding='utf-8')
            guards.verify_b6_batch_scope(p, set())

            with self.assertRaises(ReviewRequired):
                guards.verify_b6_batch_scope(p, {guards.TARGET_KEYS[0]})

            bad_ot = json.loads(json.dumps(good))
            bad_ot['B6_pending_text_person_case_broader']['items'][0]['other_team'] = (
                'True'
            )
            p.write_text(json.dumps(bad_ot), encoding='utf-8')
            with self.assertRaises(ReviewRequired):
                guards.verify_b6_batch_scope(p, set())

            bad_overlap = json.loads(json.dumps(good))
            bad_overlap['B1_other']['items'].append({'key': guards.SPECS[0].key_str})
            p.write_text(json.dumps(bad_overlap), encoding='utf-8')
            with self.assertRaises(ReviewRequired):
                guards.verify_b6_batch_scope(p, set())

    def test_replay_and_audit_on_arbitrary_successor_base(self) -> None:
        orig, loc, stock, base_ov = _build_tables()
        inv_entries = _make_inventory(stock, loc)
        temp = Path(tempfile.gettempdir()).resolve()
        with tempfile.TemporaryDirectory(dir=temp) as tmp:
            root = Path(tmp)
            stock_p = root / 'stock' / RULES
            orig_p = root / 'orig' / RULES
            loc_p = root / 'loc' / RULES
            _write_csv(stock_p, _encode_csv(stock))
            _write_csv(orig_p, _encode_csv(orig))
            _write_csv(loc_p, _encode_csv(loc))

            inv_p = root / 'data-audit.json'
            inv_p.write_text(
                json.dumps(inv_entries, ensure_ascii=False), encoding='utf-8'
            )

            base_dir = root / 'base'
            _write_csv(base_dir / 'overlay' / RULES, _encode_csv(base_ov))
            # Extra overlay files to ensure file counts/other files are not pinned.
            (base_dir / 'overlay/data/config').mkdir(parents=True)
            (base_dir / 'overlay/data/config/settings.json').write_text(
                '{"sentinel": 1}\n', encoding='utf-8'
            )
            (base_dir / 'overlay/data/ships').mkdir(parents=True)
            (base_dir / 'overlay/data/ships/extra_hull.csv').write_text(
                'id,name\nx,甲\n', encoding='utf-8'
            )

            base_ledger = [
                [
                    'csv',
                    RULES,
                    'rules.csv#unrelatedMigratedRule$text',
                    'verified_write',
                ],
                [
                    'csv',
                    RULES,
                    'rules.csv#unrelatedMigratedRule$options',
                    'verified_write',
                ],
                [
                    'csv',
                    RULES,
                    'rules.csv#TTmarketWeirdModsOutro2a$options',
                    'verified_write',
                ],
                [
                    'csv',
                    RULES,
                    'rules.csv#TTmarketWeirdModsOutro2c$options',
                    'verified_write',
                ],
            ]
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(base_ledger, ensure_ascii=False), encoding='utf-8'
            )
            (base_dir / 'changes.json').write_text(
                json.dumps({'writes': []}), encoding='utf-8'
            )

            inv_map = {
                (r[0], r[1], r[2]): Candidate(
                    kind=r[0],
                    path=r[1],
                    key=r[2],
                    status=r[3],
                    source=r[4],
                    translation=r[5],
                    target=r[6],
                )
                for r in inv_entries
            }
            with (
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_text_reorder.replay.RELOCATED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_text_reorder.replay.EXTENDED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_text_reorder.replay.known_closures',
                    return_value={},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_text_reorder.guards.RELOCATED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_text_reorder.guards.EXTENDED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_text_reorder.guards.known_closures',
                    return_value={},
                ),
            ):
                base_res = reconcile(
                    inv_map,
                    {(r[0], r[1], r[2]) for r in base_ledger},
                    {},
                    {},
                    {},
                )
                base_audit = root / 'base-audit'
                base_audit.mkdir()
                (base_audit / 'summary.json').write_text(
                    json.dumps(
                        {
                            'total': len(inv_entries),
                            'write_receipts': len(base_ledger),
                            'dispositions': {
                                'verified_write': sum(
                                    1
                                    for r in base_res.values()
                                    if r.status == 'verified_write'
                                ),
                                'pending': sum(
                                    1
                                    for r in base_res.values()
                                    if r.status == 'pending'
                                ),
                            },
                            'pending_inventory_status': {
                                'same_key_same_source_candidate': sum(
                                    1
                                    for r in base_res.values()
                                    if r.status == 'pending'
                                )
                            },
                        },
                        ensure_ascii=False,
                    ),
                    encoding='utf-8',
                )

                out_dir = root / 'out'
                cand_dir = replay(
                    base_dir,
                    stock_p,
                    out_dir,
                    inventory_path=inv_p,
                    original_path=orig_p,
                    localization_path=loc_p,
                )
                self.assertEqual(cand_dir, out_dir / 'candidate')
                self.assertEqual(
                    (cand_dir / 'overlay/data/config/settings.json').read_text(
                        encoding='utf-8'
                    ),
                    '{"sentinel": 1}\n',
                )
                cand_rows = rule_rows(
                    (cand_dir / 'overlay' / RULES).read_text(
                        encoding='utf-8', errors='surrogateescape'
                    )
                )
                self.assertEqual(cand_rows['unrelatedMigratedRule']['text'], '你好')
                self.assertEqual(
                    cand_rows['unrelatedMigratedRule']['options'], 'cutCommLink:离开'
                )
                for spec in guards.HELD_SPECS:
                    self.assertEqual(
                        cand_rows[spec.rule_id]['text'], stock[spec.rule_id]['text']
                    )

                audit_dir = guards.audit_candidate(
                    inventory_path=inv_p,
                    base_dir=base_dir,
                    candidate_dir=cand_dir,
                    stock_path=stock_p,
                    output_dir=root / 'audit',
                    base_audit_dir=base_audit,
                    original_path=orig_p,
                    localization_path=loc_p,
                )
                summary = json.loads(
                    (audit_dir / 'summary.json').read_text(encoding='utf-8')
                )
                self.assertEqual(summary['write_receipts'], len(base_ledger) + 32)
                self.assertEqual(
                    summary['dispositions']['verified_write'],
                    len(base_ledger) + 32,
                )
                held_reasons = json.loads(
                    (audit_dir / 'held-reasons.json').read_text(encoding='utf-8')
                )
                self.assertEqual(held_reasons['held_count'], 6)

                for log in load_manifest().approved:
                    if log.rule_id not in (
                        'gaProbeScavCommBefore',
                        'gaVIPPirateOpenComm',
                    ):
                        continue
                    moved = {k: dict(v) for k, v in cand_rows.items()}
                    moved[log.rule_id]['script'] = log.translation
                    keys = set(guards.TARGET_KEYS) | {log.receipt_key}
                    guards.verify_overlay(inv_map, stock, moved, keys)
                    with self.assertRaises(ReviewRequired):
                        guards.verify_overlay(
                            inv_map, stock, moved, set(guards.TARGET_KEYS)
                        )
                    moved[log.rule_id]['script'] += ' extra'
                    with self.assertRaises(ReviewRequired):
                        guards.verify_overlay(inv_map, stock, moved, keys)
                for rid in ('BFFIstationTalk2sedge', 'BFFIstationTalk2sedgeZ'):
                    moved = {k: dict(v) for k, v in cand_rows.items()}
                    moved[rid]['text'] = stock[rid]['text']
                    with self.assertRaises(ReviewRequired):
                        guards.verify_overlay(
                            inv_map, stock, moved, set(guards.TARGET_KEYS)
                        )

                # Negative control: adding a held key into receipts fails guard.
                with self.assertRaises(ReviewRequired):
                    guards.verify_overlay(
                        inv_map,
                        stock,
                        cand_rows,
                        {(r[0], r[1], r[2]) for r in base_ledger}
                        | set(guards.TARGET_KEYS)
                        | {guards.HELD_KEYS[0]},
                        original=orig,
                        localization=loc,
                    )

                # Negative control: partial receipts must fail verify_overlay.
                with self.assertRaises(ReviewRequired):
                    guards.verify_overlay(
                        inv_map,
                        stock,
                        cand_rows,
                        {(r[0], r[1], r[2]) for r in base_ledger}
                        | {guards.TARGET_KEYS[0]},
                        original=orig,
                        localization=loc,
                    )

                # Negative control: mutating held rule text must fail verify_overlay.
                mutated_held = {k: dict(v) for k, v in cand_rows.items()}
                mutated_held['gaVIPReturnToHubGoHostile']['text'] = '终于，他崩溃了。'
                with self.assertRaises(ReviewRequired):
                    guards.verify_overlay(
                        inv_map,
                        stock,
                        mutated_held,
                        {(r[0], r[1], r[2]) for r in base_ledger}
                        | set(guards.TARGET_KEYS),
                        original=orig,
                        localization=loc,
                    )

                # Negative control: re-running replay onto candidate fails guard.
                with self.assertRaises(ReviewRequired):
                    replay(
                        cand_dir,
                        stock_p,
                        root / 'out2',
                        inventory_path=inv_p,
                        original_path=orig_p,
                        localization_path=loc_p,
                    )

                # Negative control: non-TEMP output rejected.
                with mock.patch.object(
                    guards.tempfile, 'gettempdir', return_value=str(root / 'other_tmp')
                ):
                    with self.assertRaises(ReviewRequired):
                        guards.audit_candidate(
                            inventory_path=inv_p,
                            base_dir=base_dir,
                            candidate_dir=cand_dir,
                            stock_path=stock_p,
                            output_dir=root / 'audit_outside',
                            original_path=orig_p,
                            localization_path=loc_p,
                        )

    @unittest.skipUnless(
        all(os.environ.get(name) for name in REPLAY_ENV),
        '需要设置 RC9_TEXT_REORDER_{BASE,STOCK,INVENTORY} 以运行真实数据集成检查',
    )
    def test_real_data_integration_when_env_set(self) -> None:
        base = Path(os.environ['RC9_TEXT_REORDER_BASE'])
        stock = Path(os.environ['RC9_TEXT_REORDER_STOCK'])
        inventory = Path(os.environ['RC9_TEXT_REORDER_INVENTORY'])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'run'
            cand = replay(base, stock, out, inventory_path=inventory)
            audit = guards.audit_candidate(
                inventory_path=inventory,
                base_dir=base,
                candidate_dir=cand,
                stock_path=stock,
                output_dir=Path(tmp) / 'audit',
            )
            self.assertTrue((audit / 'held-reasons.json').is_file())


if __name__ == '__main__':
    unittest.main()

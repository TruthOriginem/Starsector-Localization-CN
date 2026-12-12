"""Isolated unit and negative-control tests for rc9_simple_text8."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows

from . import guards
from .replay import replay

REPLAY_ENV = (
    'RC9_SIMPLE_TEXT8_BASE',
    'RC9_SIMPLE_TEXT8_STOCK',
    'RC9_SIMPLE_TEXT8_INVENTORY',
)

SYNTH_LOC_TEXTS = {
    'gaRequestMeeting': (
        '这位学院事务代理通过个人通讯默默地提交了申请，然后耐心地看着你。\n\n'
        '"新上任的院长工作非常，非常繁忙。毕竟新的管理层是经过，呃，上次的那些不愉快之后才刚换届的，'
        '您明白吧？您可能需要再等一段时间。通常要等上几天，不过最长也不会超过几周。'
        '您不介意的话，可以将通讯 ID 留给我，到时我会 ——"\n\n'
        '通讯设备发出了几声轻响。\n\n'
        '"是的？... 您确定吗？我是说，明白了，我们现在就过去。" '
        '这位事务代理向你转过身，"Baird 院长将和您会面。就现在。请跟我来，舰长。"'
    ),
    'asebAskedForWorkBairdTalk': (
        'Sebestyen 院士敲击着一个数据平板。"让我看看我们今天为你安排了什么... 哦？" '
        '他放下数据平板，困惑地看着你。\n\n'
        '"这... 看来 Baird 院长想和你谈谈，" 他一边说着一边拿起数据平板，'
        '再次确认一番后又放了下来。\n\n'
        '"是当面会谈。对，越快越好。"'
    ),
    'gaDataMissionTextRemnants2': (
        '$personLastName 院士不同寻常地犹豫了许久。'
        '这个人平时总能找些法子来填补这些谈话中会令人不安的空白。\n\n'
        '"但是。我们不应该讨论这些。但是，如果你还记得那些第一次 AI 战争里的谣言... '
        '嗯，也许你该问问英仙座星域研究部？但是，现在有一个...呃...可能性，'
        '你会遇到一些...呃..." '
        "$heOrShe低头查了一下准确的措辞，\"'自主武器系统'。"
        '据说它们很可能相当危险。这就是为什么报酬比往常要更高的原因。'
        '我确信那儿应该没这种东西，对吗？哈哈，你应该搞得定吧？"'
    ),
    'gaDataPirateConvAfterGotData': (
        '海盗领袖转身面向显示器。"现在，如果你不介意，'
        '我们将从你这拷贝数据发给付钱给我们的某位有钱人。'
        '如果你还识相，立即传送过来。或者我们过来并把记忆核心从你的漂亮旗舰上切下来？"'
    ),
    'gaDataGiveCoordsSel': (
        '你指示通讯军官传送这些坐标，一群学者感兴趣的数据缓存不值得这么麻烦。\n\n'
        '"已接收，舰长，" 海盗微笑着说。"乐意之..."'
    ),
    'gaCOPatherOpenComm': (
        '通信频道接通，露出一张左径狂热者怒目而视的脸。"亵渎者！闯入者！" '
        '$HeOrShe喷出几个词，"我们太了解你们这类人了，'
        '因为你不是第一个被 Galatia 学院派来的，'
        '那学院是恶魔彼列的肮脏圣殿，它不停地吐出腐败的仆人，'
        '向神圣造物传播亵渎！"\n\n'
        '"丢弃恶魔的造物，" $heOrShe咬牙切齿地说，仿佛是在诅咒，'
        '"让我们去消灭它。这样，也只有这样，我们才会考虑祈祷你受到宽恕，'
        '祈祷即使有辱卢德之道的人们也能受到卢德的祝福。"\n\n'
        '你考虑着这个局面。如果你丢弃仪器套件供 卢德左径 做打靶练习，'
        'Galatia 学院不会高兴的，何况你还没拿到报酬。'
        '当然，这么做大概可以避免一场战斗。'
    ),
    'pwi2Bluff': (
        '你摆出一副忧心忡忡的样子。" $BrotherOrSister，我担心你完全误解了情况。'
        '你我一样都行在卢德之道上，只是我..." 你把声音压低，"走在阴影之中。"\n\n'
        '$HeOrShe试图揣测你的意思，这个左径分子逐渐困惑了起来。\n\n'
        '"别忘了 Mairaath。" 你就像旧地球的预言家一样咆哮着，'
        '你的头前倾，眼里燃烧着神圣的复仇焰火，'
        '"接下来是组织内部的秘密工作，你没有权限了解。'
        '你必须离开这里防止干扰我的任务，但首先 ——"'
    ),
    'ZGRstartPitch7': (
        '察觉到自己的鼓舞之辞不够有力，她重新开口道："重点是，它很古老。'
        '早于 人之领 时期，在英仙座边境形成之前，'
        '但我们有理由相信它的某些部分就在...这里。'
        '不知是它尾随而来，还是我们追寻至此。无论它是什么，无论它在何处。"'
    ),
}

SYNTH_STOCK_TEXTS = {
    'gaRequestMeeting': (
        'The academy agent makes a quiet request through their personal comms '
        'then gives you a patient look.\n\n'
        '"The new provost is very, very busy. New administration after the, um, '
        'recent unpleasantness, you know? This could take some time. Days, weeks '
        'sometimes. You might want to leave your comms ID with me and come back '
        'in-"\n\nThe comms unit chimes softly.\n\n'
        '"Yes? ... Really? I mean, yes, we\udc92ll come up immediately." '
        'The agent turns to you, "Provost Baird will see you. Right now. '
        'Please follow me, captain."'
    ),
    'asebAskedForWorkBairdTalk': (
        'Academician Sebestyen taps at a datapad. "Let me look at what '
        'we\udc92ve got lined up for you today... Oh." He puts down the datapad '
        'and looks to you, confused. \n\n'
        '"It\'s, the, um, Provost Baird wants to speak with you," he says. '
        'He picks up the datapad again, examines it, and puts it down.\n\n'
        '"In person. Um. As soon as possible."'
    ),
    'gaDataMissionTextRemnants2': (
        'A longish pause, which is unusual for Academician $personLastName, '
        'who has a way of filling uncomfortable gaps in conversation.\n\n'
        '"But. We\udc92re not supposed to talk about it. But. If you recall all '
        'those rumors around the First AI War... well, you can ask in the Persean '
        'Studies department maybe? But there is a, um, possibility, maybe, '
        'that you will encounter certain, um," $heOrShe looks down to check '
        "the exact phrasing, \"'autonomous weapon systems'. It says it might "
        'be quite dangerous, which is why this pays more than usual. '
        "I'm sure it's nothing, right? Ha-ha. You'll be fine?\""
    ),
    'gaDataPirateConvAfterGotData': (
        'The pirate leader turns back to the display. "Now if you don\udc92t '
        "mind, we'll be takin' a copy of that data from you back to the "
        "rich-man who's paying us. Transmit now, if you'd be so kind. Or do we "
        'gotta come over and cut the memory core from that fancy flagship '
        'you\'re flying?"'
    ),
    'gaDataGiveCoordsSel': (
        'You signal your comms officer to transmit the coordinates. Some cache '
        'of data of interest to a bunch of academics isn\udc92t worth this '
        'trouble.\n\n"Transmission received, captain," says the pirate with a '
        'smile. "It\udc92s been a..."'
    ),
    'gaCOPatherOpenComm': (
        'The channel opens to the scowling face of a Pather fanatic. "Defiler! '
        'Interloper!\udc94 $HeOrShe spits the words. "We know well of your kind, '
        'for you are not the first to be sent from the Galatia Academy, that '
        'foul temple of Belial which vomits up corrupt servants to broadcast '
        'profanities upon holy creation!"\n\n'
        '"Eject the demonic artifact," $heOrShe hisses the words like they\'re '
        'a curse, "so that we may eliminate it. After this act of supplication, '
        'and only after, we might consider praying for your forgiveness, '
        'blessing of Ludd be upon even those who malign the Path."\n\n'
        'You consider the situation. If you eject the instrument package for '
        "the Pathers to play target practice with, the Galatia Academy won't "
        "be pleased, and you haven't been paid yet. Still, it's likely to "
        'avoid a fight.'
    ),
    'pwi2Bluff': (
        'You put on a look of grave concern, \udc93$BrotherOrSister, I fear you '
        'have misunderstood the situation completely. I walk the Path, as you '
        'do, but I?" You lower your voice to a whisper, "In the shadow."\n\n'
        "Confusion grows on the Pather's face as $heOrShe tries to process "
        'your meaning.\n\n"Remember Mairaath," you growl like a prophet-hermit '
        'of Old Earth, your head lowered but not bowed, your eyes burning with '
        'holy vengeance. "There are works in motion among the inner circles of '
        'our organization that you cannot conceive. You will leave me to my '
        'mission, but first-"'
    ),
    'ZGRstartPitch7': (
        'Sensing the insufficiency of her pep-talk, she begins anew: "What it '
        'is, is old. Early Domain. Pre-Persean Frontier, but we have reason to '
        'believe some part of it is out... here. Whether it followed us or we '
        'followed it. Whatever it is, wherever there is."'
    ),
}

SYNTH_OPTIONS = {
    'gaRequestMeeting': (
        '0:gaRequestMeeting1:Follow the junior academy agent',
        '0:gaRequestMeeting1:跟随这位初级学院事务代理',
    ),
    'asebAskedForWorkBairdTalk': (
        'gaTTB_howAbout:"How about a mission?"\ncutCommLink:Leave',
        'gaTTB_howAbout:"一个任务？"\ncutCommLink:离开',
    ),
    'gaDataMissionTextRemnants2': (
        'aseb_accept:Accept\naseb_decline:Decline',
        'aseb_accept:接受\naseb_decline:拒绝',
    ),
    'gaDataPirateConvAfterGotData': (
        'gaData_transmitData:Transmit\ngaData_bluff:Bluff',
        'gaData_transmitData:传输\ngaData_bluff:虚张',
    ),
    'gaDataGiveCoordsSel': (
        'cutCommLink:Close\ngaDataCutCommAngry:Angry',
        'cutCommLink:关闭\ngaDataCutCommAngry:砸下',
    ),
    'gaCOPatherOpenComm': (
        'gaCO_eject:Eject\ngaCO_reject:Reject\ngaCO_convince:Convince',
        'gaCO_eject:弹出\ngaCO_reject:拒绝\ngaCO_convince:说服',
    ),
    'pwi2Bluff': ('pwi2_bluff1:Continue', 'pwi2_bluff1:继续'),
    'ZGRstartPitch7': ('zgr_makePitch8:Continue', 'zgr_makePitch8:继续'),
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

    for spec in guards.SPECS:
        rid = spec.rule_id
        ctrl = guards.RULE_CONTROLS[rid]
        en_opt, zh_opt = SYNTH_OPTIONS[rid]
        s_row = {
            'id': rid,
            'trigger': ctrl['trigger'],
            'conditions': ctrl['conditions'],
            'script': ctrl['script'],
            'text': SYNTH_STOCK_TEXTS[rid],
            'options': en_opt,
            'notes': '',
        }
        o_row = dict(s_row)
        if rid == 'ZGRstartPitch7':
            o_row['script'] = ''
        l_row = dict(o_row)
        l_row['text'] = SYNTH_LOC_TEXTS[rid]
        l_row['options'] = zh_opt
        b_row = dict(s_row)
        b_row['options'] = zh_opt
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
    entries: list[list[str]] = []
    for idx in range(max_idx + 1):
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
    return entries


def _inv_map(entries: list[list[str]]) -> dict[guards.Key, Candidate]:
    return {(row[0], row[1], row[2]): Candidate(*row) for row in entries}


class SimpleText8Test(unittest.TestCase):
    def test_manifest_and_approvals_exact(self) -> None:
        self.assertEqual(len(guards.SPECS), 8)
        self.assertEqual(len(guards.APPROVED_SPECS), 7)
        self.assertEqual([s.rule_id for s in guards.HELD_SPECS], ['ZGRstartPitch7'])
        orig, loc, stock, _ = _build_tables()
        items = guards.approvals(orig, loc, stock)
        self.assertEqual(
            [i.rule_id for i in items], [s.rule_id for s in guards.APPROVED_SPECS]
        )
        by_id = {i.rule_id: i for i in items}
        self.assertEqual(
            by_id['gaRequestMeeting'].translation, loc['gaRequestMeeting']['text']
        )
        self.assertEqual(
            by_id['gaCOPatherOpenComm'].translation, loc['gaCOPatherOpenComm']['text']
        )
        # pwi2Bluff repairs only $HeOrShe -> $heOrShe and preserves the rest verbatim.
        expected_pwi2 = loc['pwi2Bluff']['text'].replace('$HeOrShe', '$heOrShe')
        self.assertEqual(by_id['pwi2Bluff'].translation, expected_pwi2)
        self.assertIsNone(
            check_rule_text(
                guards._normalize_inventory_source(stock['pwi2Bluff']['text']),
                expected_pwi2,
            )
        )

    def test_display_sibling_needs_receipt_and_exact_control(self) -> None:
        _, loc, stock, overlay = _build_tables()
        inv = _inv_map(_make_inventory(stock, loc))
        rid = 'gaDataMissionTextRemnants2'
        key = rule_key(rid, 'script')
        zh = 'Call $global.gaData_ref showMap "目标：$gaData_planetName "'
        src = stock[rid]['script']
        inv[key] = Candidate(*key, 'review_rule_action_or_markup', src, zh, src)
        overlay[rid]['script'] = zh
        guards.verify_overlay(inv, stock, overlay, {key})
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inv, stock, overlay, set())
        overlay[rid]['script'] += '\nFireBest PickGreeting'
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inv, stock, overlay, {key})

    def test_guards_reject_relaxed_or_drifted_inputs(self) -> None:
        orig, loc, stock, base_ov = _build_tables()
        inv_raw = _make_inventory(stock, loc)
        inv = _inv_map(inv_raw)

        # Held ZGRstartPitch7 cannot be computed as an approval.
        held_spec = guards.HELD_SPECS[0]
        with self.assertRaises(ReviewRequired):
            guards.compute_translation(
                held_spec,
                stock['ZGRstartPitch7']['text'],
                loc['ZGRstartPitch7']['text'],
                stock['ZGRstartPitch7']['script'],
            )

        # Drift in non-UTF8 byte count must fail.
        bad_stock = {k: dict(v) for k, v in stock.items()}
        bad_stock['gaCOPatherOpenComm']['text'] = bad_stock['gaCOPatherOpenComm'][
            'text'
        ].replace('\udc94', '"')
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, loc, bad_stock)

        # Adding Highlight command to script must fail.
        hl_stock = {k: dict(v) for k, v in stock.items()}
        hl_stock['gaRequestMeeting']['script'] += '\nHighlight "Baird"'
        with self.assertRaises(ReviewRequired):
            guards.verify_legacy_sources(orig, loc, hl_stock)

        # pwi2Bluff non-narrow script must be rejected by repair_person_token_case.
        nasty_script_stock = {k: dict(v) for k, v in stock.items()}
        nasty_script_stock['pwi2Bluff']['script'] = 'FireAll PopulateOptions'
        with self.assertRaises(ReviewRequired):
            guards.compute_translation(
                guards.APPROVED_SPECS[-1],
                nasty_script_stock['pwi2Bluff']['text'],
                loc['pwi2Bluff']['text'],
                nasty_script_stock['pwi2Bluff']['script'],
            )

        # Partial receipts or receipt on held ZGRstartPitch7 must fail verify_overlay.
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inv, stock, base_ov, {guards.TARGET_KEYS[0]})
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inv, stock, base_ov, set(guards.HELD_KEYS))

        # Reject writing ZGRstartPitch7$text or altering ZGRstartPitch7$script.
        drifted_ov = {k: dict(v) for k, v in base_ov.items()}
        drifted_ov['ZGRstartPitch7']['text'] = loc['ZGRstartPitch7']['text']
        with self.assertRaises(ReviewRequired):
            guards.verify_overlay(inv, stock, drifted_ov, set())

    def test_successor_base_replay_and_audit_with_extra_overlay_files(self) -> None:
        orig, loc, stock, base_ov = _build_tables()
        inv_raw = _make_inventory(stock, loc)
        with tempfile.TemporaryDirectory(prefix='rc9-simple-text8-test-') as tmp:
            root = Path(tmp)
            repo_dir = root / 'repo'
            stock_dir = root / 'stock'
            base_dir = root / 'successor-base'
            out_dir = root / 'out'
            audit_dir = root / 'audit'
            for d in (
                repo_dir / 'original/data/campaign',
                repo_dir / 'localization/data/campaign',
                stock_dir / 'data/campaign',
                base_dir / 'overlay/data/campaign',
                base_dir / 'overlay/data/hulls',
                base_dir / 'overlay/data/weapons',
            ):
                d.mkdir(parents=True, exist_ok=True)

            orig_p = repo_dir / 'original' / RULES
            loc_p = repo_dir / 'localization' / RULES
            stock_p = stock_dir / RULES
            inv_p = root / 'data-audit.json'
            # Simulate a prior ledger containing pad_0..pad_4 text + 8 options.
            for i in range(5):
                pad_id = f'pad_{i}'
                pad_row = {
                    'id': pad_id,
                    'trigger': 'DialogOptionSelected',
                    'conditions': f'$option == {pad_id}',
                    'script': '',
                    'text': f'English {i}',
                    'options': '',
                    'notes': '',
                }
                stock[pad_id] = dict(pad_row)
                orig[pad_id] = dict(pad_row)
                loc[pad_id] = dict(pad_row) | {'text': f'中文 {i}'}
                base_ov[pad_id] = dict(pad_row) | {'text': f'中文 {i}'}
                inv_raw[i] = [
                    'csv',
                    RULES,
                    f'rules.csv#{pad_id}$text',
                    'same_key_same_source_candidate',
                    f'English {i}',
                    f'中文 {i}',
                    f'English {i}',
                ]

            orig_p.write_bytes(_encode_csv(orig).encode('utf-8', 'surrogateescape'))
            loc_p.write_bytes(_encode_csv(loc).encode('utf-8', 'surrogateescape'))
            stock_p.write_bytes(_encode_csv(stock).encode('utf-8', 'surrogateescape'))
            (base_dir / 'overlay' / RULES).write_bytes(
                _encode_csv(base_ov).encode('utf-8', 'surrogateescape')
            )
            # Simulate a successor base with +4 extra assembly files in overlay.
            extra_files = [
                base_dir / 'overlay/data/hulls/new_ship_1.ship',
                base_dir / 'overlay/data/hulls/new_ship_2.ship',
                base_dir / 'overlay/data/weapons/new_wpn_1.wpn',
                base_dir / 'overlay/data/weapons/new_wpn_2.wpn',
            ]
            for idx, extra in enumerate(extra_files):
                extra.write_text(f'{{"id": "extra_{idx}"}}\n', encoding='utf-8')

            prior_ledger = [
                ['csv', RULES, f'rules.csv#pad_{i}$text', 'verified_write']
                for i in range(5)
            ] + [
                ['csv', RULES, f'rules.csv#{spec.rule_id}$options', 'verified_write']
                for spec in guards.SPECS
            ]
            for spec in guards.SPECS:
                en_opt, zh_opt = SYNTH_OPTIONS[spec.rule_id]
                inv_raw.append(
                    [
                        'csv',
                        RULES,
                        f'rules.csv#{spec.rule_id}$options',
                        'same_key_same_source_candidate',
                        en_opt,
                        zh_opt,
                        en_opt,
                    ]
                )
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(prior_ledger, ensure_ascii=False, indent=2),
                encoding='utf-8',
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
            inv_p.write_text(json.dumps(inv_raw, ensure_ascii=False), encoding='utf-8')

            with (
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_simple_text8.replay.RELOCATED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_simple_text8.replay.EXTENDED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_simple_text8.replay.known_closures',
                    return_value={},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_simple_text8.guards.RELOCATED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_simple_text8.guards.EXTENDED', {}
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_simple_text8.guards.known_closures',
                    return_value={},
                ),
            ):
                candidate = replay(
                    base_dir,
                    stock_p,
                    out_dir,
                    inventory_path=inv_p,
                    original_path=orig_p,
                    localization_path=loc_p,
                )
                # Verify all +4 extra assembly files survived byte-for-byte.
                for extra in extra_files:
                    rel = extra.relative_to(base_dir / 'overlay')
                    self.assertEqual(
                        (candidate / 'overlay' / rel).read_bytes(),
                        extra.read_bytes(),
                    )
                new_ledger = json.loads(
                    (candidate / 'verified-mapped.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(new_ledger), len(prior_ledger) + 7)
                result = json.loads(
                    (candidate / 'result.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(result), 7)

                cand_rows = rule_rows(
                    (candidate / 'overlay' / RULES)
                    .read_bytes()
                    .decode('utf-8', 'surrogateescape')
                )
                self.assertEqual(
                    cand_rows['ZGRstartPitch7']['text'],
                    stock['ZGRstartPitch7']['text'],
                )
                self.assertEqual(
                    cand_rows['ZGRstartPitch7']['script'],
                    '$global.gaDHO_zgrHintedButDidNotNameThreat = true',
                )
                self.assertEqual(
                    cand_rows['pwi2Bluff']['text'],
                    loc['pwi2Bluff']['text'].replace('$HeOrShe', '$heOrShe'),
                )

                # Audit candidate delta (+7 verified_write / -7 pending).
                guards.audit_candidate(
                    inventory_path=inv_p,
                    base_dir=base_dir,
                    candidate_dir=candidate,
                    stock_path=stock_p,
                    output_dir=audit_dir,
                    original_path=orig_p,
                    localization_path=loc_p,
                )
                summary = json.loads(
                    (audit_dir / 'summary.json').read_text(encoding='utf-8')
                )
                self.assertEqual(summary['write_receipts'], len(prior_ledger) + 7)
                self.assertEqual(
                    summary['dispositions']['verified_write'], len(prior_ledger) + 7
                )
                self.assertEqual(
                    summary['pending_inventory_status'][
                        'same_key_same_source_candidate'
                    ],
                    len(inv_raw) - len(prior_ledger) - 7,
                )
                dispositions = json.loads(
                    (audit_dir / 'mapped-dispositions.json').read_text(encoding='utf-8')
                )
                self.assertEqual(dispositions[10166]['resolution']['status'], 'pending')
                for spec in guards.APPROVED_SPECS:
                    self.assertEqual(
                        dispositions[spec.index]['resolution']['status'],
                        'verified_write',
                    )

                # Negative replay checks: overlapping receipt & non-TEMP output.
                with self.assertRaises(ReviewRequired):
                    replay(
                        candidate,
                        stock_p,
                        root / 'out2',
                        inventory_path=inv_p,
                        original_path=orig_p,
                        localization_path=loc_p,
                    )
                with self.assertRaises(ReviewRequired):
                    replay(
                        base_dir,
                        stock_p,
                        guards.Path(__file__).resolve().parent / 'bad-out',
                        inventory_path=inv_p,
                        original_path=orig_p,
                        localization_path=loc_p,
                    )

    @unittest.skipUnless(
        all(os.environ.get(name) for name in REPLAY_ENV),
        '需要设置 RC9_SIMPLE_TEXT8_* 环境变量以运行真实全量回放检查',
    )
    def test_live_replay_and_audit(self) -> None:
        base = Path(os.environ['RC9_SIMPLE_TEXT8_BASE'])
        stock = Path(os.environ['RC9_SIMPLE_TEXT8_STOCK'])
        inventory = Path(os.environ['RC9_SIMPLE_TEXT8_INVENTORY'])
        with tempfile.TemporaryDirectory(prefix='rc9-simple-text8-live-') as tmp:
            out = Path(tmp) / 'run'
            candidate = replay(base, stock, out, inventory_path=inventory)
            audit_out = Path(tmp) / 'audit'
            guards.audit_candidate(
                inventory_path=inventory,
                base_dir=base,
                candidate_dir=candidate,
                stock_path=stock,
                output_dir=audit_out,
                original_path=Path(__file__).resolve().parents[3] / 'original' / RULES,
                localization_path=Path(__file__).resolve().parents[3]
                / 'localization'
                / RULES,
            )
            res = reconcile(
                guards.read_inventory(inventory),
                {
                    (r[0], r[1], r[2])
                    for r in json.loads(
                        (candidate / 'verified-mapped.json').read_text(encoding='utf-8')
                    )
                },
                RELOCATED,
                known_closures(),
                EXTENDED,
            )
            self.assertEqual(res[rule_key('ZGRstartPitch7', 'text')].status, 'pending')
            for key in guards.TARGET_KEYS:
                self.assertEqual(res[key].status, 'verified_write')


if __name__ == '__main__':
    unittest.main()

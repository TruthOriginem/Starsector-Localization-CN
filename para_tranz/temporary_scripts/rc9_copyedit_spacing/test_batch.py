"""Isolated unit and negative-control tests for rc9_copyedit_spacing."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from . import guards
from .replay import replay

SYNTH_ORIG_TEXTS: dict[str, str] = {
    'lppJaspisBaird1': '"Demo." She sits back, cradling her teacup.\n\n"Or not."',
    'gaMeetingScholarship': '"Arrangements." The provost shakes her head.\n\n"Where."',
    'gaKAArroyoProvostSel2': 'He carries on. "Ever been?"\n\nHe closes.',
    'gaATGcontactYaribayStart': '"Yes?" Horus asks. "Have we business?"',
    'gaATGcontactYaribayA3': 'Horus looks aside. "I suppose."',
    'gaATGcontactYaribayA4': 'Horus narrows his eyes. "Indeed."',
    'soeDuelPrepLeaveDatingSim': '"I like that," she says. She looks away.',
    'raoNerieneConvOut3': '"Talent..." He looks away.\n\n"It struck true."',
    'raoAskDiktatMerc2': '"Is that so," he says. "I wonder why."',
    'kdSKConvoStart': 'The vid feed flickers to life.',
    'kdLandingDeniedTransponder': 'Guards.\n\nTone.\n\n"Fine." They smile crookedly.',
    'kdLandingDeniedStopMe': '"Naw, friend." They glance.\n\n"But they will."',
    'kdKantaFirstIntro4stand': 'Laugh.\n\n"A stander!" she shouts. Guards.\n\nHead.',
    'RHannanMsgFollowupHub': 'Reynard tilts. "I recall nothing."\n\n"What?"',
    'sdtuHyderOfficerSmuggling': '"Orders." Disgust enters.\n\n"Half of them."',
    'sdtuHyderTalk1DServeHeg': '"No honor." She pauses, seething.',
    'sdtuHyderTalk1DontApprove': '"No honor." She pauses, seething.',
    'sdtuHyderTalk3Start2': 'She pauses. "What is it, captain."\n\nMacario.',
    'sdtuHyderTalkBossPromotionB': '"Correct." She looks conflicted.\n\n"His job."',
    'sdtuPostHyderUsefulnessCheckA': (
        '"Underwhelmed." Macario leans.\n\n"Hate."\n\n"More."'
    ),
    'sdtuPostHyderMission2a': 'Macario smiles. "Get along."',
    'sdtuPostHyderMission2b': 'Macario smiles. "Hope."\n\n"Go nab."',
    'sdtuPostHyderMission2c': '"Indeed!" Macario says. "Imagine."\n\n"Oh."\n\n"More."',
    'sdtuUmbraRaidStart': (
        'File on Umbran ARC/Anti-affiliated insurrectionists.\n\nLoc.\n\nJob.'
    ),
    'sdtuUmbraAskAgentQM2': '"An agent. Here?" A look grows.\n\n"Tribunal."',
    'kpAudience1StoleZal2': 'The court murmurs. There is hatred.',
}

SYNTH_STOCK_TEXTS: dict[str, str] = {
    'lppJaspisBaird1': '"Demo."\n\nShe sits back, cradling her teacup.\n\n"Or not."',
    'gaMeetingScholarship': (
        '"Arrangements."\n\nThe provost shakes her head.\n\n"Where."'
    ),
    'gaKAArroyoProvostSel2': 'He carries on.\n\n"Ever been?"\n\nHe closes.',
    'gaATGcontactYaribayStart': '"Yes?" Horus asks.\n\n"Have we business?"',
    'gaATGcontactYaribayA3': 'Horus looks aside.\n\n"I suppose."',
    'gaATGcontactYaribayA4': 'Horus narrows his eyes.\n\n"Indeed."',
    'soeDuelPrepLeaveDatingSim': '"I like that," she says.\n\nShe looks away.',
    'raoNerieneConvOut3': '"Talent..."\n\nHe looks away.\n\n"It struck true."',
    'raoAskDiktatMerc2': '"Is that so," he says.\n\n"I wonder why."',
    'kdSKConvoStart': 'The vid feed flickers to life.\n\n',
    'kdLandingDeniedTransponder': (
        'Guards.\n\nTone.\n\n"Fine."\n\nThey smile crookedly.'
    ),
    'kdLandingDeniedStopMe': '"Naw, friend."\n\nThey glance.\n\n"But they will."',
    'kdKantaFirstIntro4stand': 'Laugh.\n\n"A stander!" she shouts.\n\nGuards.\n\nHead.',
    'RHannanMsgFollowupHub': 'Reynard tilts.\n\n"I recall nothing."\n\n"What?"',
    'sdtuHyderOfficerSmuggling': '"Orders."\n\nDisgust enters.\n\n"Half of them."',
    'sdtuHyderTalk1DServeHeg': '"No honor."\n\nShe pauses, seething.',
    'sdtuHyderTalk1DontApprove': '"No honor."\n\nShe pauses, seething.',
    'sdtuHyderTalk3Start2': 'She pauses.\n\n"What is it, captain."\n\nMacario.',
    'sdtuHyderTalkBossPromotionB': '"Correct."\n\nShe looks conflicted.\n\n"His job."',
    'sdtuPostHyderUsefulnessCheckA': (
        '"Underwhelmed."\n\nMacario leans.\n\n"Hate."\n\n"More."'
    ),
    'sdtuPostHyderMission2a': 'Macario smiles.\n\n"Get along."',
    'sdtuPostHyderMission2b': 'Macario smiles.\n\n"Hope."\n\n"Go nab."',
    'sdtuPostHyderMission2c': (
        '"Indeed!" Macario says.\n\n"Imagine."\n\n"Oh."\n\n"More."'
    ),
    'sdtuUmbraRaidStart': (
        'File on Umbran ARC/ANTI-affiliated insurrectionists.\n\nLoc.\n\nJob.'
    ),
    'sdtuUmbraAskAgentQM2': '"An agent. Here?"\n\nA look grows.\n\n"Tribunal."',
    'kpAudience1StoleZal2': 'The court murmurs.\n\nThere is hatred.',
}

SYNTH_LOC_TEXTS: dict[str, str] = {
    'lppJaspisBaird1': '"示例。" 我觉得你为她干的活并不符合你的性格。印证我的想法"',
    'gaMeetingScholarship': '"安排。" 院长摇了摇头。\n\n"到哪。"',
    'gaKAArroyoProvostSel2': '他继续说着。"去过吗？"\n\n他关闭连接。',
    'gaATGcontactYaribayStart': '"嗯？" Horus 问。"什么生意？"',
    'gaATGcontactYaribayA3': 'Horus 沉思。"大概吧。"',
    'gaATGcontactYaribayA4': 'Horus 眯眼。"的确。"',
    'soeDuelPrepLeaveDatingSim': '"我也这么想，" 她说。她移开目光。',
    'raoNerieneConvOut3': '"天才..." 他移开目光。\n\n"确实。"',
    'raoAskDiktatMerc2': '"是吗，" 他说。"我好奇为何。"',
    'kdSKConvoStart': '视频画面闪烁接通。',
    'kdLandingDeniedTransponder': '警卫。\n\n语气。\n\n"好。" 对方笑了起来。',
    'kdLandingDeniedStopMe': '"不，朋友。" 那人看去。\n\n"但他们会。"',
    'kdKantaFirstIntro4stand': '笑声。\n\n"站立者！" 她喊。守卫。\n\n抬头。',
    'RHannanMsgFollowupHub': 'Reynard 倾斜。"不记得。"\n\n"什么？"',
    'sdtuHyderOfficerSmuggling': '"命令。" 厌恶溢于言表。\n\n"一半。"',
    'sdtuHyderTalk1DServeHeg': '"毫无荣耀。" 她停顿。',
    'sdtuHyderTalk1DontApprove': '"毫无荣耀。" 她停顿。',
    'sdtuHyderTalk3Start2': '她停下。"什么事？"\n\nMacario。',
    'sdtuHyderTalkBossPromotionB': '"是的。" 她显得矛盾。\n\n"本该。"',
    'sdtuPostHyderUsefulnessCheckA': '"失望。" Macario 靠着。\n\n"讨厌。"\n\n"机会。"',
    'sdtuPostHyderMission2a': 'Macario 冷笑。"愉快。"',
    'sdtuPostHyderMission2b': 'Macario 冷笑。"希望。"\n\n"抓住。"',
    'sdtuPostHyderMission2c': '"确实！" Macario 说。"想象。"\n\n"哦。"\n\n"安排。"',
    'sdtuUmbraRaidStart': '在 Umbra 的革命者委员会和狮心卫队。\n\n地点。\n\n职责。',
    'sdtuUmbraAskAgentQM2': '"间谍？" 神情担忧。\n\n"法庭。"',
    'kpAudience1StoleZal2': '王庭低语。海盗积怨。',
}


def _csv_bytes(rows: list[dict[str, str]]) -> bytes:
    fields = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def _make_tables() -> tuple[
    list[dict[str, str]],
    list[dict[str, str]],
    list[dict[str, str]],
    list[dict[str, str]],
]:
    stock_rows: list[dict[str, str]] = []
    orig_rows: list[dict[str, str]] = []
    loc_rows: list[dict[str, str]] = []
    base_rows: list[dict[str, str]] = []

    for spec in guards.SPECS:
        rid = spec.rule_id
        ctrl = guards.RULE_CONTROLS[rid]
        st_row = {
            'id': rid,
            'trigger': ctrl['trigger'],
            'conditions': ctrl['conditions'],
            'script': ctrl['script'],
            'text': SYNTH_STOCK_TEXTS[rid],
            'options': ctrl['options'],
            'notes': '# goes straight to gift-giving for KP'
            if rid == 'kpAudience1StoleZal2'
            else '',
        }
        og_row = dict(st_row)
        og_row['text'] = SYNTH_ORIG_TEXTS[rid]
        if rid == 'gaATGcontactYaribayStart':
            og_row['conditions'] = (
                '$id == horus_yaribay\n'
                '$global.gaATG_goTalkToYaribay score:1000\n'
                '!$player.gotYaribayCredentials score:1000'
            )
        elif rid == 'raoNerieneConvOut3':
            og_row['script'] = '\n' + ctrl['script']
        elif rid == 'RHannanMsgFollowupHub':
            og_row['script'] = 'FireAll RHannanMsgFollowHub'
        elif rid == 'kdLandingDeniedTransponder':
            og_row['options'] = ''
        elif rid == 'kpAudience1StoleZal2':
            og_row['script'] = '$didZalResponse = true'
            og_row['options'] = 'kpAudience2:Continue'
            og_row['notes'] = ''

        lc_row = dict(og_row)
        lc_row['text'] = SYNTH_LOC_TEXTS[rid]

        stock_rows.append(st_row)
        orig_rows.append(og_row)
        loc_rows.append(lc_row)
        base_rows.append(dict(st_row))

    for rid, ctrl in guards.WITNESS_NEIGHBOR_CONTROLS.items():
        row = {
            'id': rid,
            'trigger': ctrl['trigger'],
            'conditions': ctrl['conditions'],
            'script': ctrl['script'],
            'text': '',
            'options': 'cutCommLink:Continue'
            if rid == 'GAFCSiyavongStonewallOption6'
            else '',
            'notes': '',
        }
        stock_rows.append(row)
        orig_rows.append(dict(row))
        loc_rows.append(dict(row))
        base_rows.append(dict(row))

    return stock_rows, orig_rows, loc_rows, base_rows


class CopyeditSpacingTests(unittest.TestCase):
    def test_manifest_counts_and_dispositions(self) -> None:
        self.assertEqual(len(guards.SPECS), 26)
        self.assertEqual(len(guards.APPROVED_SPECS), 23)
        self.assertEqual(len(guards.HELD_SPECS), 3)
        self.assertEqual(
            {s.rule_id for s in guards.HELD_SPECS},
            {'lppJaspisBaird1', 'sdtuUmbraRaidStart', 'sdtuHyderTalk1DServeHeg'},
        )

    def test_reject_held_and_bad_translations(self) -> None:
        for spec in guards.HELD_SPECS:
            with self.assertRaises(ReviewRequired):
                guards.compute_translation(
                    spec, SYNTH_STOCK_TEXTS[spec.rule_id], SYNTH_LOC_TEXTS[spec.rule_id]
                )
        approved = guards.APPROVED_SPECS[0]
        with self.assertRaises(ReviewRequired):
            guards.compute_translation(approved, 'Hello.', '你好 $playerName')
        with self.assertRaises(ReviewRequired):
            guards.compute_translation(approved, 'Hello.', '你好\nOR\n再见')
        with self.assertRaises(ReviewRequired):
            guards.compute_translation(approved, 'Hello.', '你好\udc92')
        with self.assertRaises(ReviewRequired):
            guards.compute_translation(approved, 'Hello.', 'Hello.')

    def test_reject_wrong_change_kind_for_anti_to_anti(self) -> None:
        stock_rows, orig_rows, loc_rows, _ = _make_tables()
        stock_tbl = rule_rows(_csv_bytes(stock_rows).decode('utf-8'))
        orig_tbl = rule_rows(_csv_bytes(orig_rows).decode('utf-8'))
        loc_tbl = rule_rows(_csv_bytes(loc_rows).decode('utf-8'))
        # Positive check works cleanly
        batch = guards.approvals(orig_tbl, loc_tbl, stock_tbl)
        self.assertEqual(len(batch), 23)

        # Negative: treating Anti->ANTI as PARAGRAPH_SPLIT fails
        bad_spec = guards.CellSpec(
            index=10831,
            rule_id='sdtuUmbraRaidStart',
            disposition=guards.HELD,
            change_kind=guards.PARAGRAPH_SPLIT,
            reason='bad',
        )
        with self.assertRaises(ReviewRequired):
            guards._verify_text_change_kind(
                bad_spec,
                orig_tbl['sdtuUmbraRaidStart']['text'],
                stock_tbl['sdtuUmbraRaidStart']['text'],
            )

    def test_synthetic_replay_idempotency_reverse_and_negative_controls(self) -> None:
        stock_rows, orig_rows, loc_rows, base_rows = _make_tables()
        stock_bytes = _csv_bytes(stock_rows)
        orig_bytes = _csv_bytes(orig_rows)
        loc_bytes = _csv_bytes(loc_rows)
        base_bytes = _csv_bytes(base_rows)

        stock_tbl = rule_rows(stock_bytes.decode('utf-8'))
        orig_tbl = rule_rows(orig_bytes.decode('utf-8'))
        loc_tbl = rule_rows(loc_bytes.decode('utf-8'))

        # Build inventory where the 26 SPECS sit at their exact indices.
        max_idx = max(s.index for s in guards.SPECS)
        spec_by_idx = {s.index: s for s in guards.SPECS}
        inv_raw = []
        for idx in range(max_idx + 1):
            if idx in spec_by_idx:
                sp = spec_by_idx[idx]
                inv_raw.append(
                    [
                        'csv',
                        RULES,
                        sp.key_str,
                        'changed_source',
                        SYNTH_ORIG_TEXTS[sp.rule_id],
                        SYNTH_LOC_TEXTS[sp.rule_id],
                        SYNTH_STOCK_TEXTS[sp.rule_id],
                    ]
                )
            else:
                inv_raw.append(
                    [
                        'csv',
                        'data/campaign/abilities.csv',
                        f'abilities.csv#filler_{idx}$name',
                        'unchanged_file_candidate',
                        f'Filler {idx}',
                        f'填充 {idx}',
                        f'Filler {idx}',
                    ]
                )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_dir = root / 'base'
            base_audit = root / 'base-audit'
            stock_file = root / 'stock' / RULES
            orig_file = root / 'orig' / RULES
            loc_file = root / 'loc' / RULES
            inv_file = root / 'data-audit.json'
            batch_file = root / 'batch_candidates.json'

            for p, data in (
                (base_dir / 'overlay' / RULES, base_bytes),
                (stock_file, stock_bytes),
                (orig_file, orig_bytes),
                (loc_file, loc_bytes),
            ):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)

            # Add extra unrelated overlay files (+4 style file-count independence).
            for extra in ('a.txt', 'b.txt', 'sub/c.json', 'sub/d.csv'):
                ep = base_dir / 'overlay' / extra
                ep.parent.mkdir(parents=True, exist_ok=True)
                ep.write_text(f'keep:{extra}\n', encoding='utf-8')

            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(
                    [
                        [
                            'csv',
                            'data/campaign/abilities.csv',
                            'abilities.csv#filler_0$name',
                            'verified_write',
                        ]
                    ]
                )
                + '\n',
                encoding='utf-8',
            )
            inv_file.write_text(json.dumps(inv_raw), encoding='utf-8')

            base_audit.mkdir()
            mapped = [
                {
                    'kind': 'csv',
                    'path': RULES,
                    'key': s.key_str,
                    'status': 'changed_source',
                    'source': SYNTH_ORIG_TEXTS[s.rule_id],
                    'translation': SYNTH_LOC_TEXTS[s.rule_id],
                    'target': SYNTH_STOCK_TEXTS[s.rule_id],
                    'resolution': guards.PENDING_RESOLUTION,
                }
                for s in guards.SPECS
            ]
            (base_audit / 'mapped-dispositions.json').write_text(
                json.dumps(mapped, ensure_ascii=False), encoding='utf-8'
            )
            batch_file.write_text(
                json.dumps(
                    {
                        guards.BATCH_NAME: {
                            'count': len(guards.SPECS),
                            'items': [
                                {
                                    'index': str(s.index),
                                    'key': s.key_str,
                                    'rule_id': s.rule_id,
                                    'field': 'text',
                                    'audit_status': 'changed_source',
                                }
                                for s in guards.SPECS
                            ],
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding='utf-8',
            )

            out_dir = root / 'replay'
            with (
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_spacing.replay.RELOCATED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_spacing.replay.EXTENDED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_copyedit_spacing.replay.known_closures',
                    return_value={},
                ),
            ):
                cand = replay(
                    base_dir,
                    stock_file,
                    out_dir,
                    inventory_path=inv_file,
                    base_audit=base_audit,
                    batch_candidates=batch_file,
                    original_path=orig_file,
                    localization_path=loc_file,
                )
            cand_tbl = rule_rows((cand / 'overlay' / RULES).read_text(encoding='utf-8'))
            for sp in guards.APPROVED_SPECS:
                self.assertEqual(
                    cand_tbl[sp.rule_id]['text'], SYNTH_LOC_TEXTS[sp.rule_id]
                )
            for sp in guards.HELD_SPECS:
                self.assertEqual(
                    cand_tbl[sp.rule_id]['text'], SYNTH_STOCK_TEXTS[sp.rule_id]
                )

            # Negative control 1: partial receipt set rejected by verify_overlay.
            inv_map = {(r[0], r[1], r[2]): Candidate(*r) for r in inv_raw}
            from para_tranz.temporary_scripts.rc9_raid_objective_scripts.guards import (
                load_manifest as load_raids,
            )

            raid = next(e for e in load_raids().approved if e.index == 10830)
            rid = raid.rule_id
            key = raid.canonical_key
            raid_inv = inv_map | {
                key: Candidate(
                    *key,
                    'review_rule_action_or_markup',
                    raid.source,
                    raid.translation,
                    raid.source,
                )
            }
            stock = stock_tbl | {rid: stock_tbl[rid] | {'script': raid.source}}
            layer = cand_tbl | {rid: cand_tbl[rid] | {'script': raid.translation}}
            receipts = set(guards.TARGET_KEYS) | {key}
            guards.verify_overlay(raid_inv, stock, layer, receipts)
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(raid_inv, stock, layer, receipts - {key})
            for field in ('script', 'text', 'conditions'):
                with self.subTest(field=field), self.assertRaises(ReviewRequired):
                    bad = layer | {rid: layer[rid] | {field: layer[rid][field] + '!'}}
                    guards.verify_overlay(raid_inv, stock, bad, receipts)

            partial = set(guards.TARGET_KEYS[:-1])
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inv_map,
                    stock_tbl,
                    cand_tbl,
                    partial,
                    original=orig_tbl,
                    localization=loc_tbl,
                )

            # Negative control 2: receipting a held key rejected.
            with_held = set(guards.TARGET_KEYS) | {guards.HELD_KEYS[0]}
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inv_map,
                    stock_tbl,
                    cand_tbl,
                    with_held,
                    original=orig_tbl,
                    localization=loc_tbl,
                )

            # Negative control 3: already-receipted intersection fails.
            with self.assertRaises(ReviewRequired):
                guards.intersect_with_audit(
                    batch_candidates_path=batch_file,
                    base_audit_dir=base_audit,
                    base_receipts={guards.TARGET_KEYS[0]},
                )

            # Negative control 4: reconcile keeps held keys pending.
            res = reconcile(inv_map, set(guards.TARGET_KEYS), {}, {}, {})
            for hk in guards.HELD_KEYS:
                self.assertEqual(res[hk].status, 'pending')
            self.assertEqual(
                res[rule_key('kdSKConvoStart', 'text')].status, 'verified_write'
            )


if __name__ == '__main__':
    unittest.main()

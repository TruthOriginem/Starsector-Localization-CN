"""Unit tests for the B2 AddText paragraph script guards and isolated replay."""

from __future__ import annotations

import copy
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import rule_key
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

from .guards import (
    APPROVED_INDICES,
    EXCLUDED_OR_OTHER_INDICES,
    HELD_BY_ID,
    HELD_INDICES,
    HELD_SPECS,
    approvals,
    check_addtext_paragraph_script,
    load_manifest_records,
    verify_inventory,
    verify_legacy_sources,
    verify_overlay,
)
from .replay import replay


def _make_rules_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    cols = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer.writerow(cols)
    for row in rows.values():
        writer.writerow([row[c] for c in cols])
    return buf.getvalue()


def _synthetic_held_scripts() -> dict[str, tuple[str, str]]:
    return {
        'ome_askSkillsSelNoSkillAdmin': (
            'AddText "You ask $personName some questions to establish where '
            '$hisOrHer skills lie. It quickly becomes apparent that $heOrShe '
            'has no special talents, but is nonetheless a capable administrator, '
            'whose services can be had for a very reasonable fee."\n'
            '$askedSkills = true 0\nFireAll PopulateOptionsHire\nunset $askedSkills',
            'AddText "你问了 $personName 一些问题，以确定$hisOrHer的能力水平。'
            '你很快发现$heOrShe并没有什么特殊的才能。不过再怎么说$heOrShe也是'
            '一名称职的管理者，可以用较低的费用雇佣。"\n'
            '$askedSkills = true 0\nFireAll PopulateOptionsHire\nunset $askedSkills',
        ),
        'ome_askHireSelMerc': (
            'AddText "\\"The typical contract length is $mercContractDurStr days.'
            "\\n\\nI'll expect a $ome_hiringBonus credit hiring bonus, and a "
            'salary of $ome_salary credits per month.\\""\n'
            'SetTextHighlightColors hColor hColor hColor\n'
            'SetTextHighlights $mercContractDurStr $ome_hiringBonus $ome_salary\n'
            'AddText "You have $player.creditsStr credits available.\\n\\n'
            'This officer is a highly professional mercenary."\n'
            'SetTextHighlightColors hColor\n'
            'SetTextHighlights $player.creditsStr\n'
            'FireBest HireOptionSet',
            'AddText "\\"典型的合同期是 $mercContractDurStr 天。'
            '\\n\\n 我希望得到 $ome_hiringBonus 星币的签约佣金，以及 '
            '$ome_salary credit 的月薪。\\""\n'
            'SetTextHighlightColors hColor hColor hColor\n'
            'SetTextHighlights $mercContractDurStr $ome_hiringBonus $ome_salary\n'
            'AddText "你有 $player.creditsStr 星币。\\n\\n '
            '这名军官是一位高度职业化的佣兵。"\n'
            'SetTextHighlightColors hColor\n'
            'SetTextHighlights $player.creditsStr\n'
            'FireBest HireOptionSet',
        ),
        'psi_disableIfCanNotPay': (
            'SetEnabled psi_pay false\n'
            'SetTextHighlightColors bad\n'
            'SetTextHighlights $psi_credits\n'
            'AddText "Unfortunately, you\'ve only got $psi_playerCredits on hand."\n'
            'SetTextHighlights $psi_playerCredits',
            'SetEnabled psi_pay false\n'
            'SetTextHighlightColors bad\n'
            'SetTextHighlights $psi_credits\n'
            'AddText "不幸的是，你现在手头仅有 $psi_playerCredits 星币"\n'
            'SetTextHighlights $psi_playerCredits',
        ),
    }


class AddTextParagraphsGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.batch: list[Approval] = approvals()
        self.held = _synthetic_held_scripts()
        self.stock: dict[str, dict[str, str]] = {
            a.rule_id: {
                'id': a.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': f'$option == opt_{a.rule_id}',
                'script': a.source,
                'text': '',
                'options': '',
                'notes': '',
            }
            for a in self.batch
        }
        self.loc: dict[str, dict[str, str]] = copy.deepcopy(self.stock)
        for a in self.batch:
            self.loc[a.rule_id]['script'] = a.translation
        for rid, (src, zh) in self.held.items():
            self.stock[rid] = {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': f'$option == opt_{rid}',
                'script': src,
                'text': '',
                'options': '',
                'notes': '',
            }
            self.loc[rid] = copy.deepcopy(self.stock[rid])
            self.loc[rid]['script'] = zh
        self.orig = copy.deepcopy(self.stock)
        self.receipts = {('csv', RULES, a.key) for a in self.batch}

    def test_manifest_covers_exact_51_plus_3_partition(self) -> None:
        records = load_manifest_records()
        self.assertEqual(len(records), 51)
        self.assertEqual(len(self.batch), 51)
        self.assertEqual(len(HELD_SPECS), 3)
        self.assertEqual(len(APPROVED_INDICES | HELD_INDICES), 54)
        self.assertFalse(APPROVED_INDICES & HELD_INDICES)
        self.assertFalse(APPROVED_INDICES & EXCLUDED_OR_OTHER_INDICES)
        for rid, (src, zh) in self.held.items():
            self.assertIsNotNone(check_addtext_paragraph_script(src, zh), rid)

    def test_negative_controls_on_script_guard(self) -> None:
        by_id = {a.rule_id: a for a in self.batch}

        bad_color = by_id['marketPostOpenToOffPatrols'].translation.replace(
            ' bad', ' highlight'
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(
                by_id['marketPostOpenToOffPatrols'].source, bad_color
            )
        )

        dropped_color = by_id['LPTitheCheck'].translation.replace(
            ' $faction.baseColor', ''
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(by_id['LPTitheCheck'].source, dropped_color)
        )

        comment_edit = by_id['LPTithePay'].translation.replace(
            '#AddText "Lost $entity.LP_tithe credits" textEnemyColor',
            '#AddText "失去 $entity.LP_tithe 星币" textEnemyColor',
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(by_id['LPTithePay'].source, comment_edit)
        )

        non_addtext_edit = by_id['gaIntro2returnElekReward'].translation.replace(
            'AddCredits $gaIntro2_credits', 'AddCredits 99999'
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(
                by_id['gaIntro2returnElekReward'].source, non_addtext_edit
            )
        )

        no_space_hl = by_id['lkeChalcedonAskBarRespC'].translation.replace(
            '你有 $player.creditsStrC 可用。', '你有$player.creditsStrC可用。'
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(
                by_id['lkeChalcedonAskBarRespC'].source, no_space_hl
            )
        )

        dirty_brace = by_id['convDefault'].translation.replace('连接', '{连接}')
        self.assertIsNotNone(
            check_addtext_paragraph_script(by_id['convDefault'].source, dirty_brace)
        )

        quote_boundary = by_id['dstr_openComms'].translation.replace(
            '\\"感谢群星', '感谢群星'
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(
                by_id['dstr_openComms'].source, quote_boundary
            )
        )

        bad_escape = by_id['gaATGmeetCottonStart'].translation.replace(
            '不能', "can\\'t"
        )
        self.assertIsNotNone(
            check_addtext_paragraph_script(
                by_id['gaATGmeetCottonStart'].source, bad_escape
            )
        )

        self.assertIsNotNone(
            check_addtext_paragraph_script(
                by_id['convDefault'].source, by_id['convDefault'].source
            )
        )

    def test_verify_legacy_sources_and_held_checks(self) -> None:
        verify_legacy_sources(self.orig, self.loc, self.stock, batch=self.batch)

        drifted = copy.deepcopy(self.stock)
        drifted['convDefault']['conditions'] = '$changed'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(self.orig, self.loc, drifted, batch=self.batch)

        cleaned_held = copy.deepcopy(self.loc)
        cleaned_held['psi_disableIfCanNotPay']['script'] = (
            'SetEnabled psi_pay false\n'
            'SetTextHighlightColors bad\n'
            'SetTextHighlights $psi_credits\n'
            'AddText "不幸的是，你现在手头仅有 $psi_playerCredits 。"\n'
            'SetTextHighlights $psi_playerCredits'
        )
        with self.assertRaisesRegex(ReviewRequired, '意外通过'):
            verify_legacy_sources(self.orig, cleaned_held, self.stock, batch=self.batch)

    def test_verify_overlay_atomicity_and_holds(self) -> None:
        cand = copy.deepcopy(self.stock)
        for a in self.batch:
            cand[a.rule_id]['script'] = a.translation

        verify_overlay(self.stock, self.stock, set(), batch=self.batch)
        verify_overlay(self.stock, cand, self.receipts, batch=self.batch)

        partial = self.receipts - {('csv', RULES, self.batch[0].key)}
        with self.assertRaisesRegex(ReviewRequired, '全部存在或全部缺席'):
            verify_overlay(self.stock, cand, partial, batch=self.batch)

        for held in HELD_SPECS:
            with self.subTest(held=held.rule_id):
                with self.assertRaises(ReviewRequired):
                    verify_overlay(
                        self.stock,
                        cand,
                        self.receipts | {held.key},
                        batch=self.batch,
                    )
                tampered = copy.deepcopy(cand)
                tampered[held.rule_id]['script'] += ' '
                with self.assertRaises(ReviewRequired):
                    verify_overlay(
                        self.stock, tampered, self.receipts, batch=self.batch
                    )

        ctrl_drift = copy.deepcopy(cand)
        ctrl_drift['convDefault']['trigger'] = 'OpenInteractionDialog'
        with self.assertRaisesRegex(ReviewRequired, '非目标控制字段'):
            verify_overlay(self.stock, ctrl_drift, self.receipts, batch=self.batch)

    def test_synthetic_end_to_end_replay(self) -> None:
        records = load_manifest_records()
        by_idx: dict[int, tuple[tuple[str, str, str], Candidate]] = {}
        for rec in records:
            idx = int(str(rec['index']))
            key = ('csv', RULES, str(rec['key']))
            src = str(rec['source'])
            zh = str(rec['translation'])
            by_idx[idx] = (
                key,
                Candidate(*key, 'review_rule_action_or_markup', src, zh, src),
            )
        for held in HELD_SPECS:
            src, zh = self.held[held.rule_id]
            by_idx[held.index] = (
                held.key,
                Candidate(*held.key, 'review_rule_action_or_markup', src, zh, src),
            )

        max_idx = max(by_idx)
        inventory: dict[tuple[str, str, str], Candidate] = {}
        for i in range(max_idx + 1):
            if i in by_idx:
                k, c = by_idx[i]
                inventory[k] = c
            else:
                dk = rule_key(f'dummy_{i}', 'text')
                inventory[dk] = Candidate(
                    *dk, 'same_key_same_source_candidate', 'A', '甲', 'A'
                )
        verify_inventory(inventory)

        # Build isolated synthetic workspace under TEMP for replay()
        stock_csv = _make_rules_csv(self.stock)
        loc_csv = _make_rules_csv(self.loc)
        temp_root = Path(tempfile.gettempdir())
        with tempfile.TemporaryDirectory(
            prefix='rc9-addtext-para-test-', dir=temp_root
        ) as tmp:
            tmp_path = Path(tmp)
            fake_repo = tmp_path / 'repo'
            (fake_repo / 'original' / 'data' / 'campaign').mkdir(parents=True)
            (fake_repo / 'localization' / 'data' / 'campaign').mkdir(parents=True)
            (fake_repo / 'original' / RULES).write_bytes(stock_csv.encode('utf-8'))
            (fake_repo / 'localization' / RULES).write_bytes(loc_csv.encode('utf-8'))

            stock_path = tmp_path / 'stock_rules.csv'
            stock_path.write_bytes(stock_csv.encode('utf-8'))

            base_dir = tmp_path / 'base'
            (base_dir / 'overlay' / 'data' / 'campaign').mkdir(parents=True)
            (base_dir / 'overlay' / RULES).write_bytes(stock_csv.encode('utf-8'))
            (base_dir / 'overlay' / 'data' / 'other.txt').write_text(
                'keep', encoding='utf-8'
            )
            (base_dir / 'verified-mapped.json').write_text('[]\n', encoding='utf-8')
            (base_dir / 'changes.json').write_text('{}\n', encoding='utf-8')

            inv_path = tmp_path / 'inventory.json'
            inv_path.write_text(
                json.dumps(
                    [
                        [
                            c.kind,
                            c.path,
                            c.key,
                            c.status,
                            c.source,
                            c.translation,
                            c.target,
                        ]
                        for c in inventory.values()
                    ],
                    ensure_ascii=False,
                ),
                encoding='utf-8',
            )

            out_dir = tmp_path / 'replay-out'
            from unittest.mock import patch

            with (
                patch(
                    'para_tranz.temporary_scripts.rc9_addtext_paragraphs.replay.REPO',
                    fake_repo,
                ),
                patch(
                    'para_tranz.temporary_scripts.rc9_addtext_paragraphs.replay.RELOCATED',
                    {},
                ),
                patch(
                    'para_tranz.temporary_scripts.rc9_addtext_paragraphs.replay.EXTENDED',
                    {},
                ),
                patch(
                    'para_tranz.temporary_scripts.rc9_addtext_paragraphs.replay.known_closures',
                    dict,
                ),
            ):
                cand_dir = replay(
                    base_dir, stock_path, out_dir, inventory_path=inv_path
                )
            self.assertEqual(cand_dir, out_dir / 'candidate')
            result = json.loads((cand_dir / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(len(result), 51)
            ledger = json.loads(
                (cand_dir / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(ledger), 51)
            self.assertEqual(
                (cand_dir / 'overlay' / 'data' / 'other.txt').read_text(
                    encoding='utf-8'
                ),
                'keep',
            )
            self.assertIn('ome_askHireSelMerc', HELD_BY_ID)


if __name__ == '__main__':
    unittest.main()

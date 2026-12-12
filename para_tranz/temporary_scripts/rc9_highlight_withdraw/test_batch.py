"""Isolated unit, successor-base, reversibility, and negative-control tests."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from . import guards
from .replay import replay, restore_candidate, withdraw_rules_csv

REPO = Path(__file__).resolve().parents[3]

ENV_KEYS = (
    'RC9_HIGHLIGHT_WITHDRAW_BASE',
    'RC9_HIGHLIGHT_WITHDRAW_STOCK',
    'RC9_HIGHLIGHT_WITHDRAW_INVENTORY',
)

SYNTH_TEXTS: dict[str, tuple[str, str]] = {
    'BFFIulmusSedge8': (
        'Pather conspiracy.\n\nIn the $bffi_patherStationSystem.',
        '左径分子的阴谋。\n\n就在 $bffi_patherStationSystem 星系。',
    ),
    'cpmOfferTextBarUW2': (
        'Supply $cpm_needed within $cpm_missionCycles cycles.\n\n'
        '$cpm_monthlyPayment over $cpm_contractCycles cycles, total $cpm_totalPayment.',
        '供给 $cpm_needed，在 $cpm_missionCycles 内交付。\n\n'
        '$cpm_contractCycles 内每月 $cpm_monthlyPayment，总计 $cpm_totalPayment。',
    ),
    'RSOMofferTextContact': (
        'On the planet $rsom_planetName in the $rsom_systemName.\n\n'
        '$rsom_dist ly away, $rsom_marinesReq marines.',
        '在 $rsom_systemName 中的 $rsom_planetName 上。\n\n'
        '距离 $rsom_dist 光年，$rsom_marinesReq 陆战队员。',
    ),
}

SYNTH_SIBLINGS: dict[str, dict[str, str]] = {
    'cpmOfferTextBarUW2': {
        'options': 'contact_acceptBar:接受\ncontact_declineBarNoContinue:婉拒',
    },
    'RSOMofferTextContact': {
        'script': (
            '$missionId = rsom\n'
            'SetTextHighlights $rsom_planetName $rsom_systemName '
            '$rsom_dist $rsom_marinesReq\n'
            'Call $global.rsom_ref showMap "目标：$rsom_planetName"'
        ),
        'options': (
            'rsom_offerAsk2:"有需要注意的敌对舰队或者地面炮台吗？"\n'
            'contact_decline:拒绝'
        ),
    },
}


def _csv_text(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            'id',
            'trigger',
            'conditions',
            'script',
            'text',
            'options',
            'notes',
        ],
        lineterminator='\r\n',
    )
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _build_fixture(root: Path, *, extra_overlay_files: int = 0) -> dict[str, Path]:
    orig_rows: list[dict[str, str]] = []
    stock_rows: list[dict[str, str]] = []
    loc_rows: list[dict[str, str]] = []
    base_rows: list[dict[str, str]] = []
    inventory: list[list[str]] = []
    receipts: list[list[str]] = []

    by_index = {s.index: s for s in guards.SPECS}
    max_index = max(by_index)

    for idx in range(max_index + 1):
        spec = by_index.get(idx)
        if spec is None:
            rid = f'dummy_rule_{idx}'
            row = {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': f'$option == {rid}',
                'script': '',
                'text': f'Dummy {idx}',
                'options': '',
                'notes': '',
            }
            orig_rows.append(dict(row))
            stock_rows.append(dict(row))
            loc_rows.append(dict(row))
            base_rows.append(dict(row))
            inventory.append(
                [
                    'csv',
                    RULES,
                    f'rules.csv#{rid}$text',
                    'same_key_same_source_candidate',
                    f'Dummy {idx}',
                    f'占位 {idx}',
                    f'Dummy {idx}',
                ]
            )
            continue

        rid = spec.rule_id
        witness = guards.STOCK_WITNESSES[rid]
        stock_txt, zh_txt = SYNTH_TEXTS[rid]
        stock_row = {
            'id': witness['id'],
            'trigger': witness['trigger'],
            'conditions': witness['conditions'],
            'script': witness['script'],
            'text': stock_txt,
            'options': witness['options'],
            'notes': witness['notes'],
        }
        loc_row = dict(stock_row)
        loc_row['text'] = zh_txt
        base_row = dict(stock_row)
        base_row['text'] = zh_txt
        for sib_field, sib_val in SYNTH_SIBLINGS.get(rid, {}).items():
            loc_row[sib_field] = sib_val
            base_row[sib_field] = sib_val
            receipts.append(
                ['csv', RULES, f'rules.csv#{rid}${sib_field}', 'verified_write']
            )

        orig_rows.append(dict(stock_row))
        stock_rows.append(stock_row)
        loc_rows.append(loc_row)
        base_rows.append(base_row)

        inventory.append(
            [
                'csv',
                RULES,
                spec.key_str,
                'same_key_same_source_candidate',
                stock_txt,
                zh_txt,
                stock_txt,
            ]
        )
        receipts.append(['csv', RULES, spec.key_str, 'verified_write'])

    # Add an unrelated localized rule in successor base for zero collateral diff.
    unrelated_stock = {
        'id': 'RSOMofferTextContact2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rsom_offerAsk2',
        'script': '',
        'text': 'Successor unrelated text.',
        'options': 'contact_decline:Decline',
        'notes': '',
    }
    unrelated_base = dict(unrelated_stock)
    unrelated_base['text'] = '后继层无关已译正文。'
    unrelated_base['options'] = 'contact_decline:拒绝'
    stock_rows.append(unrelated_stock)
    orig_rows.append(dict(unrelated_stock))
    loc_rows.append(dict(unrelated_base))
    base_rows.append(unrelated_base)
    receipts.append(
        ['csv', RULES, 'rules.csv#RSOMofferTextContact2$text', 'verified_write']
    )
    receipts.append(
        ['csv', RULES, 'rules.csv#RSOMofferTextContact2$options', 'verified_write']
    )

    for sib_rid, sib_fields in SYNTH_SIBLINGS.items():
        for sib_field, sib_val in sib_fields.items():
            inventory.append(
                [
                    'csv',
                    RULES,
                    f'rules.csv#{sib_rid}${sib_field}',
                    'review_rule_action_or_markup',
                    guards.STOCK_WITNESSES[sib_rid][sib_field],
                    sib_val,
                    guards.STOCK_WITNESSES[sib_rid][sib_field],
                ]
            )
    inventory.append(
        [
            'csv',
            RULES,
            'rules.csv#RSOMofferTextContact2$text',
            'same_key_same_source_candidate',
            'Successor unrelated text.',
            '后继层无关已译正文。',
            'Successor unrelated text.',
        ]
    )
    inventory.append(
        [
            'csv',
            RULES,
            'rules.csv#RSOMofferTextContact2$options',
            'review_rule_action_or_markup',
            'contact_decline:Decline',
            'contact_decline:拒绝',
            'contact_decline:Decline',
        ]
    )

    stock_csv = root / 'stock' / RULES
    orig_csv = root / 'original' / RULES
    loc_csv = root / 'localization' / RULES
    base_dir = root / 'base'
    inv_path = root / 'data-audit.json'
    terms_dir = root / 'terms'

    for path, rows in (
        (stock_csv, stock_rows),
        (orig_csv, orig_rows),
        (loc_csv, loc_rows),
        (base_dir / 'overlay' / RULES, base_rows),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_csv_text(rows).encode('utf-8'))

    for sub in ('draft', 'recheck'):
        p = terms_dir / sub / 'data/campaign/rules.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            '[{"key": "rules.csv#unrelated$text", "translation": "", "stage": 0}]\n',
            encoding='utf-8',
        )

    for i in range(extra_overlay_files):
        extra = base_dir / 'overlay/data/variants' / f'extra_{i}.variant'
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text(f'{{"id": "extra_{i}"}}\n', encoding='utf-8')

    (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
    (base_dir / 'verified-mapped.json').write_text(
        json.dumps(receipts, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    inv_path.write_text(json.dumps(inventory, ensure_ascii=False), encoding='utf-8')
    return {
        'stock': stock_csv,
        'original': orig_csv,
        'localization': loc_csv,
        'base': base_dir,
        'inventory': inv_path,
        'terms': terms_dir,
    }


class TestHighlightWithdraw(unittest.TestCase):
    def test_manifest_invariants(self) -> None:
        self.assertEqual(len(guards.SPECS), 3)
        self.assertEqual([s.index for s in guards.SPECS], [3950, 8537, 9165])
        self.assertEqual(
            [s.rule_id for s in guards.SPECS],
            ['BFFIulmusSedge8', 'cpmOfferTextBarUW2', 'RSOMofferTextContact'],
        )
        self.assertEqual(len(guards.TARGET_KEY_SET), 3)
        self.assertEqual(
            guards.EXPECTED_SITES,
            (
                ('BFFIulmusSedge8', 'text'),
                ('cpmOfferTextBarUW2', 'text'),
                ('RSOMofferTextContact', 'text'),
            ),
        )

    def test_repo_legacy_sources_against_rc9_if_available(self) -> None:
        orig_path = REPO / 'original' / RULES
        loc_path = REPO / 'localization' / RULES
        stock_path = Path(
            'F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv'
        )
        if not (orig_path.is_file() and loc_path.is_file() and stock_path.is_file()):
            self.skipTest('需要本地原版 rules.csv 与仓库 original/localization')
        orig_tbl = rule_rows(guards.read_rules_file(orig_path))
        loc_tbl = rule_rows(guards.read_rules_file(loc_path))
        stock_tbl = rule_rows(guards.read_rules_file(stock_path))
        guards.verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl)

    def test_successor_replay_reversibility_and_incremental_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root, extra_overlay_files=2)
            out_dir = root / 'withdraw_out'
            with (
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_highlight_withdraw.replay.RELOCATED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_highlight_withdraw.replay.EXTENDED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_highlight_withdraw.replay.known_closures',
                    return_value={},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_highlight_withdraw.guards.RELOCATED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_highlight_withdraw.guards.EXTENDED',
                    {},
                ),
                mock.patch(
                    'para_tranz.temporary_scripts.rc9_highlight_withdraw.guards.known_closures',
                    return_value={},
                ),
            ):
                candidate = replay(
                    paths['base'],
                    paths['stock'],
                    out_dir,
                    inventory_path=paths['inventory'],
                    terms_dir=paths['terms'],
                    original_path=paths['original'],
                    localization_path=paths['localization'],
                )

                audit_dir = root / 'audit_inc'
                guards.audit_incremental(
                    inventory_path=paths['inventory'],
                    base_dir=paths['base'],
                    candidate_dir=candidate,
                    stock_path=paths['stock'],
                    output=audit_dir,
                    terms_dir=paths['terms'],
                )

                base_vm = json.loads(
                    (paths['base'] / 'verified-mapped.json').read_text(encoding='utf-8')
                )
                cand_vm = json.loads(
                    (candidate / 'verified-mapped.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(base_vm) - len(cand_vm), 3)
                removed = [row for row in base_vm if row not in cand_vm]
                self.assertEqual(
                    {row[2] for row in removed},
                    {s.key_str for s in guards.SPECS},
                )
                result_rows = json.loads(
                    (candidate / 'result.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(result_rows), 3)
                self.assertTrue(
                    all(r[3] == 'withdrawn_to_pending' for r in result_rows)
                )
                for i in range(2):
                    self.assertTrue(
                        (
                            candidate / 'overlay/data/variants' / f'extra_{i}.variant'
                        ).is_file()
                    )

                # Idempotency on withdrawn CSV
                cand_raw = guards.read_rules_file(candidate / 'overlay' / RULES)
                stock_raw = guards.read_rules_file(paths['stock'])
                idem_raw, edits, already = withdraw_rules_csv(
                    cand_raw,
                    stock_raw,
                    {k: v[1] for k, v in SYNTH_TEXTS.items()},
                    allow_already_withdrawn=True,
                )
                self.assertEqual(idem_raw, cand_raw)
                self.assertEqual(edits, [])
                self.assertEqual(already, [s.key_str for s in guards.SPECS])

                # Full round-trip restore
                restore_dir = root / 'restore_out'
                for invalid in ([], removed[:-1], removed + removed[:1]):
                    with self.assertRaises(ReviewRequired):
                        restore_candidate(
                            candidate,
                            paths['stock'],
                            restore_dir,
                            inventory_path=paths['inventory'],
                            removed_ledger_entries=invalid,
                        )
                    self.assertFalse(restore_dir.exists())
                restored = restore_candidate(
                    candidate,
                    paths['stock'],
                    restore_dir,
                    inventory_path=paths['inventory'],
                    removed_ledger_entries=removed,
                )
                self.assertEqual(
                    (restored / 'overlay' / RULES).read_bytes(),
                    (paths['base'] / 'overlay' / RULES).read_bytes(),
                )
                self.assertEqual(
                    {
                        tuple(r)
                        for r in json.loads(
                            (restored / 'verified-mapped.json').read_text(
                                encoding='utf-8'
                            )
                        )
                    },
                    {tuple(r) for r in base_vm},
                )

                summary = json.loads(
                    (audit_dir / 'summary.json').read_text(encoding='utf-8')
                )
                self.assertEqual(summary['write_receipts'], len(cand_vm))
                self.assertEqual(
                    summary['withdrawn_keys'], [s.key_str for s in guards.SPECS]
                )

    def test_shared_audit_hook_positive_and_negative_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root)
            stock_tbl = rule_rows(guards.read_rules_file(paths['stock']))
            base_tbl = rule_rows(
                guards.read_rules_file(paths['base'] / 'overlay' / RULES)
            )
            base_vm = json.loads(
                (paths['base'] / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            base_receipts = {(r[0], r[1], r[2]) for r in base_vm}
            inv_rows = json.loads(paths['inventory'].read_text(encoding='utf-8'))
            inventory = {('csv', RULES, r[2]): Candidate(*r) for r in inv_rows}

            # 1. Historical all-old (3/3 receipts + 3/3 CN texts) -> False
            self.assertFalse(
                guards.verify_audit_overlay(
                    inventory, stock_tbl, base_tbl, base_receipts
                )
            )

            # 2. New all-withdrawn (0/3 receipts + 3/3 stock texts) -> True
            withdrawn_tbl = {k: dict(v) for k, v in base_tbl.items()}
            for spec in guards.SPECS:
                withdrawn_tbl[spec.rule_id]['text'] = stock_tbl[spec.rule_id]['text']
            withdrawn_receipts = base_receipts - guards.TARGET_KEY_SET
            self.assertTrue(
                guards.verify_audit_overlay(
                    inventory, stock_tbl, withdrawn_tbl, withdrawn_receipts
                )
            )

            # 3. Mixed receipts (1/3 or 2/3 present) -> fail
            for partial in (
                withdrawn_receipts | {guards.TARGET_KEYS[0]},
                base_receipts - {guards.TARGET_KEYS[1]},
            ):
                with self.assertRaises(ReviewRequired):
                    guards.verify_audit_overlay(
                        inventory, stock_tbl, withdrawn_tbl, partial
                    )

            # 4. Mixed text state (1 unwithdrawn while 0/3 receipts) -> fail
            mixed_tbl = {k: dict(v) for k, v in withdrawn_tbl.items()}
            mixed_tbl['BFFIulmusSedge8']['text'] = base_tbl['BFFIulmusSedge8']['text']
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, mixed_tbl, withdrawn_receipts
                )

            # 5. Receipt/text mismatch (0/3 receipts + old text, or 3/3 + stock) -> fail
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, base_tbl, withdrawn_receipts
                )
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, withdrawn_tbl, base_receipts
                )

            # 6. Emptied / tampered target text -> fail
            emptied_tbl = {k: dict(v) for k, v in withdrawn_tbl.items()}
            emptied_tbl['cpmOfferTextBarUW2']['text'] = ''
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, emptied_tbl, withdrawn_receipts
                )

            # 7. Accidental deletion of target rule row -> fail
            deleted_rule_tbl = {k: dict(v) for k, v in withdrawn_tbl.items()}
            del deleted_rule_tbl['RSOMofferTextContact']
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, deleted_rule_tbl, withdrawn_receipts
                )

            # 8. Control field drift -> fail
            ctrl_tbl = {k: dict(v) for k, v in withdrawn_tbl.items()}
            ctrl_tbl['RSOMofferTextContact']['conditions'] = '$tampered'
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, ctrl_tbl, withdrawn_receipts
                )

            # 9. Sibling display column deletion or receipt deletion -> fail
            sib_text_reverted = {k: dict(v) for k, v in withdrawn_tbl.items()}
            sib_text_reverted['RSOMofferTextContact']['script'] = stock_tbl[
                'RSOMofferTextContact'
            ]['script']
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, sib_text_reverted, withdrawn_receipts
                )
            dropped_sib_receipt = withdrawn_receipts - {
                ('csv', RULES, 'rules.csv#RSOMofferTextContact$script')
            }
            with self.assertRaises(ReviewRequired):
                guards.verify_audit_overlay(
                    inventory, stock_tbl, withdrawn_tbl, dropped_sib_receipt
                )

            # 10. Collateral deletion of unrelated rule or unrelated receipt -> fail
            dropped_unrelated_receipt = withdrawn_receipts - {
                ('csv', RULES, 'rules.csv#RSOMofferTextContact2$text')
            }
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inventory,
                    stock_tbl,
                    withdrawn_tbl,
                    dropped_unrelated_receipt,
                    base_overlay=base_tbl,
                    base_receipts=base_receipts,
                )
            mutated_unrelated_tbl = {k: dict(v) for k, v in withdrawn_tbl.items()}
            mutated_unrelated_tbl['RSOMofferTextContact2']['text'] = '误删旁列'
            with self.assertRaises(ReviewRequired):
                guards.verify_overlay(
                    inventory,
                    stock_tbl,
                    mutated_unrelated_tbl,
                    withdrawn_receipts,
                    base_overlay=base_tbl,
                    base_receipts=base_receipts,
                )

    def test_verify_terms_draft_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = _build_fixture(root)
            guards.verify_terms_draft_clean(paths['terms'])

            # Re-export into recheck with stage=0 & empty translation is allowed.
            recheck_p = paths['terms'] / 'recheck/data/campaign/rules.json'
            recheck_p.write_text(
                json.dumps(
                    [
                        {
                            'key': 'rules.csv#BFFIulmusSedge8$text',
                            'original': 'orig',
                            'translation': '',
                            'stage': 0,
                        }
                    ]
                ),
                encoding='utf-8',
            )
            guards.verify_terms_draft_clean(paths['terms'])

            # Non-empty translation or non-zero stage in recheck must fail.
            recheck_p.write_text(
                json.dumps(
                    [
                        {
                            'key': 'rules.csv#BFFIulmusSedge8$text',
                            'original': 'orig',
                            'translation': '旧译',
                            'stage': 1,
                        }
                    ]
                ),
                encoding='utf-8',
            )
            with self.assertRaises(ReviewRequired):
                guards.verify_terms_draft_clean(paths['terms'])

            # Draft overlap must fail.
            (paths['terms'] / 'draft/data/campaign/rules.json').write_text(
                json.dumps(
                    [
                        {
                            'key': 'rules.csv#cpmOfferTextBarUW2$text',
                            'original': 'orig',
                            'translation': '',
                            'stage': 0,
                        }
                    ]
                ),
                encoding='utf-8',
            )
            with self.assertRaises(ReviewRequired):
                guards.verify_terms_draft_clean(paths['terms'])

    def test_env_real_replay_when_configured(self) -> None:
        if not all(k in os.environ for k in ENV_KEYS):
            self.skipTest('未设置 RC9_HIGHLIGHT_WITHDRAW_* 环境变量，跳过实库集成测试')
        base = Path(os.environ['RC9_HIGHLIGHT_WITHDRAW_BASE'])
        stock = Path(os.environ['RC9_HIGHLIGHT_WITHDRAW_STOCK'])
        inventory = Path(os.environ['RC9_HIGHLIGHT_WITHDRAW_INVENTORY'])
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / 'out'
            cand = replay(base, stock, out_dir, inventory_path=inventory)
            self.assertTrue((cand / 'verified-mapped.json').is_file())


if __name__ == '__main__':
    unittest.main()

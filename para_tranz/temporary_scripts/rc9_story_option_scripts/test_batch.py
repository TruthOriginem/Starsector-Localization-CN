"""Isolated unit tests for the 39-approved / 3-held B4 SetStoryOption script batch."""

from __future__ import annotations

import copy
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired

from .guards import (
    APPROVED_INDICES,
    HELD_INDICES,
    Key,
    approvals,
    load_manifest,
    verify_legacy_sources,
    verify_option_associations,
    verify_overlay,
    verify_story_option_script_diff,
)
from .replay import replay


def _write_rules_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(newline='')
    fieldnames = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    path.write_bytes(buf.getvalue().encode('utf-8'))


class StoryOptionScriptsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()
        self.batch = approvals()
        self.stock: dict[str, dict[str, str]] = {}
        self.loc: dict[str, dict[str, str]] = {}
        for item in self.manifest.approved:
            self.stock[item.rule_id] = {
                'id': item.rule_id,
                'trigger': 'TestTrigger',
                'conditions': '',
                'script': item.source,
                'text': f'EN text {item.rule_id}',
                'options': (
                    ''
                    if item.option_owner_id != item.rule_id
                    else f'{item.option_id}:EN option'
                ),
                'notes': '',
            }
            self.loc[item.rule_id] = {
                **self.stock[item.rule_id],
                'script': item.translation,
            }
        for held in self.manifest.held:
            self.stock[held.rule_id] = {
                'id': held.rule_id,
                'trigger': 'TestTrigger',
                'conditions': '',
                'script': held.source,
                'text': f'EN text {held.rule_id}',
                'options': f'{held.option_id}:EN option',
                'notes': '',
            }
            self.loc[held.rule_id] = {
                **self.stock[held.rule_id],
                'script': held.rc8_translation,
            }
        self.stock['gaVIPRevengeOpenComm'] = {
            'id': 'gaVIPRevengeOpenComm',
            'trigger': 'OpenCommLink',
            'conditions': '',
            'script': 'FireBest GAVIPRevSetStoryOption',
            'text': 'EN revenge text',
            'options': 'gaVIP_revTrick:"Good, you\'re here."',
            'notes': '',
        }
        self.loc['gaVIPRevengeOpenComm'] = dict(self.stock['gaVIPRevengeOpenComm'])

        self.overlay = copy.deepcopy(self.stock)
        for item in self.manifest.approved:
            self.overlay[item.rule_id]['script'] = item.translation
        self.receipts: set[Key] = set(self.manifest.approved_keys)

    def test_manifest_counts_and_disjoint_sets(self) -> None:
        self.assertEqual(len(self.manifest.approved), 39)
        self.assertEqual(len(self.manifest.held), 3)
        self.assertEqual(len(self.batch), 39)
        self.assertFalse(APPROVED_INDICES & HELD_INDICES)
        self.assertEqual(
            {h.rule_id for h in self.manifest.held},
            {'gaVIPMercOption6', 'fwtOpenCommPirates', 'fwtOpenCommPatherAggroNoPay'},
        )

    def test_script_diff_parser_positive_and_negative(self) -> None:
        verify_story_option_script_diff(
            'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
            'SetStoryOption foo 1 bar general "欺骗 $entity.x "',
            context='ok_5arg',
        )
        verify_story_option_script_diff(
            'SetStoryOption foo general "Bluffed"',
            'SetStoryOption foo general "欺骗"',
            context='ok_3arg',
        )
        for bad_src, bad_zh in [
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo2 1 bar general "欺骗 $entity.x"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo 2 bar general "欺骗 $entity.x"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo 1 baz general "欺骗 $entity.x"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo 1 bar combat "欺骗 $entity.x"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo general "欺骗 $entity.x"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo 1 bar general "欺骗 $entity.y"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed $entity.x"',
                'SetStoryOption foo 1 bar general "欺骗"',
            ),
            (
                'SetStoryOption foo 1 bar general "Bluffed"',
                'SetStoryOption foo 1 bar general "Bluffed"',
            ),
            (
                'ShowImageVisual img\nSetStoryOption foo 1 bar general "Bluffed"',
                'ShowImageVisual img2\nSetStoryOption foo 1 bar general "欺骗"',
            ),
        ]:
            with self.subTest(bad_zh=bad_zh):
                with self.assertRaises(ReviewRequired):
                    verify_story_option_script_diff(bad_src, bad_zh, context='negative')

    def test_option_associations_guard(self) -> None:
        verify_option_associations(self.stock, manifest=self.manifest)
        missing_opt = copy.deepcopy(self.stock)
        missing_opt['gaVIPRevengeOpenComm']['options'] = 'cutCommLink:Leave'
        with self.assertRaisesRegex(ReviewRequired, 'gaVIP_revTrick'):
            verify_option_associations(missing_opt, manifest=self.manifest)

    def test_legacy_sources_guard(self) -> None:
        verify_legacy_sources(self.stock, self.loc, self.stock, manifest=self.manifest)
        bad_loc = copy.deepcopy(self.loc)
        bad_loc[self.manifest.approved[0].rule_id]['script'] = self.stock[
            self.manifest.approved[0].rule_id
        ]['script']
        with self.assertRaisesRegex(
            ReviewRequired, 'RC8 原文、旧译或 RC9 控制字段不符'
        ):
            verify_legacy_sources(
                self.stock, bad_loc, self.stock, manifest=self.manifest
            )

        bad_ctrl = copy.deepcopy(self.stock)
        bad_ctrl[self.manifest.approved[0].rule_id]['conditions'] = '$extraFlag'
        with self.assertRaisesRegex(
            ReviewRequired, 'RC8 原文、旧译或 RC9 控制字段不符'
        ):
            verify_legacy_sources(
                self.stock, self.loc, bad_ctrl, manifest=self.manifest
            )

    def test_overlay_allows_concurrent_sibling_text_and_options_reuse(self) -> None:
        # Both pre-apply (0 receipts) and post-apply (39 receipts) pass.
        verify_overlay(self.stock, self.stock, set(), manifest=self.manifest)
        verify_overlay(self.stock, self.overlay, self.receipts, manifest=self.manifest)

        # Simulate concurrent 678 / #7444 reuse translating $text and $options
        # on the same rule rows (including held rules' sibling columns).
        concurrent = copy.deepcopy(self.overlay)
        for rid, row in concurrent.items():
            row['text'] = f'中文同行正文 {rid}'
            if row['options']:
                row['options'] = row['options'].replace('EN option', '中文选项')
        verify_overlay(self.stock, concurrent, self.receipts, manifest=self.manifest)

        concurrent_base = copy.deepcopy(self.stock)
        concurrent_base['gaKAPatrolWarrant']['text'] = '中文同行正文'
        verify_overlay(self.stock, concurrent_base, set(), manifest=self.manifest)

    def test_overlay_rejects_partial_receipts_mutations_and_held_writes(self) -> None:
        one_receipt = {next(iter(self.receipts))}
        with self.assertRaisesRegex(ReviewRequired, '回执不完整'):
            verify_overlay(
                self.stock, self.overlay, one_receipt, manifest=self.manifest
            )

        missing_one = set(self.receipts) - one_receipt
        with self.assertRaisesRegex(ReviewRequired, '回执不完整'):
            verify_overlay(
                self.stock, self.overlay, missing_one, manifest=self.manifest
            )

        with self.assertRaisesRegex(ReviewRequired, '脚本译文或回执状态不符'):
            verify_overlay(
                self.stock, self.stock, self.receipts, manifest=self.manifest
            )

        for rid, before, after in [
            (
                'shroudedSubstrateBegin',
                'ShowImageVisual shrouded_weapon_assembly\n',
                '',
            ),
            ('shroudedSubstrateBegin', 'technology', 'general'),
            ('gaATGluddicScan41', 'SetTextHighlights 50', 'SetTextHighlights 60'),
            ('gaATGluddicScan41', 'FireBest GAATGluddicScanSupplyCheck', ''),
            ('gaDAPirateOpenComm', '$gaDA_widget', '$gaDA_other'),
            ('pwiOpenComm', '$entity.pwi_item', '$entity.other'),
            (
                'gaRRChurchGreeting2',
                'DoCanAffordCheck $gaRR_costNormal gaRR_acceptChurch false',
                '',
            ),
            ('PKHackMenuSel', 'FireBest PKRelayCheckTTCommission', ''),
        ]:
            with self.subTest(rid=rid, before=before):
                bad = copy.deepcopy(self.overlay)
                self.assertIn(before, bad[rid]['script'])
                bad[rid]['script'] = bad[rid]['script'].replace(before, after, 1)
                with self.assertRaises(ReviewRequired):
                    verify_overlay(
                        self.stock, bad, self.receipts, manifest=self.manifest
                    )

        bad_ctrl = copy.deepcopy(self.overlay)
        bad_ctrl['mercs_leavingOptions']['conditions'] = '$changed'
        with self.assertRaisesRegex(ReviewRequired, '控制字段'):
            verify_overlay(self.stock, bad_ctrl, self.receipts, manifest=self.manifest)

        for held in self.manifest.held:
            with self.subTest(held=held.rule_id):
                bad_held = copy.deepcopy(self.overlay)
                bad_held[held.rule_id]['script'] = held.rc8_translation
                with self.assertRaises(ReviewRequired):
                    verify_overlay(
                        self.stock, bad_held, self.receipts, manifest=self.manifest
                    )
                with self.assertRaises(ReviewRequired):
                    verify_overlay(
                        self.stock,
                        self.overlay,
                        self.receipts | {held.receipt_key},
                        manifest=self.manifest,
                    )

    def test_synthetic_end_to_end_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_dir = root / 'orig'
            loc_dir = root / 'loc'
            stock_dir = root / 'stock'
            base_dir = root / 'base'

            stock_rows = list(self.stock.values())
            loc_rows = list(self.loc.values())
            base_rows = copy.deepcopy(stock_rows)
            # Simulate sibling $text already localized in base on #5189 / #6850 / #9382.
            for row in base_rows:
                if row['id'] in {
                    'gaKAPatrolWarrant',
                    'gaATGluddicScan41',
                    'fwtOpenCommPirates',
                }:
                    row['text'] = f'已翻译同行正文 {row["id"]}'

            _write_rules_csv(orig_dir / RULES, stock_rows)
            _write_rules_csv(loc_dir / RULES, loc_rows)
            _write_rules_csv(stock_dir / RULES, stock_rows)
            _write_rules_csv(base_dir / 'overlay' / RULES, base_rows)
            extra = base_dir / 'overlay/data/strings/descriptions.csv'
            extra.parent.mkdir(parents=True, exist_ok=True)
            extra.write_text('id,type,text1\nfoo,SHIP,中文\n', encoding='utf-8')
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(
                    [
                        [
                            'csv',
                            RULES,
                            'rules.csv#gaKAPatrolWarrant$text',
                            'verified_write',
                        ]
                    ]
                ),
                encoding='utf-8',
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')

            out_dir = Path(tempfile.gettempdir()) / f'rc9_story_opt_test_{root.name}'
            self.assertFalse(out_dir.exists())
            try:
                candidate = replay(
                    base_dir,
                    stock_dir,
                    out_dir,
                    orig_root=orig_dir,
                    loc_root=loc_dir,
                )
                self.assertEqual(
                    (candidate / 'overlay/data/strings/descriptions.csv').read_bytes(),
                    extra.read_bytes(),
                )
                result_rows = json.loads(
                    (candidate / 'result.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(result_rows), 39)
                ledger_rows = json.loads(
                    (candidate / 'verified-mapped.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(ledger_rows), 40)

                # Replay on already-applied candidate must reject overlapping receipts.
                with self.assertRaisesRegex(ReviewRequired, '重叠'):
                    replay(
                        candidate,
                        stock_dir,
                        Path(tempfile.gettempdir())
                        / f'rc9_story_opt_test2_{root.name}',
                        orig_root=orig_dir,
                        loc_root=loc_dir,
                    )
            finally:
                if out_dir.exists():
                    import shutil

                    shutil.rmtree(out_dir)


if __name__ == '__main__':
    unittest.main()

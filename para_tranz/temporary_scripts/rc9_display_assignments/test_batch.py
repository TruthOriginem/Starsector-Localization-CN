"""Isolated unit tests for the 16 RC9 display-assignment script entries."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import Candidate
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    ReviewRequired,
    normalize,
)

from .guards import (
    EXPECTED_APPROVED_COUNT,
    EXPECTED_GAOP_COUNT,
    EXPECTED_HELD_COUNT,
    EXPECTED_SALVAGE_COUNT,
    EXPECTED_TOTAL_COUNT,
    HOLD_CATEGORIES,
    SUBCAT_GAOP,
    SUBCAT_SALVAGE,
    DisplayAssignmentEntry,
    DisplayAssignmentManifest,
    Key,
    _parse_entry,
    load_manifest,
    verify_audit_overlay,
    verify_legacy_sources,
    verify_overlay,
)
from .replay import replay


def _rules_csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    fields = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator='\r\n')
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


def _build_synthetic_tables(
    mf: DisplayAssignmentManifest,
) -> tuple[
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
]:
    orig: dict[str, dict[str, str]] = {}
    loc: dict[str, dict[str, str]] = {}
    stock: dict[str, dict[str, str]] = {}

    for e in mf.all_entries:
        orig[e.rule_id] = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc8,
            'script': e.source,
            'text': 'English body' if e.rule_id == 'salRuins_noHostileNearby' else '',
            'options': e.options_rc8,
            'notes': e.notes_rc8,
        }
        loc[e.rule_id] = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc8,
            'script': e.translation,
            'text': '中文正文' if e.rule_id == 'salRuins_noHostileNearby' else '',
            'options': e.options_rc8,
            'notes': e.notes_rc8,
        }
        stock[e.rule_id] = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc9,
            'script': e.source,
            'text': 'English body' if e.rule_id == 'salRuins_noHostileNearby' else '',
            'options': e.options_rc9,
            'notes': e.notes_rc9,
        }

    context_rows = [
        (
            'GS_AI_CORES_open',
            'OpenInteractionDialog',
            '$gsType == GS_AI_CORES',
            '',
            '',
            'GS_AI_CORES_cont1:Explore',
        ),
        (
            'GS_TRI_TACHYON_open',
            'OpenInteractionDialog',
            '$gsType == GS_TRI_TACHYON',
            '',
            '',
            'GS_TRI_TACHYON_cont1:Explore',
        ),
        (
            'GS_ADVENTURERS_open',
            'OpenInteractionDialog',
            '$gsType == GS_ADVENTURERS',
            '',
            '',
            'GS_ADVENTURERS_cont1:Explore',
        ),
        (
            'GS_OPIS_open',
            'OpenInteractionDialog',
            '$gsType == GS_OPIS',
            '',
            '',
            'GS_OPIS_cont1:Explore',
        ),
        (
            'GS_PIRATES_open',
            'OpenInteractionDialog',
            '$gsType == GS_PIRATES',
            '',
            '',
            'GS_PIRATES_cont1:Explore',
        ),
        (
            'GS_ZGR_MERC_open',
            'OpenInteractionDialog',
            '$gsType == GS_ZGR_MERC',
            '',
            '',
            'GS_ZGR_MERC_cont1:Explore',
        ),
        (
            'GS_ACADEMY_open',
            'OpenInteractionDialog',
            '$gsType == GS_ACADEMY',
            '',
            '',
            'GS_ACADEMY_cont1:Explore',
        ),
        (
            'sal_default',
            'OpenInteractionDialog',
            '$tag:salvageable',
            'SalvageGenFromSeed\nFireBest SalvageCheckHostile',
            '',
            '',
        ),
        (
            'salRuins_scattered',
            'PopulateOptions',
            '$market.mc:ruins_scattered',
            'FireBest DisableRuinsExploreIfNeeded',
            '',
            '5:salExplore:Explore',
        ),
        (
            'sal_defaultLeave1',
            'PopulateSalvageOptions1',
            '',
            'SetShortcut defaultLeave ESCAPE',
            '',
            '100:defaultLeave:$salvageLeaveText',
        ),
        (
            'sal_showRatingAndCostUnable',
            'BeginSalvage',
            '$canNotSalvage',
            '',
            '',
            '100:defaultLeave:$salvageLeaveText',
        ),
        (
            'sal_optionLeave',
            'PopulateSalvageOptions2',
            '',
            'SetShortcut defaultLeave ESCAPE',
            '',
            '100:defaultLeave:$salvageLeaveText',
        ),
        (
            'defaultLeave',
            'DialogOptionSelected',
            '$option == defaultLeave',
            'DismissDialog',
            '',
            '',
        ),
        (
            'salRuins_leaveToMenu',
            'DialogOptionSelected',
            '$option == defaultLeave score:1000\n$leaveGoesToMenu',
            'unset $leaveGoesToMenu\nFireAll PopulateOptions',
            '',
            '',
        ),
        (
            'gaOpPlanetRogueAI',
            'DialogOptionSelected',
            '$option == gaOp_scan\n$gaOp_variation == ROGUE_AI',
            '',
            'Scan...',
            'gaOp_rogueCont:Continue',
        ),
        (
            'gaOpPlanetRogueAICont',
            'DialogOptionSelected',
            '$option == gaOp_rogueCont',
            'FireBest GAOpUpdateBizarreProject',
            'Transmission...',
            'gaOp_rogueCont2:Continue',
        ),
        (
            'gaOpPlanetRogueAICont2',
            'DialogOptionSelected',
            '$option == gaOp_rogueCont2',
            '',
            'It is forcing the researchers to work on $gaOp_bizarreProjectStr.',
            'gaOp_rogueCont3:Continue',
        ),
        (
            'gaOpPlanetRogueAICont3',
            'DialogOptionSelected',
            '$option == gaOp_rogueCont3',
            'FireBest GAOpAIMainMenu',
            'Help us...',
            '',
        ),
    ]
    for rid, trig, cond, scr, txt, opt in context_rows:
        row = {
            'id': rid,
            'trigger': trig,
            'conditions': cond,
            'script': scr,
            'text': txt,
            'options': opt,
            'notes': '',
        }
        orig[rid] = dict(row)
        loc[rid] = dict(row)
        stock[rid] = dict(row)
    return orig, loc, stock


def _synthetic_held_entry(
    category: str, rid: str = 'sal_noHostileNearby'
) -> DisplayAssignmentEntry:
    return _parse_entry(
        {
            'index': 9999,
            'key': f'rules.csv#{rid}$script',
            'id': rid,
            'subcat': SUBCAT_SALVAGE,
            'variable': '$salvageLeaveText',
            'trigger': 'SalvageCheckHostile',
            'conditions_rc8': '!HostileFleetNearbyAndAware',
            'conditions_rc9': '!HostileFleetNearbyAndAware',
            'options_rc8': '',
            'options_rc9': '',
            'notes_rc8': '',
            'notes_rc9': '',
            'source': '$salvageLeaveText = Leave 0\nFireAll PopulateSalvageOptions1',
            'legacy_translation': (
                '$salvageLeaveText = 离开 0\nFireAll PopulateSalvageOptions1'
            ),
            'expected_display_value': '离开',
            'expected_expire': '0',
            'hold_category': category,
            'reason': f'合成测试留审分类：{category}',
            'non_utf8_bytes': {},
        },
        approved=False,
    )


class DisplayAssignmentsBatchUnitTest(unittest.TestCase):
    def test_manifest_counts_and_disjoint_sets(self) -> None:
        mf = load_manifest()
        self.assertEqual(len(mf.approved), EXPECTED_APPROVED_COUNT)
        self.assertEqual(len(mf.held), EXPECTED_HELD_COUNT)
        self.assertEqual(len(mf.all_entries), EXPECTED_TOTAL_COUNT)
        self.assertFalse(mf.approved_keys & mf.held_keys)
        salvage_ids = {e.rule_id for e in mf.approved if e.subcat == SUBCAT_SALVAGE}
        gaop_ids = {e.rule_id for e in mf.approved if e.subcat == SUBCAT_GAOP}
        self.assertEqual(len(salvage_ids), EXPECTED_SALVAGE_COUNT)
        self.assertEqual(len(gaop_ids), EXPECTED_GAOP_COUNT)
        self.assertEqual(
            salvage_ids,
            {
                'GS_AI_CORES_cont2Sel',
                'GS_TRI_TACHYON_cont3Sel',
                'GS_ADVENTURERS_cont2Sel',
                'GS_OPIS_cont3Sel',
                'GS_PIRATES_cont2Sel',
                'GS_ZGR_MERC_cont5Sel',
                'GS_ACADEMY_cont7Sel',
                'sal_noHostileNearby',
                'salRuins_noHostileNearby',
            },
        )
        self.assertEqual(
            gaop_ids,
            {f'gaOpPlanetRogueAIProject{i}' for i in range(7)},
        )

    def test_hold_category_schema_and_assignment_guards(self) -> None:
        self.assertEqual(HOLD_CATEGORIES, {'retranslate', 'control', 'unreachable'})
        for cat in sorted(HOLD_CATEGORIES):
            held = _synthetic_held_entry(cat)
            self.assertFalse(held.approved)
            self.assertEqual(held.hold_category, cat)
            with self.assertRaises(ReviewRequired):
                held.to_approval()

        with self.assertRaises(ReviewRequired):
            _synthetic_held_entry('invalid_category')

        # Reject unescaped $var or unclosed quote in approved script assignment.
        base_raw = {
            'index': 7789,
            'key': 'rules.csv#gaOpPlanetRogueAIProject0$script',
            'id': 'gaOpPlanetRogueAIProject0',
            'subcat': SUBCAT_GAOP,
            'variable': '$gaOp_bizarreProjectStr',
            'trigger': 'GAOpUpdateBizarreProject',
            'conditions_rc8': '$gaOp_bizarreProject == 0',
            'conditions_rc9': '$gaOp_bizarreProject == 0',
            'options_rc8': '',
            'options_rc9': '',
            'notes_rc8': '',
            'notes_rc9': '',
            'source': '$gaOp_bizarreProjectStr = "source"',
            'translation': '$gaOp_bizarreProjectStr = "含变量 $badVar"',
            'expected_display_value': '含变量 $badVar',
            'expected_expire': None,
            'non_utf8_bytes': {},
        }
        with self.assertRaises(ReviewRequired):
            _parse_entry(base_raw, approved=True)

        with self.assertRaises(ReviewRequired):
            _parse_entry(
                {**base_raw, 'translation': '$gaOp_bizarreProjectStr = "未闭合'},
                approved=True,
            )

    def test_verify_legacy_sources_and_equality_blocks(self) -> None:
        mf = load_manifest()
        orig, loc, stock = _build_synthetic_tables(mf)
        verify_legacy_sources(orig, loc, stock, manifest=mf)

        # Rejects accidental equality comparison on display variables.
        for expr in ('$salvageLeaveText == Leave', '$gaOp_bizarreProjectStr != foo'):
            bad_stock = {rid: dict(row) for rid, row in stock.items()}
            bad_stock['sal_optionLeave']['conditions'] = expr
            with self.assertRaises(ReviewRequired):
                verify_legacy_sources(orig, loc, bad_stock, manifest=mf)

        # Rejects missing consumer reference.
        bad_opt = {rid: dict(row) for rid, row in stock.items()}
        bad_opt['sal_optionLeave']['options'] = '100:defaultLeave:Leave'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_opt, manifest=mf)

        bad_cont2 = {rid: dict(row) for rid, row in stock.items()}
        bad_cont2['gaOpPlanetRogueAICont2']['text'] = 'No variable here.'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_cont2, manifest=mf)

    def test_verify_overlay_allows_sibling_columns_and_enforces_holds(self) -> None:
        mf = load_manifest()
        _, _, stock = _build_synthetic_tables(mf)
        overlay = {rid: dict(row) for rid, row in stock.items()}

        # Pre-apply passes even when sibling columns are already translated.
        overlay['GS_AI_CORES_cont2Sel']['text'] = '已译正文'
        overlay['GS_AI_CORES_cont2Sel']['options'] = (
            'salExplore:评估舰船的打捞价值\ndefaultLeave:离开'
        )
        overlay['salRuins_noHostileNearby']['text'] = '已译废墟正文'
        overlay['gaOpPlanetRogueAICont2']['text'] = (
            '它正强迫研究人员$gaOp_bizarreProjectStr\n\n已译结尾。'
        )
        verify_overlay(stock, overlay, set(), manifest=mf)

        # Post-apply passes with all 16 receipts + extra subsequent receipts.
        for item in mf.approved:
            overlay[item.rule_id]['script'] = item.translation
        receipts: set[Key] = set(mf.approved_keys) | {
            ('csv', RULES, 'rules.csv#GS_AI_CORES_cont2Sel$text'),
            ('csv', RULES, 'rules.csv#gaOpPlanetRogueAICont2$text'),
        }
        verify_overlay(stock, overlay, receipts, manifest=mf)

        # Rejects partial receipts.
        partial = set(mf.approved_keys) - {mf.approved[0].canonical_key}
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, overlay, partial, manifest=mf)

        # Rejects control field drift.
        bad_ctrl = {rid: dict(row) for rid, row in overlay.items()}
        bad_ctrl['sal_noHostileNearby']['conditions'] = 'true'
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, bad_ctrl, receipts, manifest=mf)

        # Held-entry negative controls across all 3 hold categories.
        for cat in sorted(HOLD_CATEGORIES):
            held_item = _synthetic_held_entry(cat, 'sal_noHostileNearby')
            sub_mf = DisplayAssignmentManifest(
                approved=tuple(
                    e for e in mf.approved if e.rule_id != 'sal_noHostileNearby'
                ),
                held=(held_item,),
            )
            sub_overlay = {rid: dict(row) for rid, row in overlay.items()}
            sub_overlay['sal_noHostileNearby']['script'] = held_item.source
            sub_receipts = set(sub_mf.approved_keys)
            verify_overlay(stock, sub_overlay, sub_receipts, manifest=sub_mf)

            # Rejects held key in receipts.
            with self.assertRaises(ReviewRequired):
                verify_overlay(
                    stock,
                    sub_overlay,
                    sub_receipts | {held_item.canonical_key},
                    manifest=sub_mf,
                )

            # Rejects held script modification.
            bad_held = {rid: dict(row) for rid, row in sub_overlay.items()}
            bad_held['sal_noHostileNearby']['script'] = held_item.translation
            with self.assertRaises(ReviewRequired):
                verify_overlay(stock, bad_held, sub_receipts, manifest=sub_mf)

    def test_verify_audit_overlay_alignment_and_mismatch(self) -> None:
        mf = load_manifest()
        _, _, stock = _build_synthetic_tables(mf)
        overlay = {rid: dict(row) for rid, row in stock.items()}
        inventory: dict[Key, Candidate] = {
            e.canonical_key: Candidate(
                kind='csv',
                path=RULES,
                key=e.key,
                status='review_rule_action_or_markup',
                source=normalize(e.source),
                translation=normalize(e.translation),
                target=normalize(e.source),
            )
            for e in mf.all_entries
        }
        verify_audit_overlay(inventory, stock, overlay, set(), manifest=mf)

        for item in mf.approved:
            overlay[item.rule_id]['script'] = item.translation
        verify_audit_overlay(
            inventory, stock, overlay, set(mf.approved_keys), manifest=mf
        )

        bad_inv = dict(inventory)
        first = mf.approved[0]
        bad_inv[first.canonical_key] = Candidate(
            kind='csv',
            path=RULES,
            key=first.key,
            status='changed_source',
            source=normalize(first.source),
            translation=normalize(first.translation),
            target=normalize(first.source),
        )
        with self.assertRaises(ReviewRequired):
            verify_audit_overlay(
                bad_inv, stock, overlay, set(mf.approved_keys), manifest=mf
            )

    def test_replay_idempotent_reversible_successor_and_reconciles(self) -> None:
        mf = load_manifest()
        orig, loc, stock = _build_synthetic_tables(mf)

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            base_dir = root / 'base'
            (base_dir / 'overlay' / 'data' / 'campaign').mkdir(parents=True)
            (base_dir / 'overlay' / 'data' / 'extra_successor.txt').write_text(
                'successor-untouched\n', encoding='utf-8'
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')

            prior_key: Key = (
                'csv',
                RULES,
                'rules.csv#gaOpPlanetRogueAICont2$text',
            )
            base_ledger = [['csv', RULES, prior_key[2], 'verified_write']]
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(base_ledger, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
            )

            stock_csv = root / 'stock' / RULES
            stock_csv.parent.mkdir(parents=True)
            orig_csv = root / 'orig' / RULES
            orig_csv.parent.mkdir(parents=True)
            loc_csv = root / 'loc' / RULES
            loc_csv.parent.mkdir(parents=True)

            stock_csv.write_bytes(_rules_csv(list(stock.values())).encode('utf-8'))
            orig_csv.write_bytes(_rules_csv(list(orig.values())).encode('utf-8'))
            loc_csv.write_bytes(_rules_csv(list(loc.values())).encode('utf-8'))

            # Successor base already has sibling columns translated on target rows.
            base_rows = {rid: dict(row) for rid, row in stock.items()}
            base_rows['GS_AI_CORES_cont2Sel']['text'] = '已译正文'
            base_rows['GS_AI_CORES_cont2Sel']['options'] = (
                'salExplore:评估\ndefaultLeave:离开'
            )
            base_rows['gaOpPlanetRogueAICont2']['text'] = (
                '它正强迫研究人员$gaOp_bizarreProjectStr\n\n已译。'
            )
            (base_dir / 'overlay' / RULES).write_bytes(
                _rules_csv(list(base_rows.values())).encode('utf-8')
            )

            inv_rows = [
                [
                    'csv',
                    RULES,
                    prior_key[2],
                    'same_key_same_source_candidate',
                    stock['gaOpPlanetRogueAICont2']['text'],
                    base_rows['gaOpPlanetRogueAICont2']['text'],
                    stock['gaOpPlanetRogueAICont2']['text'],
                ],
                *[
                    [
                        'csv',
                        RULES,
                        e.key,
                        'review_rule_action_or_markup',
                        normalize(e.source),
                        normalize(e.translation),
                        normalize(e.source),
                    ]
                    for e in mf.all_entries
                ],
            ]
            inv_path = root / 'inventory.json'
            inv_path.write_text(
                json.dumps(inv_rows, ensure_ascii=False), encoding='utf-8'
            )

            base_audit_dir = root / 'base_audit'
            base_audit_dir.mkdir()
            dispositions = [
                {
                    'kind': 'csv',
                    'path': RULES,
                    'key': e.key,
                    'status': 'review_rule_action_or_markup',
                    'resolution': {'status': 'pending'},
                }
                for e in mf.all_entries
            ]
            (base_audit_dir / 'mapped-dispositions.json').write_text(
                json.dumps(dispositions, ensure_ascii=False), encoding='utf-8'
            )

            tsv_path = root / 'classified.tsv'
            with tsv_path.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f, delimiter='\t', lineterminator='\n')
                w.writerow(
                    [
                        'index',
                        'key',
                        'rule_id',
                        'field',
                        'audit_status',
                        'other_team',
                        'subcat',
                        'actionability',
                    ]
                )
                for e in mf.all_entries:
                    w.writerow(
                        [
                            e.index,
                            e.key,
                            e.rule_id,
                            'script',
                            'review_rule_action_or_markup',
                            'False',
                            e.subcat,
                            'manual_review',
                        ]
                    )

            out_dir = root / 'out'
            out_dir2 = root / 'out2'
            out_dir3 = root / 'out3'
            cand = replay(
                base_dir,
                stock_csv,
                out_dir,
                inventory_path=inv_path,
                base_audit_path=base_audit_dir,
                classified_tsv_path=tsv_path,
                original_path=orig_csv,
                localization_path=loc_csv,
                relocated_map={},
                closures_map={},
                extended_map={},
                manifest=mf,
            )
            cand_text = (cand / 'overlay' / RULES).read_text(encoding='utf-8')
            self.assertEqual(cand_text.count('$salvageLeaveText = 离开 0'), 8)
            self.assertEqual(cand_text.count('$salvageLeaveText = ""返回""'), 1)
            self.assertIn('已译正文', cand_text)
            self.assertEqual(
                (cand / 'overlay' / 'data' / 'extra_successor.txt').read_text(
                    encoding='utf-8'
                ),
                'successor-untouched\n',
            )

            result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(len(result), EXPECTED_APPROVED_COUNT)
            ledger = json.loads(
                (cand / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(ledger), EXPECTED_APPROVED_COUNT + 1)
            tsv_lines = (
                (cand / 'display-assignments.b64.tsv')
                .read_text(encoding='utf-8')
                .splitlines()
            )
            self.assertEqual(len(tsv_lines), EXPECTED_TOTAL_COUNT)

            # Rejects re-running against the already-applied candidate.
            with self.assertRaises(ReviewRequired):
                replay(
                    cand,
                    stock_csv,
                    out_dir2,
                    inventory_path=inv_path,
                    original_path=orig_csv,
                    localization_path=loc_csv,
                    relocated_map={},
                    closures_map={},
                    extended_map={},
                    manifest=mf,
                )

            # Rejects if base_audit reports any target key is no longer pending.
            bad_disps = json.loads(
                (base_audit_dir / 'mapped-dispositions.json').read_text(
                    encoding='utf-8'
                )
            )
            bad_disps[0]['resolution']['status'] = 'verified_write'
            (base_audit_dir / 'mapped-dispositions.json').write_text(
                json.dumps(bad_disps, ensure_ascii=False), encoding='utf-8'
            )
            with self.assertRaises(ReviewRequired):
                replay(
                    base_dir,
                    stock_csv,
                    out_dir3,
                    inventory_path=inv_path,
                    base_audit_path=base_audit_dir,
                    original_path=orig_csv,
                    localization_path=loc_csv,
                    relocated_map={},
                    closures_map={},
                    extended_map={},
                    manifest=mf,
                )

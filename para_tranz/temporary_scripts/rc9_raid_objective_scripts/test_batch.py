"""Isolated unit tests for the AddRaidObjective / mixed script verification package."""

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
    APPROVED_INDICES,
    HELD_INDICES,
    STAGE0_INDICES,
    SUBCAT_MIXED,
    SUBCAT_RAID_ONLY,
    Key,
    RaidObjectiveManifest,
    load_manifest,
    parse_add_raid_objective_line,
    stage0_retranslation_entries,
    verify_audit_overlay,
    verify_dispatch_integrity,
    verify_legacy_sources,
    verify_overlay,
    verify_raid_script_diff,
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
    mf: RaidObjectiveManifest,
) -> tuple[
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
]:
    orig: dict[str, dict[str, str]] = {}
    loc: dict[str, dict[str, str]] = {}
    stock: dict[str, dict[str, str]] = {}

    for e in mf.all_entries:
        options = ''
        if e.story_option is not None:
            options = f'{e.story_option.option_id}:Option\ndefaultLeave:Leave'
        row_base = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc9,
            'script': e.source,
            'text': '',
            'options': options,
            'notes': '',
        }
        orig[e.rule_id] = dict(row_base, conditions=e.conditions_rc8)
        loc[e.rule_id] = dict(
            row_base, conditions=e.conditions_rc8, script=e.translation
        )
        stock[e.rule_id] = dict(row_base)

    # Synthetic upstream publishers, callers, raid handlers, and SetStoryOption targets.
    extra_rows = [
        (
            'lkeRaidVirens',
            'PopulateOptions',
            '',
            '',
            '',
            'lke_virensRaidStart:Raid',
        ),
        (
            'BFFImpRaid1',
            'DialogOptionSelected',
            '',
            '',
            '',
            'bffi_mpCallRaid:Raid',
        ),
        (
            'BFFIaddStationRaidOption',
            'PopulateOptions',
            '',
            '',
            '',
            'bffi_stationRaidStart:Raid',
        ),
        (
            'gaATGraidKantasDenOptionA',
            'PopulateOptions',
            '',
            '',
            '',
            'gaATG_kantasDenRaidStart:Raid',
        ),
        (
            'gaATGraidCottonOption',
            'PopulateOptions',
            '',
            '',
            '',
            'gaATG_cottonRaidStart:Raid',
        ),
        (
            'LOCRPofferToPrison2',
            'DialogOptionSelected',
            '',
            '',
            '',
            'locrp_raidStart:Raid',
        ),
        (
            'sdtuAddUmbraRaidOption',
            'PopulateOptions',
            '',
            '',
            '',
            'sdtu_umbraRaidStart:Raid',
        ),
        (
            'gaDataDecivInteractionRaid',
            'GADataPlanetInteraction',
            '',
            'FireBest GADataRaidBegin',
            '',
            '',
        ),
        (
            'gaBAPatherGreeting1',
            'OpenCommLink',
            '',
            'FireAll GABAPatherMainOptions',
            '',
            '',
        ),
        (
            'gaBAPirateGreeting1',
            'OpenCommLink',
            '',
            'FireAll GABAPirateMainOptions',
            '',
            '',
        ),
        (
            'gaRRPirateGreeting',
            'OpenCommLink',
            '',
            'FireAll GARRPirateMainOptions',
            '',
            '',
        ),
        (
            'rdsmDecivInteractionRaid',
            'rdsmplanetInteraction',
            '',
            'FireBest rdsmraidBegin',
            '',
            '',
        ),
        (
            'rsomPlanetInteraction',
            'PopulateOptions',
            '',
            'FireAll rsomPlanetInteraction',
            '',
            '',
        ),
        ('lkeVirensRaidFinishedA', 'LKEVirensRaidFinishedA', '', '', '', ''),
        (
            'BFFIattendPartyRaidFinishedA',
            'BFFIattendPartyRaidFinishedA',
            '',
            '',
            '',
            '',
        ),
        (
            'BFFIpatherStationRaidOutro1',
            'BFFIpatherStationRaidFinished',
            '',
            '',
            '',
            '',
        ),
        ('gaATGkantaRaidFinishedA', 'GAATGkantaRaidFinishedA', '', '', '', ''),
        ('gaATGcottonRaidFinishedA', 'GAATGcottonRaidFinishedA', '', '', '', ''),
        ('gaDataFinishedRaid', 'GADataRaidFinished', '', '', '', ''),
        ('gaBAPatherRaidFinished', 'GABARaidFinished', '', '', '', ''),
        ('gaBAPirateRaidFinishedPirate', 'GABARaidFinishedPirate', '', '', '', ''),
        ('gaRRPirateRaidFinishedPirate', 'GARRRaidFinishedPirate', '', '', '', ''),
        ('DCOMRaidFinished', 'DCOMRaidFinished', '', '', '', ''),
        ('extrRaidFinished1', 'extrRaidFinished', '', '', '', ''),
        ('LOCRPraidFinishedA', 'LOCRPraidFinishedA', '', '', '', ''),
        ('rdsmFinishedRaid', 'rdsmraidFinished', '', '', '', ''),
        ('rsomFinishedRaid', 'rsomRaidFinished', '', '', '', ''),
        ('jabrRaidFinished1', 'JABRRaidFinished', '', '', '', ''),
        ('sdtuUmbraRaidFinishedA', 'SDTUUmbraRaidFinishedA', '', '', '', ''),
        (
            'gaDataPlanetGetDataDistraction',
            'DialogOptionSelected',
            '$option == gaData_getAvoidCombat',
            '',
            '',
            '',
        ),
        (
            'gaBAPatherBluff',
            'DialogOptionSelected',
            '$option == gaBA_bluffPather',
            '',
            '',
            '',
        ),
        (
            'gaBAPirateBluff',
            'DialogOptionSelected',
            '$option == gaBA_bluffPirate',
            '',
            '',
            '',
        ),
        (
            'gaRRPirateBluff',
            'DialogOptionSelected',
            '$option == gaRR_bluffPirate',
            '',
            '',
            '',
        ),
        (
            'rdsmPlanetGetDataDistraction',
            'DialogOptionSelected',
            '$option == rdsm_getAvoidCombat',
            '',
            '',
            '',
        ),
        (
            'rsomAvoidCombat',
            'DialogOptionSelected',
            '$option == rsom_getAvoidCombat',
            '',
            '',
            '',
        ),
    ]
    for rid, trig, cond, scr, txt, opt in extra_rows:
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


class RaidObjectiveBatchUnitTest(unittest.TestCase):
    def test_manifest_partitions_stage0(self) -> None:
        mf = load_manifest()
        self.assertEqual(len(mf.approved), len(APPROVED_INDICES))
        self.assertEqual(len(mf.held), len(HELD_INDICES))
        self.assertEqual(len(mf.retranslation_stage0), len(STAGE0_INDICES))
        self.assertEqual(mf.control_misbound_or_unreachable, ())
        self.assertFalse(mf.approved_keys & mf.held_keys)
        self.assertEqual(mf.stage0_keys, mf.held_keys)

        _, _, stock = _build_synthetic_tables(mf)
        s0_records = stage0_retranslation_entries(stock)
        self.assertEqual(len(s0_records), 5)
        self.assertTrue(
            all(r['stage'] == 0 and r['translation'] == '' for r in s0_records)
        )
        self.assertEqual(
            {r['key'] for r in s0_records},
            {
                'rules.csv#GABAPatherMainOptions$script',
                'rules.csv#GABAPirateMainOptions$script',
                'rules.csv#GARRPirateMainOptions$script',
                'rules.csv#dcomOpenMarket$script',
                'rules.csv#rdsmDecivInteractionRaidOptions$script',
            },
        )

    def test_ast_and_variable_guards(self) -> None:
        # Tolerates extrOpenMarket2 no-space literal+$var in stock
        call = parse_add_raid_objective_line(
            'AddRaidObjective genericIcon "Perform extraction operation"$extr_danger '
            '5000 extrRaidFinished',
            context='extrOpenMarket2',
        )
        self.assertEqual(call.label, 'Perform extraction operation')
        self.assertEqual(call.danger, '$extr_danger')
        self.assertEqual(call.xp, '5000')
        self.assertEqual(call.trigger, 'extrRaidFinished')

        # Accepts matching translation with space
        verify_raid_script_diff(
            'AddRaidObjective genericIcon "Perform extraction operation"$extr_danger '
            '5000 extrRaidFinished\n$x = 1',
            'AddRaidObjective genericIcon "执行解救行动" $extr_danger '
            '5000 extrRaidFinished\n$x = 1',
            subcat=SUBCAT_RAID_ONLY,
            context='extrOpenMarket2',
        )

        # Rejects non-display param mutation
        with self.assertRaises(ReviewRequired):
            verify_raid_script_diff(
                'AddRaidObjective genericIcon "Raid" HIGH 3000 Done true',
                'AddRaidObjective genericIcon "劫掠" MEDIUM 3000 Done true',
                subcat=SUBCAT_RAID_ONLY,
                context='bad_danger',
            )

        # Rejects missing $variable
        with self.assertRaises(ReviewRequired):
            verify_raid_script_diff(
                'AddRaidObjective gaData "Retrieve from $gaData_target" LOW 5000 Done\n'
                'SetStoryOption opt 1 bxp general "Log"',
                'AddRaidObjective gaData "获取数据" LOW 5000 Done\n'
                'SetStoryOption opt 1 bxp general "日志"',
                subcat=SUBCAT_MIXED,
                context='missing_var',
            )

        # Rejects non-display SetStoryOption arg change
        with self.assertRaises(ReviewRequired):
            verify_raid_script_diff(
                'AddRaidObjective gaData "Get $v" LOW 5000 Done true\n'
                'SetStoryOption opt 1 bxp general "Log"',
                'AddRaidObjective gaData "取 $v" LOW 5000 Done true\n'
                'SetStoryOption opt 2 bxp general "日志"',
                subcat=SUBCAT_MIXED,
                context='bad_story_points',
            )

    def test_verify_legacy_sources_and_dispatch_integrity(self) -> None:
        mf = load_manifest()
        orig, loc, stock = _build_synthetic_tables(mf)
        verify_legacy_sources(orig, loc, stock, manifest=mf)
        verify_dispatch_integrity(stock, manifest=mf)

        # Rejects broken option publisher
        bad_stock = {rid: dict(row) for rid, row in stock.items()}
        bad_stock['lkeRaidVirens']['options'] = ''
        with self.assertRaises(ReviewRequired):
            verify_dispatch_integrity(bad_stock, manifest=mf)

        # Rejects missing raid trigger handler
        bad_trig = {rid: dict(row) for rid, row in stock.items()}
        del bad_trig['jabrRaidFinished1']
        with self.assertRaises(ReviewRequired):
            verify_dispatch_integrity(bad_trig, manifest=mf)

        # Rejects missing SetStoryOption option declaration
        bad_so = {rid: dict(row) for rid, row in stock.items()}
        bad_so['rsomRaidOptions']['options'] = 'mktRaidNonMarket:Raid'
        with self.assertRaises(ReviewRequired):
            verify_dispatch_integrity(bad_so, manifest=mf)

    def test_verify_overlay_and_audit_hooks(self) -> None:
        mf = load_manifest()
        _, _, stock = _build_synthetic_tables(mf)
        overlay = {rid: dict(row) for rid, row in stock.items()}

        # Allows concurrent sibling display edits (text / options) on target rules
        overlay['lkeVirensRaidStart']['text'] = '并发正文译文'
        overlay['lkeVirensRaidStart']['options'] = 'mktRaidNonMarket:继续'
        overlay['sdtuUmbraRaidStart']['options'] = 'mktRaidNonMarket:继续'
        verify_overlay(stock, overlay, set(), manifest=mf)

        for item in mf.approved:
            overlay[item.rule_id]['script'] = item.translation
        receipts: set[Key] = set(mf.approved_keys) | {
            ('csv', RULES, 'rules.csv#lkeVirensRaidStart$text')
        }
        verify_overlay(stock, overlay, receipts, manifest=mf)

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
        verify_audit_overlay(inventory, stock, overlay, receipts, manifest=mf)

        # Rejects partial receipts
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                stock,
                overlay,
                set(mf.approved_keys) - {mf.approved[0].canonical_key},
                manifest=mf,
            )

        # Rejects writing a held rule (existing lock or stage:0)
        for held_item in mf.held:
            with self.assertRaises(ReviewRequired):
                verify_overlay(
                    stock,
                    overlay,
                    receipts | {held_item.canonical_key},
                    manifest=mf,
                )
            bad_ov = {rid: dict(row) for rid, row in overlay.items()}
            bad_ov[held_item.rule_id]['script'] = held_item.translation
            with self.assertRaises(ReviewRequired):
                verify_overlay(stock, bad_ov, receipts, manifest=mf)

        # Rejects control field drift
        bad_ctrl = {rid: dict(row) for rid, row in overlay.items()}
        bad_ctrl['extrOpenMarket2']['conditions'] = '$extr_variation == OTHER'
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, bad_ctrl, receipts, manifest=mf)

    def test_replay_idempotent_reversible_and_reconciles(self) -> None:
        mf = load_manifest()
        orig, loc, stock = _build_synthetic_tables(mf)

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            base_dir = root / 'base'
            (base_dir / 'overlay' / 'data' / 'campaign').mkdir(parents=True)
            (base_dir / 'overlay' / 'data' / 'other.txt').write_text(
                'untouched\n', encoding='utf-8'
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')

            prior_key: Key = (
                'csv',
                RULES,
                'rules.csv#lkeVirensRaidStart$text',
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

            stock_csv.write_bytes(
                _rules_csv(list(stock.values())).encode('utf-8', 'surrogateescape')
            )
            orig_csv.write_bytes(
                _rules_csv(list(orig.values())).encode('utf-8', 'surrogateescape')
            )
            loc_csv.write_bytes(_rules_csv(list(loc.values())).encode('utf-8'))

            base_rows = {rid: dict(row) for rid, row in stock.items()}
            base_rows['lkeVirensRaidStart']['text'] = '并发前序正文译文'
            (base_dir / 'overlay' / RULES).write_bytes(
                _rules_csv(list(base_rows.values())).encode('utf-8', 'surrogateescape')
            )

            inv_rows = [
                [
                    'csv',
                    RULES,
                    prior_key[2],
                    'same_key_same_source_candidate',
                    'Prior source',
                    '并发前序正文译文',
                    'Prior source',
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

            out_dir = root / 'out'
            cand = replay(
                base_dir,
                stock_csv,
                out_dir,
                inventory_path=inv_path,
                original_path=orig_csv,
                localization_path=loc_csv,
                relocated_map={},
                closures_map={},
                extended_map={},
                manifest=mf,
            )
            result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(len(result), 14)
            ledger = json.loads(
                (cand / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(ledger), 15)
            s0 = json.loads(
                (cand / 'stage0-retranslation.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(s0), 5)
            misbound = json.loads(
                (cand / 'control-misbound-or-unreachable.json').read_text(
                    encoding='utf-8'
                )
            )
            self.assertEqual(misbound, [])

            # Rejects re-running against the already-applied candidate.
            out_dir2 = root / 'out2'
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

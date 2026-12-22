"""Isolated unit tests for the B10 FireBest/FireAll text reuse package."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    Candidate,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    ReviewRequired,
    normalize,
)

from .guards import (
    EXPECTED_APPROVED_COUNT,
    EXPECTED_HELD_COUNT,
    EXPECTED_TOTAL_COUNT,
    FireTextManifest,
    Key,
    load_manifest,
    normalize_stock_text,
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


def _raw_stock_text(entry) -> str:
    text = entry.source
    for ch, count in entry.non_utf8_bytes:
        if ch == '\udc92':
            assert text.count("'") >= count
            text = text.replace("they're", f'they{ch}re', count)
    return text


def _build_synthetic_tables(
    mf: FireTextManifest,
) -> tuple[
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
]:
    orig: dict[str, dict[str, str]] = {}
    loc: dict[str, dict[str, str]] = {}
    stock: dict[str, dict[str, str]] = {}

    for e in mf.all_entries:
        raw_src = _raw_stock_text(e)
        orig[e.rule_id] = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc8,
            'script': e.script_rc8,
            'text': raw_src,
            'options': '',
            'notes': '',
        }
        loc[e.rule_id] = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc8,
            'script': e.script_rc8,
            'text': e.translation,
            'options': '',
            'notes': '',
        }
        stock[e.rule_id] = {
            'id': e.rule_id,
            'trigger': e.trigger,
            'conditions': e.conditions_rc9,
            'script': e.script_rc9,
            'text': raw_src,
            'options': '',
            'notes': '',
        }

    context_rows = [
        (
            'gaATGsiyavongQuestioningStart',
            'DialogOptionSelected',
            '$option == gaATG_siyavongQuestioningStart',
            'FireBest GAATGsiyavongQuestioningStart',
            '',
            '',
        ),
        (
            'gaATGsiyavongQuestioning1',
            'DialogOptionSelected',
            '$option == gaATG_siyavongQuestioning1',
            '',
            '',
            'gaATG_siyavongQuestioning3:"Q3"',
        ),
        (
            'gaATGsiyavongQuestioning5',
            'DialogOptionSelected',
            '$option == gaATG_siyavongQuestioning5',
            '',
            '',
            'gaATG_siyavongQuestioning7:"Q7"',
        ),
        (
            'gaATGsiyavongQuestioningEnd',
            'DialogOptionSelected',
            '$option == gaATG_siyavongQuestioningEnd',
            '',
            'Bye',
            'cutCommLink:Cut',
        ),
        (
            'lcMakeDealSel',
            'DialogOptionSelected',
            '$option == lcMakeDeal',
            '',
            '',
            'lcMakeDealIntroA:"IntroA"',
        ),
        (
            'lcMakeDealIntro2',
            'DialogOptionSelected',
            '$option == lcMakeDealIntro2',
            'FireAll LCMakeDealOptions',
            'Stats',
            '',
        ),
        (
            'PKPatherRecoverMissionSel',
            'DialogOptionSelected',
            '$option == pkPather_where',
            '',
            '',
            'pkPather_sayYes:"Yes"',
        ),
        (
            'pkPatherMissionBeginReal',
            'DialogOptionSelected',
            '$option == pk_recoverMissionBeginReal',
            '',
            'Pray',
            'cutCommLink:Cut',
        ),
        (
            'bqfsAskedForSuppliesScam',
            'DialogOptionSelected',
            '$option == bqfs_askForSupplies2',
            '$option = bqfs_askForSuppliesScam 0\nFireBest DialogOptionSelected',
            '',
            '',
        ),
        (
            'bqfsAskedForSuppliesScamOut',
            'DialogOptionSelected',
            '$option == bqfs_askForSuppliesScamOut',
            '',
            '',
            'cutCommLink:Cut',
        ),
        (
            'lppHookCurateShrineCoordinates',
            'LPPHookCurateShrineCoordsIntro',
            '',
            '$option = lpp_hookCurateShrineCoordinates1 0\n'
            'FireBest DialogOptionSelected',
            '',
            '',
        ),
        (
            'lppHookCurateCredits',
            'DialogOptionSelected',
            '$option == lpp_hookCurateCredits',
            '$didShrineJobInfo = true\nFireBest LPPHookCurateShrineCoordsIntro',
            '',
            '',
        ),
        (
            'lppHookCurateCharity',
            'DialogOptionSelected',
            '$option == lpp_hookCurateCharity',
            '$didShrineJobInfo = true\nFireBest LPPHookCurateShrineCoordsIntro',
            '',
            '',
        ),
        (
            'lppHookCurateVisit',
            'DialogOptionSelected',
            '$option == lpp_hookCurateVisit',
            '$didShrineJobInfo = true\nFireBest LPPHookCurateShrineCoordsIntro',
            '',
            '',
        ),
        (
            'lppHookCuratePilgrimage',
            'DialogOptionSelected',
            '$option == lpp_hookCuratePilgrimage',
            '$didShrineJobInfo = true\nFireBest LPPHookCurateShrineCoordsIntro',
            '',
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


class FireTextBatchUnitTest(unittest.TestCase):
    def test_manifest_counts_and_disjoint_sets(self) -> None:
        mf = load_manifest()
        self.assertEqual(len(mf.approved), EXPECTED_APPROVED_COUNT)
        self.assertEqual(len(mf.held), EXPECTED_HELD_COUNT)
        self.assertEqual(len(mf.all_entries), EXPECTED_TOTAL_COUNT)
        self.assertFalse(mf.approved_keys & mf.held_keys)
        self.assertEqual(
            {e.rule_id for e in mf.approved},
            {
                'gaATGsiyavongQuestioningStartA',
                'gaATGsiyavongQuestioningStartB',
                'gaATGsiyavongQuestioningStartC',
                'gaATGsiyavongQuestioningStartD',
                'gaATGsiyavongQuestioning7',
                'lcMakeDealIntroA',
                'PKPatherSayYes',
                'bqfsAskedForSuppliesScamChurch',
            },
        )
        self.assertEqual(
            {e.rule_id for e in mf.held},
            {
                'lppHookCurateNope',
                'lppHookCurateCredits2',
                'BFFImpBuyerCallRaid',
                'gaFCFikenhildBioneAstart',
                'asebMeetDo',
                'ZGRstartPitch6a',
                'imoinuUmbraGoGargoyle3a',
                'imoinuUmbraGoGargoyle3b',
                'imoinuUmbraGoGargoyle3c',
            },
        )

    def test_verify_legacy_sources_and_witness_blocks(self) -> None:
        mf = load_manifest()
        orig, loc, stock = _build_synthetic_tables(mf)
        verify_legacy_sources(orig, loc, stock, manifest=mf)

        # Rejects accidental resurrection of held unpublished options.
        bad_stock = {rid: dict(row) for rid, row in stock.items()}
        bad_stock['lppHookCurateCredits']['options'] = 'lpp_hookCurateNope:Leave'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_stock, manifest=mf)

        # Rejects RC8/RC9 condition migration drift on StartA.
        bad_cond = {rid: dict(row) for rid, row in stock.items()}
        bad_cond['gaATGsiyavongQuestioningStartA']['conditions'] = '!$metAlready'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_cond, manifest=mf)

    def test_verify_overlay_allows_sibling_columns_and_rejects_violations(self) -> None:
        mf = load_manifest()
        _, _, stock = _build_synthetic_tables(mf)
        overlay = {rid: dict(row) for rid, row in stock.items()}

        # Pre-apply passes even when sibling columns on target rows are modified.
        overlay['gaATGsiyavongQuestioning7']['options'] = 'extra_opt:并发批次写入的选项'
        overlay['asebMeetDo']['script'] = (
            '$player.metSebestyen = true\nFireAll PopulateOptions'
        )
        overlay['asebMeetDo']['options'] = 'other_opt:并发写入'
        verify_overlay(stock, overlay, set(), manifest=mf)

        # Post-apply passes with all 8 receipts + subsequent baseline extra receipts.
        for item in mf.approved:
            overlay[item.rule_id]['text'] = item.translation
        receipts: set[Key] = set(mf.approved_keys) | {
            ('csv', RULES, 'rules.csv#gaATGsiyavongQuestioningEnd$options')
        }
        verify_overlay(stock, overlay, receipts, manifest=mf)

        # Rejects partial receipts.
        partial = set(mf.approved_keys) - {mf.approved[0].canonical_key}
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, overlay, partial, manifest=mf)

        # Rejects held key in receipts.
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                stock, overlay, receipts | {mf.held[0].canonical_key}, manifest=mf
            )

        # Rejects held text modification.
        bad_held = {rid: dict(row) for rid, row in overlay.items()}
        bad_held['ZGRstartPitch6a']['text'] = mf.held[5].translation
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, bad_held, receipts, manifest=mf)

        # Rejects control field drift.
        bad_ctrl = {rid: dict(row) for rid, row in overlay.items()}
        bad_ctrl['PKPatherSayYes']['conditions'] = '$option == mutated'
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, bad_ctrl, receipts, manifest=mf)

    def test_verify_audit_overlay_normalizes_0x92(self) -> None:
        mf = load_manifest()
        _, _, stock = _build_synthetic_tables(mf)
        overlay = {rid: dict(row) for rid, row in stock.items()}
        inventory: dict[Key, Candidate] = {
            e.canonical_key: Candidate(
                kind='csv',
                path=RULES,
                key=e.key,
                status='same_key_same_source_candidate',
                source=normalize(e.source),
                translation=normalize(e.translation),
                target=normalize(e.source),
            )
            for e in mf.all_entries
        }
        verify_audit_overlay(inventory, stock, overlay, set(), manifest=mf)

        for item in mf.approved:
            overlay[item.rule_id]['text'] = item.translation
        verify_audit_overlay(
            inventory, stock, overlay, set(mf.approved_keys), manifest=mf
        )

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
                'rules.csv#gaATGsiyavongQuestioningEnd$options',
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

            stock_bytes = _rules_csv(list(stock.values())).encode(
                'utf-8', 'surrogateescape'
            )
            stock_csv.write_bytes(stock_bytes)
            orig_csv.write_bytes(
                _rules_csv(list(orig.values())).encode('utf-8', 'surrogateescape')
            )
            loc_csv.write_bytes(_rules_csv(list(loc.values())).encode('utf-8', 'utf-8'))

            # Base has a concurrent sibling column edit on gaATGsiyavongQuestioningEnd.
            base_rows = {rid: dict(row) for rid, row in stock.items()}
            base_rows['gaATGsiyavongQuestioningEnd']['options'] = (
                'cutCommLink:切断通讯链接'
            )
            (base_dir / 'overlay' / RULES).write_bytes(
                _rules_csv(list(base_rows.values())).encode('utf-8', 'surrogateescape')
            )

            inv_rows = [
                [
                    'csv',
                    RULES,
                    prior_key[2],
                    'same_key_same_source_candidate',
                    'cutCommLink:Cut',
                    'cutCommLink:切断通讯链接',
                    'cutCommLink:Cut',
                ],
                *[
                    [
                        'csv',
                        RULES,
                        e.key,
                        'same_key_same_source_candidate',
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

            out_dir = (
                Path(tempfile.gettempdir()) / f'rc9-fire-text-ut-{uuid.uuid4().hex[:8]}'
            )
            try:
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
                self.assertEqual(
                    normalize_stock_text(
                        (cand / 'overlay' / RULES)
                        .read_bytes()
                        .decode('utf-8', 'surrogateescape')
                    ).count('只要左径教徒们不把行星杀手用在你身上'),
                    1,
                )
                result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
                self.assertEqual(len(result), EXPECTED_APPROVED_COUNT)
                ledger = json.loads(
                    (cand / 'verified-mapped.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(ledger), EXPECTED_APPROVED_COUNT + 1)
                tsv_lines = (
                    (cand / 'fire-text.b64.tsv')
                    .read_text(encoding='utf-8')
                    .splitlines()
                )
                self.assertEqual(len(tsv_lines), EXPECTED_TOTAL_COUNT)

                # Rejects re-running against the already-applied candidate.
                out_dir2 = (
                    Path(tempfile.gettempdir())
                    / f'rc9-fire-text-ut2-{uuid.uuid4().hex[:8]}'
                )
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
            finally:
                if out_dir.exists():
                    import shutil

                    shutil.rmtree(out_dir, ignore_errors=True)

"""Isolated unit tests for rc9_scholarship_credit guards and replay."""

from __future__ import annotations

import copy
import csv
import io
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rc9_scholarship_credit.guards import (
    CRED_CHECK_WITNESSES,
    CRED_CHECK_ZH_SCRIPTS,
    ENTRY_CONTROLS,
    ENTRY_OPTION_RULES,
    FORBIDDEN_UNREVIEWED_TEXTS,
    HELD_TEXT_SPECS,
    OUTCOME_RULES,
    PITCH_CONTROLS,
    SHARED_RC8_OPTIONS,
    SHARED_RC8_OPTIONS_ZH,
    Key,
    mechanical_substitute_text,
    verify_legacy_sources,
    verify_overlay,
)
from para_tranz.temporary_scripts.rc9_scholarship_credit.replay import replay

FIELDNAMES = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')


def _make_tables() -> tuple[
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
]:
    orig: dict[str, dict[str, str]] = {}
    loc: dict[str, dict[str, str]] = {}
    stock: dict[str, dict[str, str]] = {}

    entry_opts = {
        'asebScholarshipHeardAbout': (
            '10:aseb_scholarShipPitch:"Could you help me set up a scholarship?"',
            '10:aseb_scholarShipPitch:"你能帮我设立一个奖学金基金吗？"',
        ),
        'asebScholarshipNotHeardYet': (
            '10:aseb_scholarShipPitch:"Baird told me to talk to you..."',
            '10:aseb_scholarShipPitch:"Baird 让我来跟你谈谈..."',
        ),
        'asebScholarshipPitchAgain': (
            '10:aseb_scholarShipPitch:"Let\'s talk about setting up a scholarship..."',
            '10:aseb_scholarShipPitch:"让我们再谈谈设立奖学金的事..."',
        ),
    }
    for rid, expected in ENTRY_CONTROLS.items():
        en_opt, zh_opt = entry_opts[rid]
        orig[rid] = {**expected, 'options': en_opt}
        loc[rid] = {**expected, 'options': zh_opt}
        stock[rid] = {**expected, 'options': en_opt}

    for spec in HELD_TEXT_SPECS:
        ctrl = PITCH_CONTROLS[spec.rule_id]
        orig[spec.rule_id] = {
            **ctrl,
            'script': spec.rc8_script,
            'text': spec.rc8_source,
            'options': SHARED_RC8_OPTIONS,
        }
        loc[spec.rule_id] = {
            **ctrl,
            'script': spec.rc8_script_translation,
            'text': spec.rc8_translation,
            'options': SHARED_RC8_OPTIONS_ZH,
        }
        stock[spec.rule_id] = {
            **ctrl,
            'script': spec.rc9_script,
            'text': spec.rc9_target,
            'options': SHARED_RC8_OPTIONS,
        }

    for rid, expected in CRED_CHECK_WITNESSES.items():
        orig[rid] = dict(expected)
        loc[rid] = {**expected, 'script': CRED_CHECK_ZH_SCRIPTS[rid]}
        stock[rid] = dict(expected)

    for rid in OUTCOME_RULES:
        row = {
            'id': rid,
            'trigger': 'DialogOptionSelected',
            'conditions': f'$option == {rid}',
            'script': '',
            'text': f'en {rid}',
            'options': '',
            'notes': '',
        }
        orig[rid] = dict(row)
        loc[rid] = {**row, 'text': f'zh {rid}'}
        stock[rid] = dict(row)

    return orig, loc, stock


def _make_inventory(
    orig: dict[str, dict[str, str]],
    loc: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
) -> dict[Key, Candidate]:
    inv: dict[Key, Candidate] = {}
    for rid in ENTRY_OPTION_RULES:
        k: Key = ('csv', RULES, f'rules.csv#{rid}$options')
        inv[k] = Candidate(
            kind='csv',
            path=RULES,
            key=k[2],
            status='review_rule_action_or_markup',
            source=orig[rid]['options'],
            translation=loc[rid]['options'],
            target=stock[rid]['options'],
        )
    for spec in HELD_TEXT_SPECS:
        inv[spec.script_key] = Candidate(
            kind='csv',
            path=RULES,
            key=spec.script_key_str,
            status='changed_source',
            source=spec.rc8_script,
            translation=spec.rc8_script_translation,
            target=spec.rc9_script,
        )
        inv[spec.text_key] = Candidate(
            kind='csv',
            path=RULES,
            key=spec.text_key_str,
            status='changed_source',
            source=spec.rc8_source,
            translation=spec.rc8_translation,
            target=spec.rc9_target,
        )
        inv[spec.options_key] = Candidate(
            kind='csv',
            path=RULES,
            key=spec.options_key_str,
            status='review_rule_action_or_markup',
            source=SHARED_RC8_OPTIONS,
            translation=SHARED_RC8_OPTIONS_ZH,
            target=SHARED_RC8_OPTIONS,
        )
    for rid, expected in CRED_CHECK_WITNESSES.items():
        k = ('csv', RULES, f'rules.csv#{rid}$script')
        inv[k] = Candidate(
            kind='csv',
            path=RULES,
            key=k[2],
            status='review_rule_action_or_markup',
            source=expected['script'],
            translation=CRED_CHECK_ZH_SCRIPTS[rid],
            target=expected['script'],
        )
    for rid in OUTCOME_RULES:
        k = ('csv', RULES, f'rules.csv#{rid}$text')
        inv[k] = Candidate(
            kind='csv',
            path=RULES,
            key=k[2],
            status='same_key_same_source_candidate',
            source=orig[rid]['text'],
            translation=loc[rid]['text'],
            target=stock[rid]['text'],
        )
    return inv


def _make_receipts() -> set[Key]:
    return {
        *[('csv', RULES, f'rules.csv#{rid}$options') for rid in ENTRY_OPTION_RULES],
        *[('csv', RULES, f'rules.csv#{rid}$text') for rid in OUTCOME_RULES],
    }


def _write_csv(path: Path, rows: dict[str, dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=FIELDNAMES, lineterminator='\r\n')
    writer.writeheader()
    for row in rows.values():
        writer.writerow(row)
    path.write_bytes(buf.getvalue().encode('utf-8'))


class ScholarshipCreditTests(unittest.TestCase):
    def test_mechanical_substitution_positive_and_negative(self) -> None:
        for spec in HELD_TEXT_SPECS:
            preview = mechanical_substitute_text(spec)
            self.assertEqual(preview, spec.mechanical_preview)
            self.assertIn('你目前持有 $player.creditsStrC。', preview)
            self.assertNotIn('$player.credits 星币', preview)

            broken = replace(
                spec,
                rc8_translation=spec.rc8_translation.replace(
                    '$player.credits 星币', '$player.credits'
                ),
            )
            with self.assertRaises(ReviewRequired):
                mechanical_substitute_text(broken)

    def test_verify_legacy_sources_positive_and_negative(self) -> None:
        orig, loc, stock = _make_tables()
        verify_legacy_sources(orig, loc, stock)

        bad_stock = copy.deepcopy(stock)
        bad_stock['asebScholarshipCredCheck2']['conditions'] = (
            '$player.credits < 250000'
        )
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_stock)

        bad_pitch = copy.deepcopy(stock)
        bad_pitch['asebScholarshipPitch']['script'] = (
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.creditsStrC"'
        )
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, bad_pitch)

    def test_verify_overlay_positive_and_negative_controls(self) -> None:
        orig, loc, stock = _make_tables()
        inv = _make_inventory(orig, loc, stock)
        receipts = _make_receipts()

        overlay = copy.deepcopy(stock)
        for rid in ENTRY_OPTION_RULES:
            overlay[rid]['options'] = loc[rid]['options']
        for rid in OUTCOME_RULES:
            overlay[rid]['text'] = loc[rid]['text']

        verify_overlay(inv, stock, overlay, receipts)

        # Any receipt on #7370/#7373/#7369/#7372/#7371/#7374/#7375..#7377 must fail
        for spec in HELD_TEXT_SPECS:
            for held_key in (spec.text_key, spec.script_key, spec.options_key):
                with self.assertRaises(ReviewRequired):
                    verify_overlay(inv, stock, overlay, receipts | {held_key})

            # Any premature write (mechanical, braced, spaced, rewritten) must fail
            for forbidden in FORBIDDEN_UNREVIEWED_TEXTS[spec.rule_id]:
                bad_overlay = copy.deepcopy(overlay)
                bad_overlay[spec.rule_id]['text'] = forbidden
                with self.assertRaises(ReviewRequired):
                    verify_overlay(inv, stock, bad_overlay, receipts)

        # Control or threshold drift must fail
        bad_ctrl = copy.deepcopy(overlay)
        bad_ctrl['asebScholarshipPitchAgainSel']['conditions'] = (
            '$option == aseb_scholarShipPitch'
        )
        with self.assertRaises(ReviewRequired):
            verify_overlay(inv, stock, bad_ctrl, receipts)

    def test_isolated_replay_on_synthetic_fixture(self) -> None:
        orig, loc, stock = _make_tables()
        inv = _make_inventory(orig, loc, stock)
        receipts = _make_receipts()
        overlay = copy.deepcopy(stock)
        for rid in ENTRY_OPTION_RULES:
            overlay[rid]['options'] = loc[rid]['options']
        for rid in OUTCOME_RULES:
            overlay[rid]['text'] = loc[rid]['text']

        with tempfile.TemporaryDirectory(prefix='rc9-sch-test-') as tmp:
            root = Path(tmp)
            orig_csv = root / 'orig' / RULES
            loc_csv = root / 'loc' / RULES
            stock_csv = root / 'stock' / RULES
            _write_csv(orig_csv, orig)
            _write_csv(loc_csv, loc)
            _write_csv(stock_csv, stock)

            inv_path = root / 'inv' / 'data-audit.json'
            inv_path.parent.mkdir(parents=True, exist_ok=True)
            inv_rows = [
                [c.kind, c.path, c.key, c.status, c.source, c.translation, c.target]
                for c in inv.values()
            ]
            inv_path.write_text(
                json.dumps(inv_rows, ensure_ascii=False, indent=2),
                encoding='utf-8',
            )

            base = root / 'base' / 'candidate'
            _write_csv(base / 'overlay' / RULES, overlay)
            ledger = [[k[0], k[1], k[2], 'verified_write'] for k in sorted(receipts)]
            (base / 'verified-mapped.json').write_text(
                json.dumps(ledger, ensure_ascii=False, indent=2),
                encoding='utf-8',
            )
            (base / 'changes.json').write_text('{}', encoding='utf-8')

            out = root / 'replay-out'
            res_out = replay(
                base,
                stock_csv,
                inv_path,
                out,
                orig_path=orig_csv,
                loc_path=loc_csv,
                check_live_pointers=False,
                relocated_map={},
                closures_map={},
                extended_map={},
            )
            self.assertEqual(res_out, out.resolve())
            self.assertEqual(
                (out / 'candidate' / 'overlay' / RULES).read_bytes(),
                (base / 'overlay' / RULES).read_bytes(),
            )
            self.assertEqual(
                json.loads(
                    (out / 'candidate' / 'result.json').read_text(encoding='utf-8')
                ),
                [],
            )
            adj = json.loads(
                (out / 'candidate' / 'adjudication.json').read_text(encoding='utf-8')
            )
            self.assertEqual(adj['decision'], 'hold_pending')
            self.assertEqual(len(adj['targets']), 2)
            summary = json.loads(
                (out / 'audit' / 'summary.json').read_text(encoding='utf-8')
            )
            self.assertEqual(summary['write_receipts'], len(receipts))
            self.assertEqual(summary['dispositions']['pending'], 9)

            # Re-running into existing directory must be rejected
            with self.assertRaises(ReviewRequired):
                replay(
                    base,
                    stock_csv,
                    inv_path,
                    out,
                    orig_path=orig_csv,
                    loc_path=loc_csv,
                    check_live_pointers=False,
                )


if __name__ == '__main__':
    unittest.main()

"""Isolated unit tests for the B5 SetTooltip and safe SetTooltipHighlights slice."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import Candidate
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired

from .guards import (
    EXPECTED_APPROVED_COUNT,
    EXPECTED_HELD_COUNT,
    EXPECTED_TOTAL_COUNT,
    Key,
    check_tooltip_script,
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


class TooltipScriptsUnitTest(unittest.TestCase):
    def test_manifest_counts_and_held_failures(self) -> None:
        mf = load_manifest()
        self.assertEqual(len(mf.approved), EXPECTED_APPROVED_COUNT)
        self.assertEqual(len(mf.held), EXPECTED_HELD_COUNT)
        self.assertEqual(len(mf.approved) + len(mf.held), EXPECTED_TOTAL_COUNT)
        self.assertFalse(mf.approved_keys & mf.held_keys)
        for item in mf.approved:
            cmds = check_tooltip_script(item.source, item.translation)
            self.assertIsNotNone(cmds, item.key)
        # Held entries with syntax/highlight defects must fail check_tooltip_script.
        held_by_id = {h.rule_id: h for h in mf.held}
        for rid in (
            'BFFImmBornBuyerOptHubFno',
            'asebScholarshipCredCheck1',
            'asebScholarshipCredCheck2',
            'asebScholarshipCredCheck3',
            'LOCRLjudgeOptionLast',
            'lcSacredProtectorsGiveSuppliesFaith',
            'bqfsAskForSuppliesOptAgainCheck',
        ):
            h = held_by_id[rid]
            self.assertIsNone(check_tooltip_script(h.source, h.legacy_translation), rid)

    def test_check_tooltip_script_guards_and_rejects_bad_edits(self) -> None:
        # Preserves double spaces, escapes, variables, and bound highlight edits.
        old = (
            'SetEnabled opt_a false\n'
            'SetTooltip  opt_a "Wait $daysLeft days for $faction."\n'
            'SetTooltipHighlights opt_a "$daysLeft days" "$faction"\n'
            'SetTooltipHighlightColors opt_a hColor $faction.id'
        )
        good = (
            'SetEnabled opt_a false\n'
            'SetTooltip  opt_a "需等待 $daysLeft 天 以联系 $faction。"\n'
            'SetTooltipHighlights opt_a "$daysLeft 天" "$faction"\n'
            'SetTooltipHighlightColors opt_a hColor $faction.id'
        )
        cmds = check_tooltip_script(old, good)
        self.assertIsNotNone(cmds)
        assert cmds is not None
        self.assertEqual(
            [c.kind for c in cmds if c.source_label],
            ['SetTooltip', 'SetTooltipHighlights'],
        )

        # Reject wrong order, CJK boundary, quotes, braces, missing optionId, etc.
        bad_cases = [
            good.replace(
                '需等待 $daysLeft 天 以联系 $faction。',
                '联系 $faction 需等待 $daysLeft 天。',
            ),
            good.replace('"$daysLeft 天"', '"$daysLeft 天的"').replace(
                '需等待 $daysLeft 天 以',
                '需等待 $daysLeft 天的以',
            ),
            (
                'SetEnabled opt_a false\n'
                'SetTooltip  opt_a "含"未转义"引号"\n'
                'SetTooltipHighlights opt_a "$daysLeft 天" "$faction"\n'
                'SetTooltipHighlightColors opt_a hColor $faction.id'
            ),
            good.replace('需等待', '{需等待}'),
            good.replace('SetEnabled opt_a false', 'SetEnabled opt_b false'),
            good.replace('SetTooltip  opt_a', 'SetTooltip  opt_other'),
            good.replace('SetTooltip  opt_a', '  SetTooltip  opt_a'),
            good.replace('$faction。', '$otherVar。'),
            good + '\nFireAll Extra',
            'SetTooltip opt_a "提示"\nSetTooltipHighlights "100"',
        ]
        for bad in bad_cases:
            with self.subTest(bad=bad):
                self.assertIsNone(check_tooltip_script(old, bad))

        # CJK boundary failure reproduced directly.
        self.assertIsNone(
            check_tooltip_script(
                'SetTooltip opt_a "Hand over $n units of supplies."\n'
                'SetTooltipHighlights opt_a "$n units"',
                'SetTooltip opt_a "交出 $n 单位的补给。"\n'
                'SetTooltipHighlights opt_a "$n 单位"',
            )
        )

    def test_verify_overlay_allows_other_batches_text_and_options_edits(self) -> None:
        mf = load_manifest()
        stock = {
            item.rule_id: {
                'id': item.rule_id,
                'trigger': 'T',
                'conditions': item.conditions_rc9 or 'C',
                'script': item.source,
                'text': 'English body',
                'options': 'opt_a:English option',
                'notes': '',
            }
            for item in mf.approved
        }
        for h in mf.held:
            stock[h.rule_id] = {
                'id': h.rule_id,
                'trigger': 'T',
                'conditions': 'C',
                'script': h.source,
                'text': 'Held body',
                'options': 'opt_h:Held option',
                'notes': '',
            }

        # Simulate another batch translating text and options on the same rules.
        overlay = {rid: dict(row) for rid, row in stock.items()}
        first_app = mf.approved[0]
        first_held = mf.held[0]
        overlay[first_app.rule_id]['text'] = '另一批次已写入的中文正文'
        overlay[first_app.rule_id]['options'] = 'opt_a:另一批次已写入的中文选项'
        overlay[first_held.rule_id]['text'] = '留审规则的正文也可被其他批次写入'
        overlay[first_app.rule_id]['script'] = first_app.translation
        receipts: set[Key] = {('csv', RULES, first_app.key)}
        verify_overlay(stock, overlay, receipts, manifest=mf)

        # Rejects control field drift, held receipt, or held script modification.
        bad_ctrl = {rid: dict(row) for rid, row in overlay.items()}
        bad_ctrl[first_app.rule_id]['conditions'] = 'C_DRIFT'
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, bad_ctrl, receipts, manifest=mf)

        with self.assertRaises(ReviewRequired):
            verify_overlay(
                stock, overlay, receipts | {('csv', RULES, first_held.key)}, manifest=mf
            )

        bad_held_script = {rid: dict(row) for rid, row in overlay.items()}
        bad_held_script[first_held.rule_id]['script'] = first_held.legacy_translation
        with self.assertRaises(ReviewRequired):
            verify_overlay(stock, bad_held_script, receipts, manifest=mf)

    def test_verify_legacy_sources_pins_rc9_conditions_transitions(self) -> None:
        mf = load_manifest()
        orig = {}
        loc = {}
        stock = {}
        for item in mf.approved:
            orig[item.rule_id] = {
                'id': item.rule_id,
                'trigger': 'T',
                'conditions': item.conditions_rc8
                if item.conditions_rc8 is not None
                else 'C',
                'script': item.source,
                'text': '',
                'options': '',
                'notes': '',
            }
            loc[item.rule_id] = {**orig[item.rule_id], 'script': item.translation}
            stock[item.rule_id] = {
                **orig[item.rule_id],
                'conditions': item.conditions_rc9
                if item.conditions_rc9 is not None
                else 'C',
            }
        for h in mf.held:
            orig[h.rule_id] = {
                'id': h.rule_id,
                'trigger': 'T',
                'conditions': 'C',
                'script': h.source,
                'text': '',
                'options': '',
                'notes': '',
            }
            loc[h.rule_id] = {**orig[h.rule_id], 'script': h.legacy_translation}
            stock[h.rule_id] = dict(orig[h.rule_id])

        verify_legacy_sources(orig, loc, stock, manifest=mf)

        stock['ttVIPCounterRaiding']['conditions'] = 'unexpected'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(orig, loc, stock, manifest=mf)

    def test_replay_idempotent_reversible_and_preserves_other_files(self) -> None:
        mf = load_manifest()
        orig_rows_list = []
        loc_rows_list = []
        stock_rows_list = []
        base_rows_list = []
        inventory_rows = []

        for item in mf.approved:
            cond_rc8 = item.conditions_rc8 if item.conditions_rc8 is not None else 'C'
            cond_rc9 = item.conditions_rc9 if item.conditions_rc9 is not None else 'C'
            orig_rows_list.append(
                {
                    'id': item.rule_id,
                    'trigger': 'T',
                    'conditions': cond_rc8,
                    'script': item.source,
                    'text': 'English body',
                    'options': 'opt:English opt',
                    'notes': '',
                }
            )
            loc_rows_list.append(
                {
                    'id': item.rule_id,
                    'trigger': 'T',
                    'conditions': cond_rc8,
                    'script': item.translation,
                    'text': '中文正文',
                    'options': 'opt:中文选项',
                    'notes': '',
                }
            )
            stock_rows_list.append(
                {
                    'id': item.rule_id,
                    'trigger': 'T',
                    'conditions': cond_rc9,
                    'script': item.source,
                    'text': 'English body',
                    'options': 'opt:English opt',
                    'notes': '',
                }
            )
            # Simulate another batch already populating text/options on base.
            base_rows_list.append(
                {
                    'id': item.rule_id,
                    'trigger': 'T',
                    'conditions': cond_rc9,
                    'script': item.source,
                    'text': '中文正文' if item.index % 2 == 0 else 'English body',
                    'options': 'opt:中文选项'
                    if item.index % 3 == 0
                    else 'opt:English opt',
                    'notes': '',
                }
            )
            inventory_rows.append(
                [
                    'csv',
                    RULES,
                    item.key,
                    'review_rule_action_or_markup',
                    item.source.replace('\\n', '^n'),
                    item.translation.replace('\\n', '^n'),
                    item.source.replace('\\n', '^n'),
                ]
            )

        for h in mf.held:
            row_s = {
                'id': h.rule_id,
                'trigger': 'T',
                'conditions': 'C',
                'script': h.source,
                'text': 'Held body',
                'options': '',
                'notes': '',
            }
            orig_rows_list.append(row_s)
            loc_rows_list.append({**row_s, 'script': h.legacy_translation})
            stock_rows_list.append(row_s)
            base_rows_list.append(row_s)
            inventory_rows.append(
                [
                    'csv',
                    RULES,
                    h.key,
                    'review_rule_action_or_markup',
                    h.source.replace('\\n', '^n'),
                    h.legacy_translation.replace('\\n', '^n'),
                    h.source.replace('\\n', '^n'),
                ]
            )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = root / 'base'
            overlay = base / 'overlay'
            (overlay / 'data/campaign').mkdir(parents=True)
            (overlay / 'data/strings').mkdir(parents=True)
            (overlay / 'data/strings/descriptions.csv').write_text(
                'id,type,text1\r\nfoo,SHIP,中文描述\r\n', encoding='utf-8'
            )
            (overlay / RULES).write_bytes(_rules_csv(base_rows_list).encode('utf-8'))
            (base / 'verified-mapped.json').write_text('[]\n', encoding='utf-8')
            (base / 'changes.json').write_text('{}\n', encoding='utf-8')

            stock_csv = root / 'stock_rules.csv'
            orig_csv = root / 'orig_rules.csv'
            loc_csv = root / 'loc_rules.csv'
            inv_json = root / 'data-audit.json'
            stock_csv.write_bytes(_rules_csv(stock_rows_list).encode('utf-8'))
            orig_csv.write_bytes(_rules_csv(orig_rows_list).encode('utf-8'))
            loc_csv.write_bytes(_rules_csv(loc_rows_list).encode('utf-8'))
            inv_json.write_text(
                json.dumps(inventory_rows, ensure_ascii=False), encoding='utf-8'
            )

            out_dir = root / 'out_replay'
            cand = replay(
                base,
                stock_csv,
                out_dir,
                inventory_path=inv_json,
                original_path=orig_csv,
                localization_path=loc_csv,
                relocated_map={},
                closures_map={},
                extended_map={},
                manifest=mf,
            )
            self.assertEqual(
                (cand / 'overlay/data/strings/descriptions.csv').read_bytes(),
                (overlay / 'data/strings/descriptions.csv').read_bytes(),
            )
            vm = json.loads((cand / 'verified-mapped.json').read_text(encoding='utf-8'))
            self.assertEqual(len(vm), EXPECTED_APPROVED_COUNT)
            result = json.loads((cand / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(len(result), EXPECTED_APPROVED_COUNT)

            # Verify audit overlay passes on the produced candidate.
            inv_map = {
                ('csv', RULES, row[2]): Candidate(*row) for row in inventory_rows
            }
            receipts = {(r[0], r[1], r[2]) for r in vm}
            from para_tranz.temporary_scripts.rule_data_guards import rule_rows
            from para_tranz.temporary_scripts.rule_options_first_batch import (
                read_rules_file,
            )

            verify_audit_overlay(
                inv_map,
                rule_rows(read_rules_file(stock_csv)),
                rule_rows(read_rules_file(cand / 'overlay' / RULES)),
                receipts,
                manifest=mf,
            )

            # Reject re-running onto candidate (already has receipts).
            with self.assertRaises(ReviewRequired):
                replay(
                    cand,
                    stock_csv,
                    root / 'out_replay_twice',
                    inventory_path=inv_json,
                    original_path=orig_csv,
                    localization_path=loc_csv,
                    relocated_map={},
                    closures_map={},
                    extended_map={},
                    manifest=mf,
                )

            # Reject output outside TEMP.
            with self.assertRaises(ReviewRequired):
                replay(base, stock_csv, Path(__file__).with_name('bad_out'))

"""Isolated unit tests for rc9_paired_highlight guards, manifest, and replay."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from .guards import (
    EXPECTED_APPROVED,
    EXPECTED_HELD,
    EXPECTED_TOTAL,
    KNOWN_EXTERNAL_LOCKED_KEYS,
    approved_entry_error,
    build_approvals,
    highlight_script_error,
    load_manifest,
    verify_audit_overlay,
    verify_exclusions,
    verify_overlay,
)
from .replay import replay

CSV_HEADER = 'id,trigger,conditions,script,text,options,notes\n'


def _csv_escape(value: str) -> str:
    if any(c in value for c in ',"\r\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _build_synthetic_rules(
    manifest: dict, *, mutate_options: bool = False
) -> tuple[str, str]:
    """Create minimal self-consistent stock and successor-base rules.csv strings."""
    by_rid: dict[str, dict[str, dict]] = {}
    for entry in manifest['entries']:
        by_rid.setdefault(entry['rule_id'], {})[entry['field']] = entry

    stock_lines = [CSV_HEADER]
    base_lines = [CSV_HEADER]
    seen_rids: list[str] = []
    for entry in manifest['entries']:
        rid = entry['rule_id']
        if rid in seen_rids:
            continue
        seen_rids.append(rid)
        fields = by_rid[rid]

        if 'script' in fields:
            s_entry = fields['script']
            s_script = s_entry['inv_source']
            if s_entry['non_utf8_bytes']:
                s_script = s_script.replace("'", '\udc92', s_entry['non_utf8_bytes'])
        else:
            s_script = 'AddText $dummy'

        if 'text' in fields:
            t_entry = fields['text']
            s_text = t_entry['inv_source']
            if t_entry['non_utf8_bytes']:
                s_text = s_text.replace("'", '\udc92', t_entry['non_utf8_bytes'])
        else:
            s_text = 'Some baseline verified text 再也不能回到联盟 '

        opt_stock = 'cont:Continue'
        opt_base = (
            'cont:继续' if (mutate_options and rid == 'PLLeaveThreatsC') else opt_stock
        )

        stock_lines.append(
            ','.join(
                _csv_escape(v)
                for v in (
                    rid,
                    'DialogOptionSelected',
                    'true',
                    s_script,
                    s_text,
                    opt_stock,
                    '',
                )
            )
            + '\n'
        )
        base_lines.append(
            ','.join(
                _csv_escape(v)
                for v in (
                    rid,
                    'DialogOptionSelected',
                    'true',
                    s_script,
                    s_text,
                    opt_base,
                    '',
                )
            )
            + '\n'
        )

    # Extra unrelated row untouched by B7
    stock_lines.append(
        'unrelatedRule,PopulateOptions,true,NoScript,Hello,leave:Leave,\n'
    )
    base_lines.append('unrelatedRule,PopulateOptions,true,NoScript,你好,leave:离开,\n')
    return ''.join(stock_lines), ''.join(base_lines)


class TestRc9PairedHighlight(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_manifest_counts_and_exclusions(self) -> None:
        counts = self.manifest['counts']
        self.assertEqual(counts['total'], EXPECTED_TOTAL)
        self.assertEqual(counts['approved'], EXPECTED_APPROVED)
        self.assertEqual(counts['held'], EXPECTED_HELD)
        self.assertEqual(counts['approved_rules'], 12)
        self.assertEqual(counts['paired_rules'], 3)

        approved_keys = {
            e['key'] for e in self.manifest['entries'] if e['disposition'] == 'approved'
        }
        self.assertEqual(len(approved_keys), EXPECTED_APPROVED)
        self.assertFalse(approved_keys & set(KNOWN_EXTERNAL_LOCKED_KEYS))
        verify_exclusions(self.manifest)

    def test_verify_exclusions_rejects_group_overlap(self) -> None:
        first = self.manifest['entries'][0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            payload = {
                'B7_pending_coupled_braces_and_highlight': {
                    'items': [
                        {'key': e['key'], 'rule_id': e['rule_id']}
                        for e in self.manifest['entries']
                    ]
                },
                'B8_other': {
                    'items': [{'key': first['key'], 'rule_id': first['rule_id']}]
                },
            }
            path.write_text(json.dumps(payload), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Overlap'):
                verify_exclusions(self.manifest, batch_candidates_path=path)

        approved_key = next(
            e['key'] for e in self.manifest['entries'] if e['disposition'] == 'approved'
        )
        with self.assertRaisesRegex(ValueError, 'overlap locked'):
            verify_exclusions(self.manifest, locked_keys={approved_key})

    def test_receipts_and_highlight_partners(self) -> None:
        stock = rule_rows(_build_synthetic_rules(self.manifest)[0])
        overlay = {k: dict(v) for k, v in stock.items()}
        inventory = {}
        for e in self.manifest['entries']:
            if e['disposition'] != 'approved':
                continue
            rid, field = e['rule_id'], e['field']
            key = ('csv', RULES, e['key'])
            overlay[rid][field] = e['translation']
            inventory[key] = Candidate(
                *key, 'candidate', e['inv_source'], e['translation'], e['inv_source']
            )
            if e['partner_state'] == 'verified_write':
                other = 'script' if field == 'text' else 'text'
                partner = ('csv', RULES, f'rules.csv#{rid}${other}')
                overlay[rid][other] = '配对见证'
                inventory[partner] = Candidate(
                    *partner, 'candidate', 'stock', '配对见证', 'stock'
                )

        def verify(receipts: set[tuple[str, str, str]]) -> bool:
            return verify_audit_overlay(inventory, stock, overlay, receipts)

        self.assertFalse(verify(set()))
        self.assertTrue(verify(set(inventory)))
        with self.assertRaisesRegex(ValueError, '回执不完整'):
            verify(
                set(inventory) - {('csv', RULES, 'rules.csv#PLLeaveThreatsC$script')}
            )
        with self.assertRaisesRegex(ValueError, '缺失已验证配对'):
            verify(set(inventory) - {('csv', RULES, 'rules.csv#PLLeaveThreatsD$text')})
        overlay['gaATGluddicScan41b']['script'] = 'changed'
        with self.assertRaisesRegex(ValueError, '原版配对发生变化'):
            verify(set(inventory))

    def test_highlight_script_error_guards(self) -> None:
        before = 'SetTextHighlightColors bad\nHighlight "never be allowed back"'
        ok_after = 'SetTextHighlightColors bad\nHighlight "再也不能回到联盟"'
        self.assertIsNone(highlight_script_error(before, ok_after))

        self.assertEqual(highlight_script_error(before, before), 'UNCHANGED_SCRIPT')
        self.assertIn(
            'NON_HIGHLIGHT_LINE_MODIFIED',
            highlight_script_error(
                before, 'SetTextHighlightColors good\nHighlight "再也不能回到联盟"'
            )
            or '',
        )
        self.assertIn(
            'HIGHLIGHT_CMD_MISMATCH',
            highlight_script_error(
                before,
                'SetTextHighlightColors bad\nSetTextHighlights "再也不能回到联盟"',
            )
            or '',
        )
        self.assertIn(
            'HIGHLIGHT_TOKEN_COUNT_DIFF',
            highlight_script_error(
                before, 'SetTextHighlightColors bad\nHighlight "A" "B"'
            )
            or '',
        )
        self.assertEqual(
            highlight_script_error(
                'SetTextHighlights $a $b',
                'SetTextHighlights $a $c',
            ),
            'HIGHLIGHT_VARIABLE_MISMATCH',
        )
        self.assertEqual(
            highlight_script_error(
                before, 'SetTextHighlightColors bad\nHighlight "{再}"'
            ),
            'CURLY_BRACES_IN_SCRIPT',
        )

    def test_non_utf8_source_normalization(self) -> None:
        target = next(
            e
            for e in self.manifest['entries']
            if e['rule_id'] == 'gaDAMissionTextRemnants2' and e['field'] == 'text'
        )
        raw_with_92 = target['inv_source'].replace(
            "'", '\udc92', target['non_utf8_bytes']
        )
        self.assertIsNone(approved_entry_error(target, raw_with_92))
        self.assertIn(
            'NON_UTF8_COUNT_MISMATCH',
            approved_entry_error(target, target['inv_source']) or '',
        )

    def test_verify_overlay_allows_sibling_options_and_unrelated_edits(self) -> None:
        base_table = {
            'PLLeaveThreatsC': {'text': 'orig', 'script': 's', 'options': 'opt:继续'},
            'other': {'text': '你好', 'script': '', 'options': 'opt:离开'},
        }
        over_table = {rid: dict(row) for rid, row in base_table.items()}
        for e in self.manifest['entries']:
            if e['disposition'] == 'approved':
                over_table.setdefault(
                    e['rule_id'], {'text': 't', 'script': 's', 'options': 'o'}
                )[e['field']] = e['translation']
                base_table.setdefault(
                    e['rule_id'], {'text': 't', 'script': 's', 'options': 'o'}
                )
        verify_overlay(base_table, over_table, self.manifest)

        # Mutating a held B7 cell must fail
        held_entry = next(
            e for e in self.manifest['entries'] if e['disposition'] == 'held'
        )
        bad_table = {rid: dict(row) for rid, row in over_table.items()}
        bad_table.setdefault(held_entry['rule_id'], {'text': 'x', 'script': 'y'})
        base_table.setdefault(held_entry['rule_id'], {'text': 'x', 'script': 'y'})
        bad_table[held_entry['rule_id']][held_entry['field']] = 'MUTATED'
        with self.assertRaisesRegex(ValueError, 'HELD_B7_CELL'):
            verify_overlay(base_table, bad_table, self.manifest)

    def test_synthetic_replay_idempotent_reversible_and_successor_compatible(
        self,
    ) -> None:
        stock_raw, base_raw = _build_synthetic_rules(self.manifest, mutate_options=True)
        by_col = build_approvals(self.manifest, rule_rows(stock_raw))
        self.assertEqual(len(by_col['text']), 11)
        self.assertEqual(len(by_col['script']), 4)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stock_dir = tmp_path / 'stock'
            base_dir = tmp_path / 'base'
            out_dir = tmp_path / 'out_replay'
            (stock_dir / 'data/campaign').mkdir(parents=True)
            (base_dir / 'overlay/data/campaign').mkdir(parents=True)
            (base_dir / 'overlay/data/strings').mkdir(parents=True)

            (stock_dir / RULES).write_bytes(
                stock_raw.encode('utf-8', 'surrogateescape')
            )
            (base_dir / 'overlay' / RULES).write_bytes(
                base_raw.encode('utf-8', 'surrogateescape')
            )
            (base_dir / 'overlay/data/strings/extra.json').write_text(
                '{"ok": true}\n', encoding='utf-8'
            )
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(
                    [['csv', RULES, 'rules.csv#unrelatedRule$text', 'verified_write']]
                ),
                encoding='utf-8',
            )
            (base_dir / 'changes.json').write_text('[]\n', encoding='utf-8')

            res = replay(base_dir, stock_dir, out_dir, run_audit=False)
            self.assertEqual(res['applied_total'], 15)
            self.assertEqual(res['applied_text'], 11)
            self.assertEqual(res['applied_script'], 4)

            cand_dir = Path(res['candidate'])
            receipts = json.loads(
                (cand_dir / 'verified-mapped.json').read_text('utf-8')
            )
            self.assertEqual(len(receipts), 16)

            # Out dir already exists -> must reject
            with self.assertRaises(ReviewRequired):
                replay(base_dir, stock_dir, out_dir, run_audit=False)

            # Verify sibling options column stayed intact on successor base
            cand_rows = rule_rows(
                (cand_dir / 'overlay' / RULES)
                .read_bytes()
                .decode('utf-8', 'surrogateescape')
            )
            self.assertEqual(cand_rows['PLLeaveThreatsC']['options'], 'cont:继续')


if __name__ == '__main__':
    unittest.main()

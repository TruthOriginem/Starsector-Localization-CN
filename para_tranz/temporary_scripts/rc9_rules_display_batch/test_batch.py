"""Unit and negative-control tests for the 74-row RC9 rules.csv display batch."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    Resolution,
    known_closures,
    reconcile,
    rule_key,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.rc9_rules_display_batch.guards import (
    verify_batch_overlay,
    verify_canonical_binding,
    verify_live_candidate_row,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.manifest import (
    OPTIONS_MANIFEST,
    TEXT_MANIFEST,
    load_manifest,
    verify_option_skeleton,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.patcher import (
    apply_display_batch,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

CSV_FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def _render_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator='\r\n')
    writer.writeheader()
    for row in rows.values():
        writer.writerow({k: row[k].replace('\n', '\r\n') for k in CSV_FIELDS})
    return buf.getvalue()


class ManifestAndHoldIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_exact_counts_exclusions_and_pending_holds(self) -> None:
        self.assertEqual(len(self.manifest.approved_options), 32)
        self.assertEqual(len(self.manifest.held_options), 33)
        self.assertEqual(len(self.manifest.approved_text), 42)
        self.assertEqual(len(self.manifest.held_text), 16)
        self.assertEqual(len(self.manifest.approved_items), 74)
        self.assertEqual(len(self.manifest.held_items), 49)
        self.assertFalse(self.manifest.approved_keys & self.manifest.held_keys)

        excluded = {
            rule_key('lppVolturnShrineOption', 'options'),
            rule_key('lppVolturnShrineOptionAgain', 'options'),
            rule_key('lppVolturnShrineOptionPostLPP', 'options'),
            rule_key('CMSNTextSuitedPart1_persean', 'text'),
            rule_key('gaDHOvisitElekIntroz', 'options'),
        }
        self.assertFalse(self.manifest.approved_keys & excluded)

        closures = known_closures()
        for hold in self.manifest.held_items:
            self.assertTrue(hold.reason.strip())
            self.assertTrue(hold.next_action.strip())
            self.assertNotIn(hold.canonical_key, closures)
        self.assertEqual(
            {key: RELOCATED[key] for key in self.manifest.held_keys & RELOCATED.keys()},
            {
                rule_key('plReynardHannanJoinSelNo', 'options'): (
                    rule_key('plReynardHannanJoinSelNoMore', 'options'),
                )
            },
        )
        self.assertNotIn(rule_key('CMSNTextSuitedPart1_persean', 'text'), closures)

        # Every approved text item must strictly reuse canonical old_translation.
        for item in self.manifest.approved_text:
            self.assertEqual(item.approved_value, item.old_translation)

    def test_rejects_forbidden_4551_or_volturn_or_noncanonical_text_in_manifest(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            opt_doc = json.loads(OPTIONS_MANIFEST.read_text(encoding='utf-8'))
            txt_doc = json.loads(TEXT_MANIFEST.read_text(encoding='utf-8'))

            # Inject #1736 Volturn into options manifest.
            bad_opt = json.loads(json.dumps(opt_doc))
            bad_opt['rows'][0]['canonical_index_zero_based'] = 1736
            bad_opt['rows'][0]['old_key'] = 'rules.csv#lppVolturnShrineOption$options'
            bad_opt_path = tmp_dir / 'bad_opt.json'
            bad_opt_path.write_text(json.dumps(bad_opt), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_manifest(bad_opt_path, TEXT_MANIFEST)

            # Inject #4551 [联盟宪章] into text manifest.
            bad_txt = json.loads(json.dumps(txt_doc))
            for row in bad_txt['rows']:
                if row['disposition'] == 'exact_approved_for_isolated':
                    row['canonical_index_zero_based'] = 4551
                    row['old_key'] = 'rules.csv#CMSNTextSuitedPart1_persean$text'
                    row['approved_translation'] = '[联盟宪章]'
                    break
            bad_txt_path = tmp_dir / 'bad_txt.json'
            bad_txt_path.write_text(json.dumps(bad_txt), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_manifest(OPTIONS_MANIFEST, bad_txt_path)

            # Non-canonical text rewrite (differs from old_translation).
            bad_rewrite = json.loads(json.dumps(txt_doc))
            for row in bad_rewrite['rows']:
                if row['disposition'] == 'exact_approved_for_isolated':
                    row['approved_translation'] = row['old_translation'] + '（微调）'
                    break
            bad_rewrite_path = tmp_dir / 'bad_rewrite.json'
            bad_rewrite_path.write_text(json.dumps(bad_rewrite), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_manifest(OPTIONS_MANIFEST, bad_rewrite_path)


class BatchGuardsAndNegativeControlsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()
        self.stock_rows: dict[str, dict[str, str]] = {}
        self.old_rows: dict[str, dict[str, str]] = {}
        self.loc_rows: dict[str, dict[str, str]] = {}
        self.inventory: dict[tuple[str, str, str], Candidate] = {}

        for item in self.manifest.approved_items:
            base = {
                'id': item.rule_id,
                'trigger': 'DialogOptionSelected',
                'conditions': '$option == test_opt',
                'script': '',
                'text': '',
                'options': '',
                'notes': '',
            }
            self.stock_rows[item.rule_id] = dict(base) | {item.field: item.rc9_target}
            self.old_rows[item.rule_id] = dict(base) | {item.field: item.old_source}
            self.loc_rows[item.rule_id] = dict(base) | {
                item.field: item.old_translation
            }
            self.inventory[item.canonical_key] = Candidate(
                'csv',
                RULES,
                item.key,
                'changed_source',
                item.old_source,
                item.old_translation,
                item.rc9_target,
            )

        # Include a held rule and an untouched rule to test non-interference.
        self.stock_rows['kpContact'] = {
            'id': 'kpContact',
            'trigger': 'PickGreeting',
            'conditions': '',
            'script': '',
            'text': 'Stock body',
            'options': '10:kp_contact:Contact',
            'notes': '',
        }
        self.old_rows['kpContact'] = dict(self.stock_rows['kpContact'])
        self.loc_rows['kpContact'] = dict(self.stock_rows['kpContact'])
        self.inventory[rule_key('kpContact', 'options')] = Candidate(
            'csv',
            RULES,
            'rules.csv#kpContact$options',
            'changed_source',
            'kp_contact:Contact',
            'kp_contact:联络人',
            '10:kp_contact:Contact',
        )

        self.stock_raw = _render_csv(self.stock_rows)
        self.baseline_raw = self.stock_raw
        self.patch = apply_display_batch(
            self.baseline_raw, self.stock_raw, self.manifest
        )
        self.overlay_rows = rule_rows(self.patch.patched_csv)
        self.receipts = set(self.manifest.approved_keys)

    def test_salvage_assignment_requires_exact_receipt_and_script(self) -> None:
        source = '$salvageLeaveText = Leave 0'
        translated = '$salvageLeaveText = 离开 0'
        for rid in ('GS_ADVENTURERS_cont2Sel', 'GS_ACADEMY_cont7Sel'):
            with self.subTest(rule=rid):
                key = rule_key(rid, 'script')
                inv = self.inventory | {
                    key: Candidate(
                        *key, 'review_rule_action_or_markup', source, translated, source
                    )
                }
                stock = self.stock_rows | {
                    rid: self.stock_rows[rid] | {'script': source}
                }
                layer = self.overlay_rows | {
                    rid: self.overlay_rows[rid] | {'script': translated}
                }
                verify_batch_overlay(inv, stock, layer, self.receipts | {key})
                with self.assertRaises(ValueError):
                    verify_batch_overlay(inv, stock, layer, self.receipts)
                layer[rid]['script'] = translated + ' 1'
                with self.assertRaises(ValueError):
                    verify_batch_overlay(inv, stock, layer, self.receipts | {key})

    def test_roundtrip_reversibility_and_disjoint_audit_pass(self) -> None:
        verify_rule_receipts(self.stock_rows, self.overlay_rows, self.receipts)
        verify_batch_overlay(
            self.inventory,
            self.stock_rows,
            self.overlay_rows,
            self.receipts,
            manifest=self.manifest,
        )
        # Disjoint baseline (no batch keys present) skips cleanly.
        verify_batch_overlay(
            self.inventory,
            self.stock_rows,
            self.stock_rows,
            set(),
            manifest=self.manifest,
        )
        resolutions = reconcile(self.inventory, self.receipts, {}, {})
        for key in self.manifest.approved_keys:
            self.assertEqual(resolutions[key], Resolution('verified_write', key))
        self.assertEqual(
            resolutions[rule_key('kpContact', 'options')], Resolution('pending')
        )

    def test_rejects_option_id_priority_order_variable_and_label_mutations(
        self,
    ) -> None:
        # 1. Option ID mutated
        bad_id = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_id['TTmarketWeirdModsOutro2a']['options'] = 'cutCommLink:切断通讯链接'
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                bad_id,
                self.receipts,
                manifest=self.manifest,
            )

        # 2. Option priority mutated / stripped
        for bad_opt in ('2:kpGift100k:十万星币。', 'kpGift100k:十万星币。'):
            bad_prio = {k: dict(v) for k, v in self.overlay_rows.items()}
            bad_prio['kp100k']['options'] = bad_opt
            with self.assertRaises(ValueError):
                verify_batch_overlay(
                    self.inventory,
                    self.stock_rows,
                    bad_prio,
                    self.receipts,
                    manifest=self.manifest,
                )

        # 3. Multi-line option order swapped
        with self.assertRaises(ValueError):
            verify_option_skeleton(
                '1:optA:First\n2:optB:Second',
                '1:optA:第一\n2:optB:第二',
                '2:optB:第二\n1:optA:第一',
            )

        # 4. Option variable altered or dropped
        for bad_var in (
            '10:kpOmega:一件 $weaponName，超凡绝伦的大杀器。',
            '10:kpOmega:一件武器，超凡绝伦的大杀器。',
        ):
            bad_overlay = {k: dict(v) for k, v in self.overlay_rows.items()}
            bad_overlay['kpOmega']['options'] = bad_var
            with self.assertRaises(ValueError):
                verify_batch_overlay(
                    self.inventory,
                    self.stock_rows,
                    bad_overlay,
                    self.receipts,
                    manifest=self.manifest,
                )

        # 5. Option label altered away from canonical old translation
        bad_label = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_label['kp100k']['options'] = '1:kpGift100k:十万星币'
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                bad_label,
                self.receipts,
                manifest=self.manifest,
            )

    def test_rejects_text_control_chars_vars_or_boundary_and_noncanonical(
        self,
    ) -> None:
        # 1. Control/markup characters in body text (including [联盟宪章] brackets)
        for bad_text in (
            self.overlay_rows['GS_ADVENTURERS_cont2Sel']['text'] + '[联盟宪章]',
            self.overlay_rows['GS_ADVENTURERS_cont2Sel']['text'] + '}',
            self.overlay_rows['GS_ADVENTURERS_cont2Sel']['text'] + '^n',
        ):
            bad_overlay = {k: dict(v) for k, v in self.overlay_rows.items()}
            bad_overlay['GS_ADVENTURERS_cont2Sel']['text'] = bad_text
            with self.assertRaises(ValueError):
                verify_batch_overlay(
                    self.inventory,
                    self.stock_rows,
                    bad_overlay,
                    self.receipts,
                    manifest=self.manifest,
                )

        # 2. Variable spelling / count drift in body text
        bad_var = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_var['LKEmazalotAskPMYaribay']['text'] = bad_var['LKEmazalotAskPMYaribay'][
            'text'
        ].replace('$HeOrShe', '$heOrShe')
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                bad_var,
                self.receipts,
                manifest=self.manifest,
            )

        # 3. OR branch boundary mutated
        bad_or = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_or['contactNoMissions']['text'] = bad_or['contactNoMissions']['text'].split(
            '\nOR\n'
        )[0]
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                bad_or,
                self.receipts,
                manifest=self.manifest,
            )

        # 4. Non-canonical text translation
        bad_noncanon = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_noncanon['GS_ACADEMY_cont7Sel']['text'] += '。'
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                bad_noncanon,
                self.receipts,
                manifest=self.manifest,
            )

    def test_rejects_missing_partial_fake_receipts_and_unexpected_edits(self) -> None:
        sample_key = next(iter(self.receipts))
        # Missing / partial receipts
        with self.assertRaises(ValueError):
            verify_rule_receipts(
                self.stock_rows, self.overlay_rows, self.receipts - {sample_key}
            )
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                self.overlay_rows,
                self.receipts - {sample_key},
                manifest=self.manifest,
            )

        # Fake / extra receipt without actual file edit
        fake_key = rule_key('kpContact', 'options')
        with self.assertRaises(ValueError):
            verify_rule_receipts(
                self.stock_rows, self.overlay_rows, self.receipts | {fake_key}
            )
        with self.assertRaises(ValueError):
            reconcile(
                self.inventory,
                self.receipts | {rule_key('unknownRule', 'text')},
                {},
                {},
            )

        # Unexpected edit to held or non-display field
        bad_held = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_held['kpContact']['options'] = '10:kp_contact:联络人'
        with self.assertRaises(ValueError):
            verify_rule_receipts(self.stock_rows, bad_held, self.receipts)

        bad_ctrl = {k: dict(v) for k, v in self.overlay_rows.items()}
        bad_ctrl['kp100k']['script'] = 'EndConversation'
        with self.assertRaises(ValueError):
            verify_batch_overlay(
                self.inventory,
                self.stock_rows,
                bad_ctrl,
                self.receipts,
                manifest=self.manifest,
            )
        with self.assertRaises(ValueError):
            verify_rule_receipts(self.stock_rows, bad_ctrl, self.receipts)

        # Target already occupied in baseline or audit rejects replay
        with self.assertRaises(ValueError):
            apply_display_batch(self.patch.patched_csv, self.stock_raw, self.manifest)
        item = self.manifest.approved_options[0]
        verify_canonical_binding(
            item,
            [
                'csv',
                RULES,
                item.key,
                'changed_source',
                item.old_source,
                item.old_translation,
                item.rc9_target,
            ],
            {
                'kind': 'csv',
                'path': RULES,
                'key': item.key,
                'status': 'changed_source',
                'source': item.old_source,
                'translation': item.old_translation,
                'target': item.rc9_target,
                'resolution': {
                    'status': 'pending',
                    'target': None,
                    'additional_targets': [],
                },
            },
        )
        with self.assertRaises(ValueError):
            verify_canonical_binding(
                item,
                [
                    'csv',
                    RULES,
                    item.key,
                    'changed_source',
                    item.old_source,
                    item.old_translation,
                    item.rc9_target,
                ],
                {
                    'kind': 'csv',
                    'path': RULES,
                    'key': item.key,
                    'status': 'changed_source',
                    'source': item.old_source,
                    'translation': item.old_translation,
                    'target': item.rc9_target,
                    'resolution': {
                        'status': 'verified_write',
                        'target': ['csv', RULES, item.key],
                        'additional_targets': [],
                    },
                },
            )
        with self.assertRaises(ValueError):
            verify_live_candidate_row(
                item,
                self.stock_rows[item.rule_id],
                dict(self.stock_rows[item.rule_id]) | {'options': item.approved_value},
                self.old_rows[item.rule_id],
                self.loc_rows[item.rule_id],
            )
        # Line-ending normalization is only for comparison, leaving other bytes alone.
        verify_live_candidate_row(
            item,
            self.stock_rows[item.rule_id],
            self.stock_rows[item.rule_id],
            self.old_rows[item.rule_id],
            self.loc_rows[item.rule_id],
        )
        self.assertEqual(
            normalize(self.overlay_rows['gaKAArroyoVisitBreakIn']['text']),
            self.manifest.approved_by_key[
                rule_key('gaKAArroyoVisitBreakIn', 'text')
            ].approved_value,
        )

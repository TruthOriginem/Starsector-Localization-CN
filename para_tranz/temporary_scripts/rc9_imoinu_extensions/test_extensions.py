"""Isolated unit tests for the 10 Imoinu cluster extensions and 1 held item."""

from __future__ import annotations

import copy
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED as BASE_EXTENDED,
)
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    Closure,
    Resolution,
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import check_options, check_rule_text

from .guards import (
    CONV_OPTION_LEAVE_EN,
    CONV_OPTION_LEAVE_ZH,
    HELD_KEYS,
    HELD_REUSABLE_ITEM,
    OFFER_CHECK_BUCKET,
    OPTION_BUCKETS,
    SOURCE_KEYS,
    SPECS,
    TARGET_KEYS,
    UNTOUCHED_TARGET_SIBLING_FIELDS,
    WITNESS_CONTROLS,
    verify_legacy_sources,
    verify_overlay,
)
from .guards import (
    EXTENDED as IMOIINU_EXTENDED,
)
from .replay import replay


def _empty_row(rid: str) -> dict[str, str]:
    return {
        'id': rid,
        'trigger': '',
        'conditions': '',
        'script': '',
        'text': '',
        'options': '',
        'notes': '',
    }


def _make_stock_rows() -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    rows['imoinuUmbraGoBackB'] = _empty_row('imoinuUmbraGoBackB')
    for rid in OFFER_CHECK_BUCKET:
        rows[rid] = _empty_row(rid) | {'trigger': 'ImoinuKatoOfferCheck'}
    for opt_id, bucket in OPTION_BUCKETS.items():
        for rid in bucket:
            rows.setdefault(
                rid,
                _empty_row(rid)
                | {
                    'trigger': 'DialogOptionSelected',
                    'conditions': f'$option == {opt_id}',
                },
            )
    for rid, controls in WITNESS_CONTROLS.items():
        rows[rid] = rows.get(rid, _empty_row(rid)) | controls
    rows['convOptionLeave']['options'] = CONV_OPTION_LEAVE_EN
    for (rid, field), value in UNTOUCHED_TARGET_SIBLING_FIELDS.items():
        rows.setdefault(rid, _empty_row(rid))[field] = value
    for spec in SPECS:
        rows[spec.source_rule_id][spec.field] = spec.donor_source
        rows[spec.target_rule_id][spec.field] = spec.target_source
    return rows


def _make_rules_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    cols = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer.writerow(cols)
    for row in rows.values():
        writer.writerow([row[c] for c in cols])
    return buf.getvalue()


def _make_inventory() -> dict[tuple[str, str, str], Candidate]:
    by_idx: dict[int, tuple[tuple[str, str, str], Candidate]] = {}
    for spec in SPECS:
        by_idx[spec.inventory_index] = (
            spec.source_key,
            Candidate(
                *spec.source_key,
                spec.inventory_status,
                spec.donor_source,
                spec.donor_translation,
                spec.donor_source,
            ),
        )
    by_idx[HELD_REUSABLE_ITEM.inventory_index] = (
        HELD_REUSABLE_ITEM.claimed_source_key,
        Candidate(
            *HELD_REUSABLE_ITEM.claimed_source_key,
            HELD_REUSABLE_ITEM.inventory_status,
            (
                'imoinuUmbra_offerHelpWeapons:Give 10 units of heavy armaments\n'
                'imoinuUmbra_offerHelpCredits:Give 25,000 credits\n'
                'imoinuUmbra_offerHelpSupplies:Give 100 units of supplies\n'
                'imoinuUmbra_offerHelpBack:"Maybe another time."'
            ),
            (
                'imoinuUmbra_offerHelpWeapons:交付 10 单位重型武器\n'
                'imoinuUmbra_offerHelpCredits:交付 25,000 星币\n'
                'imoinuUmbra_offerHelpSupplies:交付 100 单位补给\n'
                'imoinuUmbra_offerHelpBack:"算了，下次吧。"'
            ),
            '',
        ),
    )
    max_idx = max(by_idx)
    ordered: dict[tuple[str, str, str], Candidate] = {}
    for idx in range(max_idx + 1):
        if idx in by_idx:
            key, cand = by_idx[idx]
            ordered[key] = cand
        else:
            dummy = rule_key(f'dummy_{idx}', 'text')
            ordered[dummy] = Candidate(
                *dummy, 'same_key_same_source_candidate', 'A', '甲', 'A'
            )
    for src_key in BASE_EXTENDED:
        ordered.setdefault(
            src_key,
            Candidate(*src_key, 'same_key_same_source_candidate', 'A', '甲', 'A'),
        )
    return ordered


class ExtendedReconcileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old_reloc = rule_key('old_reloc', 'text')
        self.new_reloc = rule_key('new_reloc', 'text')
        self.retired = rule_key('retired_rule', 'text')
        self.inventory = {
            self.old_reloc: Candidate(*self.old_reloc, 'missing_key', 'A', '甲', None),
            **{
                spec.source_key: Candidate(
                    *spec.source_key,
                    spec.inventory_status,
                    spec.donor_source,
                    spec.donor_translation,
                    spec.donor_source,
                )
                for spec in SPECS
            },
            HELD_REUSABLE_ITEM.claimed_source_key: Candidate(
                *HELD_REUSABLE_ITEM.claimed_source_key,
                HELD_REUSABLE_ITEM.inventory_status,
                'A\nimoinuUmbra_offerHelpBack:"Maybe another time."',
                '甲\nimoinuUmbra_offerHelpBack:"算了，下次吧。"',
                '',
            ),
            self.retired: Candidate(*self.retired, 'missing_key', 'B', '乙', None),
        }
        self.closures = {self.retired: Closure('not_loaded', 'missing_key')}
        self.relocated = {self.old_reloc: (self.new_reloc,)}

    def test_extended_disjoint_with_existing_audit(self) -> None:
        self.assertLessEqual(IMOIINU_EXTENDED.items(), BASE_EXTENDED.items())
        self.assertFalse(RELOCATED.keys() & IMOIINU_EXTENDED.keys())
        self.assertFalse(set(TARGET_KEYS) & set(HELD_KEYS))
        self.assertEqual(len(SPECS), 10)
        self.assertEqual(len(IMOIINU_EXTENDED), 5)

    def test_reconcile_without_double_count(self) -> None:
        base_res = reconcile(
            self.inventory,
            {*SOURCE_KEYS, self.new_reloc},
            self.relocated,
            self.closures,
            IMOIINU_EXTENDED,
        )
        for src_key in SOURCE_KEYS:
            self.assertEqual(base_res[src_key], Resolution('verified_write', src_key))
        self.assertEqual(
            base_res[HELD_REUSABLE_ITEM.claimed_source_key], Resolution('pending')
        )

        ext_res = reconcile(
            self.inventory,
            {*SOURCE_KEYS, *TARGET_KEYS, self.new_reloc},
            self.relocated,
            self.closures,
            IMOIINU_EXTENDED,
        )
        self.assertEqual(set(ext_res), set(self.inventory))
        for src_key, targets in IMOIINU_EXTENDED.items():
            self.assertEqual(
                ext_res[src_key],
                Resolution('verified_write', src_key, targets),
            )
        for tgt_key in TARGET_KEYS:
            self.assertNotIn(tgt_key, ext_res)

    def test_reconcile_rejects_partial_or_unreceipted_extension(self) -> None:
        for src_key, targets in IMOIINU_EXTENDED.items():
            with self.assertRaisesRegex(ValueError, '缺少原键回执'):
                reconcile(
                    self.inventory,
                    (set(SOURCE_KEYS) - {src_key}) | set(targets),
                    self.relocated,
                    self.closures,
                    IMOIINU_EXTENDED,
                )
            if len(targets) > 1:
                with self.assertRaisesRegex(ValueError, '扩展目标回执不完整'):
                    reconcile(
                        self.inventory,
                        {*SOURCE_KEYS, targets[0]},
                        self.relocated,
                        self.closures,
                        IMOIINU_EXTENDED,
                    )

        # Unreceipted imoinuUmbraOfferHelp$options cannot be added to EXTENDED.
        bad_extended = {
            **IMOIINU_EXTENDED,
            HELD_REUSABLE_ITEM.claimed_source_key: (HELD_REUSABLE_ITEM.target_key,),
        }
        with self.assertRaisesRegex(ValueError, '缺少原键回执'):
            reconcile(
                self.inventory,
                {*SOURCE_KEYS, HELD_REUSABLE_ITEM.target_key},
                self.relocated,
                self.closures,
                bad_extended,
            )


class GuardsAndReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = _make_stock_rows()
        excluded = {spec.target_rule_id for spec in SPECS} | {
            HELD_REUSABLE_ITEM.target_rule_id
        }
        self.orig = {k: dict(v) for k, v in self.stock.items() if k not in excluded}
        self.orig['imoinuUmbraOfferHelp']['options'] = (
            'imoinuUmbra_offerHelpWeapons:Give 10 units of heavy armaments\n'
            'imoinuUmbra_offerHelpCredits:Give 25,000 credits\n'
            'imoinuUmbra_offerHelpSupplies:Give 100 units of supplies\n'
            'imoinuUmbra_offerHelpBack:"Maybe another time."'
        )
        self.loc = copy.deepcopy(self.orig)
        self.loc['imoinuUmbraOfferHelp']['options'] = (
            'imoinuUmbra_offerHelpWeapons:交付 10 单位重型武器\n'
            'imoinuUmbra_offerHelpCredits:交付 25,000 星币\n'
            'imoinuUmbra_offerHelpSupplies:交付 100 单位补给\n'
            'imoinuUmbra_offerHelpBack:"算了，下次吧。"'
        )
        for spec in SPECS:
            self.loc[spec.source_rule_id][spec.field] = spec.donor_translation

        self.base_overlay = copy.deepcopy(self.stock)
        self.base_overlay['convOptionLeave']['options'] = CONV_OPTION_LEAVE_ZH
        for spec in SPECS:
            self.base_overlay[spec.source_rule_id][spec.field] = spec.donor_translation

        self.cand_overlay = copy.deepcopy(self.base_overlay)
        for spec in SPECS:
            self.cand_overlay[spec.target_rule_id][spec.field] = spec.target_translation

        self.inventory = _make_inventory()
        self.base_receipts = set(SOURCE_KEYS) | {rule_key('convOptionLeave', 'options')}
        self.cand_receipts = self.base_receipts | set(TARGET_KEYS)

    def test_translations_pass_rule_data_guards(self) -> None:
        for spec in SPECS:
            if spec.field == 'text':
                self.assertIsNone(
                    check_rule_text(spec.target_source, spec.target_translation)
                )
            else:
                self.assertIsNone(
                    check_options(spec.target_source, spec.target_translation)
                )

    def test_guards_positive_and_negative(self) -> None:
        verify_legacy_sources(self.orig, self.loc, self.stock)
        verify_overlay(
            self.inventory, self.stock, self.base_overlay, self.base_receipts
        )
        verify_overlay(
            self.inventory, self.stock, self.cand_overlay, self.cand_receipts
        )

        # Reject partial target receipts.
        with self.assertRaisesRegex(ReviewRequired, '同时存在或同时缺席'):
            verify_overlay(
                self.inventory,
                self.stock,
                self.cand_overlay,
                self.base_receipts | {TARGET_KEYS[0]},
            )

        # Reject receipt/overlay mismatch.
        with self.assertRaisesRegex(ReviewRequired, '隔离层内容与回执状态不符'):
            verify_overlay(
                self.inventory, self.stock, self.base_overlay, self.cand_receipts
            )
        with self.assertRaisesRegex(ReviewRequired, '隔离层内容与回执状态不符'):
            verify_overlay(
                self.inventory, self.stock, self.cand_overlay, self.base_receipts
            )

        # Reject touching held imoinuARCofferBack$options.
        bad_held_receipt = copy.deepcopy(self.cand_overlay)
        with self.assertRaisesRegex(ReviewRequired, '不得持有写入回执'):
            verify_overlay(
                self.inventory,
                self.stock,
                bad_held_receipt,
                self.cand_receipts | set(HELD_KEYS),
            )
        bad_held_write = copy.deepcopy(self.cand_overlay)
        bad_held_write['imoinuARCofferBack']['options'] = (
            'imoinuUmbra_offerHelpDoneCheck:"算了，下次吧。"'
        )
        with self.assertRaisesRegex(
            ReviewRequired, 'imoinuARCofferBack.options 见证字段发生漂移'
        ):
            verify_overlay(
                self.inventory, self.stock, bad_held_write, self.cand_receipts
            )

        # Reject priority prefix injection on AllDone3a$options.
        bad_prefix = copy.deepcopy(self.cand_overlay)
        bad_prefix['imoinuUmbraOfferHelpAllDone3a']['options'] = (
            '100:cutCommLink:切断通讯链接'
        )
        with self.assertRaisesRegex(ReviewRequired, '隔离层内容与回执状态不符'):
            verify_overlay(self.inventory, self.stock, bad_prefix, self.cand_receipts)

        # Reject mutating sibling text on DoneCheck2during.
        bad_sibling = copy.deepcopy(self.cand_overlay)
        bad_sibling['ImoinuUmbOfferHelpDoneCheck2during']['text'] = '已改写正文'
        with self.assertRaisesRegex(ReviewRequired, '相邻显示字段'):
            verify_overlay(self.inventory, self.stock, bad_sibling, self.cand_receipts)

        # Reject mutating script on DoneCheckD.
        bad_script = copy.deepcopy(self.cand_overlay)
        bad_script['imoinuUmbraOfferHelpDoneCheckD']['script'] = (
            'SDR_CMD updateARCeffects\n'
        )
        with self.assertRaisesRegex(ReviewRequired, '见证字段发生漂移'):
            verify_overlay(self.inventory, self.stock, bad_script, self.cand_receipts)

        # Reject extra "She nods." rule in RC9 stock.
        extra_nods = copy.deepcopy(self.stock)
        extra_nods['ExtraNods'] = _empty_row('ExtraNods') | {
            'trigger': 'DialogOptionSelected',
            'text': 'She nods.',
        }
        with self.assertRaisesRegex(ReviewRequired, '同文 "She nods."'):
            verify_legacy_sources(self.orig, self.loc, extra_nods)

    def test_isolated_replay_and_byte_exact_reverse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stock_csv = root / 'stock.csv'
            stock_csv.write_bytes(_make_rules_csv(self.stock).encode('utf-8'))

            base_dir = root / 'base'
            (base_dir / 'overlay' / 'data' / 'campaign').mkdir(parents=True)
            (base_dir / 'overlay' / 'data' / 'other.txt').write_text(
                'keep-untouched\n', encoding='utf-8'
            )
            (base_dir / 'overlay' / RULES).write_bytes(
                _make_rules_csv(self.base_overlay).encode('utf-8')
            )
            (base_dir / 'changes.json').write_text('{"writes": []}\n', encoding='utf-8')
            (base_dir / 'verified-mapped.json').write_text(
                json.dumps(
                    [
                        [kind, path, key, 'verified_write']
                        for kind, path, key in sorted(self.base_receipts)
                    ]
                ),
                encoding='utf-8',
            )

            out_dir = root / 'out'
            cand_dir = replay(base_dir, stock_csv, out_dir)
            self.assertEqual(
                json.loads((cand_dir / 'result.json').read_text(encoding='utf-8')),
                [
                    ['csv', RULES, spec.target_key_str, 'verified_write']
                    for spec in SPECS
                ],
            )
            receipts = json.loads(
                (cand_dir / 'verified-mapped.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(receipts), len(self.base_receipts) + len(TARGET_KEYS))
            self.assertEqual(
                (cand_dir / 'overlay' / 'data' / 'other.txt').read_text(
                    encoding='utf-8'
                ),
                'keep-untouched\n',
            )

            with self.assertRaisesRegex(ReviewRequired, '已包含目标回执'):
                replay(cand_dir, stock_csv, root / 'out2')


if __name__ == '__main__':
    unittest.main()

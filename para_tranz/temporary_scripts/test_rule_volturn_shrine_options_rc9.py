"""Unit tests for the fixed Volturn #1736/#1737 candidate and witness guards."""

from __future__ import annotations

import json
import unittest
from copy import deepcopy

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    VOLTURN_SHRINE_POST_LPP_RULE,
    VOLTURN_SHRINE_STOCK_OPTION,
    VOLTURN_SHRINE_ZH_OPTION,
)
from para_tranz.temporary_scripts.rc9_volturn_options import prepare
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS


class VolturnWitnessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.witness = json.loads(prepare.WITNESS.read_text(encoding='utf-8-sig'))
        self.canonical_by_row = {
            entry['row']: list(entry['canonical']) for entry in self.witness
        }
        self.mapped_by_row = {
            entry['row']: dict(zip(FIELDS, entry['canonical'], strict=True))
            | {'resolution': deepcopy(entry['resolution'])}
            for entry in self.witness
        }
        self.old_rows = {
            entry['old']['id']: dict(entry['old']) for entry in self.witness
        }
        self.donor_rows = {
            entry['donor']['id']: dict(entry['donor']) for entry in self.witness
        }
        self.stock_rows = {
            entry['stock']['id']: dict(entry['stock'])
            for entry in self.witness
            if entry['stock'] is not None
        }
        self.baseline_rows = {
            entry['baseline']['id']: dict(entry['baseline'])
            for entry in self.witness
            if entry['baseline'] is not None
        }

    def test_fixed_witness_approves_only_1736_and_1737(self) -> None:
        approvals = prepare.validate_witness_rows(
            self.witness,
            self.canonical_by_row,
            self.mapped_by_row,
            self.old_rows,
            self.old_rows,
            self.donor_rows,
            self.stock_rows,
            self.baseline_rows,
        )
        self.assertEqual(
            [(a.key, a.rule_id, a.source, a.translation) for a in approvals],
            [
                (
                    'rules.csv#lppVolturnShrineOption$options',
                    'lppVolturnShrineOption',
                    VOLTURN_SHRINE_STOCK_OPTION,
                    VOLTURN_SHRINE_ZH_OPTION,
                ),
                (
                    'rules.csv#lppVolturnShrineOptionAgain$options',
                    'lppVolturnShrineOptionAgain',
                    VOLTURN_SHRINE_STOCK_OPTION,
                    VOLTURN_SHRINE_ZH_OPTION,
                ),
            ],
        )

    def test_rejects_control_option_or_1738_drift(self) -> None:
        bad_control = deepcopy(self.baseline_rows)
        bad_control['lppVolturnShrineOption']['conditions'] = '$market.id == gilead'
        with self.assertRaisesRegex(ValueError, 'RC9 原版或基底行漂移'):
            prepare.validate_witness_rows(
                self.witness,
                self.canonical_by_row,
                self.mapped_by_row,
                self.old_rows,
                self.old_rows,
                self.donor_rows,
                self.stock_rows,
                bad_control,
            )

        bad_prio = deepcopy(self.witness)
        bad_prio[0]['stock']['options'] = (
            '3:lpp_volturnVisitStart:Take a shuttle to visit the Luddic shrine'
        )
        bad_prio_stock = deepcopy(self.stock_rows)
        bad_prio_stock['lppVolturnShrineOption']['options'] = (
            '3:lpp_volturnVisitStart:Take a shuttle to visit the Luddic shrine'
        )
        with self.assertRaisesRegex(ValueError, 'RC9 原版或基底行漂移'):
            prepare.validate_witness_rows(
                bad_prio,
                self.canonical_by_row,
                self.mapped_by_row,
                self.old_rows,
                self.old_rows,
                self.donor_rows,
                bad_prio_stock,
                self.baseline_rows,
            )

        bad_1738_present = deepcopy(self.baseline_rows) | {
            VOLTURN_SHRINE_POST_LPP_RULE: dict(
                self.old_rows[VOLTURN_SHRINE_POST_LPP_RULE]
            )
        }
        with self.assertRaisesRegex(ValueError, '1738 不得在 RC9 原版或基底中存在'):
            prepare.validate_witness_rows(
                self.witness,
                self.canonical_by_row,
                self.mapped_by_row,
                self.old_rows,
                self.old_rows,
                self.donor_rows,
                self.stock_rows,
                bad_1738_present,
            )

        bad_mapped = deepcopy(self.mapped_by_row)
        bad_mapped[1736]['resolution']['status'] = 'verified_write'
        with self.assertRaisesRegex(ValueError, '1736 处置状态必须为 pending'):
            prepare.validate_witness_rows(
                self.witness,
                self.canonical_by_row,
                bad_mapped,
                self.old_rows,
                self.old_rows,
                self.donor_rows,
                self.stock_rows,
                self.baseline_rows,
            )


if __name__ == '__main__':
    unittest.main()

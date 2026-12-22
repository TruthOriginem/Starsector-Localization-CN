import csv
import io
import unittest
from dataclasses import replace
from unittest.mock import patch

from .rule_kantas_den_dev_rc9 import MOVED, patch_rules, read_witness, rule_rows


def table(rows: dict[str, dict[str, str]]) -> str:
    with io.StringIO(newline='') as target:
        writer = csv.DictWriter(
            target,
            fieldnames=[
                'id',
                'trigger',
                'conditions',
                'script',
                'text',
                'options',
                'notes',
            ],
        )
        writer.writeheader()
        writer.writerows({'id': rid, **row} for rid, row in rows.items())
        return target.getvalue()


class KantaDevTests(unittest.TestCase):
    def setUp(self) -> None:
        self.moves, self.old, self.new = read_witness()
        self.donor = {rid: row.copy() for rid, row in self.old.items()}
        for move in self.moves:
            self.donor[move.old][move.field] = move.rc8_translation
        self.stable = table(self.new)

    def apply_rules(self, baseline: str, receipts: set[str] | None = None) -> str:
        patched, _ = patch_rules(
            self.stable, baseline, table(self.old), table(self.donor), receipts or set()
        )
        return patched

    def test_only_six_new_fields_change(self) -> None:
        before, after = map(rule_rows, (self.stable, self.apply_rules(self.stable)))
        self.assertEqual(list(before), list(after))
        self.assertEqual(
            {
                (rid, f)
                for rid, row in before.items()
                for f, text in row.items()
                if after[rid][f] != text
            },
            set(MOVED.values()),
        )
        for m in self.moves:
            self.assertEqual(after[m.new][m.field], m.target_translation)

    def test_rc9_changed_route_or_legacy_alias_is_rejected(self) -> None:
        for baseline, reason in (
            (
                self.stable.replace('$global.isDevMode', '!$global.isDevMode'),
                '路由漂移',
            ),
            (self.stable + table(self.old).split('\r\n', 1)[1], '旧 DEV 路由'),
            (
                self.stable.replace(
                    'FireAll DEVkantasDenOpts', 'FireBest DEVkantasDenOpts'
                ),
                '路由漂移',
            ),
        ):
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ValueError, reason),
            ):
                self.apply_rules(baseline)

    def test_option_identity_and_script_style_cannot_be_translated(self) -> None:
        for column, source, replacement in (
            ('options', 'DEV_kantasDenSelD', 'made_up_id'),
            ('script', ' bad', ' good'),
        ):
            chosen = next(
                m
                for m in self.moves
                if m.field == column and source in m.target_translation
            )
            candidate = replace(
                chosen,
                target_translation=chosen.target_translation.replace(
                    source, replacement
                ),
            )
            changes = [candidate if m == chosen else m for m in self.moves]
            with (
                self.subTest(column=column),
                patch(
                    f'{patch_rules.__module__}.read_witness',
                    return_value=(changes, self.old, self.new),
                ),
                self.assertRaisesRegex(ValueError, '仅改 RC9 显示参数'),
            ):
                self.apply_rules(self.stable)

    def test_donor_and_both_receipt_identities_are_guarded(self) -> None:
        move = self.moves[0]
        for rid in (move.old, move.new):
            with (
                self.subTest(rid=rid),
                self.assertRaisesRegex(ValueError, '已存在回执'),
            ):
                self.apply_rules(self.stable, {move.key(rid)})
        self.donor[move.old][move.field] = '伪造译文'
        with self.assertRaisesRegex(ValueError, '旧译或旧控制流漂移'):
            self.apply_rules(self.stable)

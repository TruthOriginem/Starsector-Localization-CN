"""Fail-closed controls for the two independent display-only batches."""

import unittest
from unittest.mock import patch

from para_tranz.temporary_scripts import rule_body_pure_menu_rc9 as menu
from para_tranz.temporary_scripts import rule_body_scriptless_display_rc9 as scriptless
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class PureMenuTests(unittest.TestCase):
    def setUp(self) -> None:
        ids = {a.rule_id for a in menu.read_manifest()}
        self.w = menu.read_routes(ids)
        self.stock = {
            rid: dict(zip(menu.FIELDS, fields, strict=True)) | {'id': rid, 'text': ''}
            for rid, fields in self.w['fields'].items()
        }
        # Witness fields are stored alphabetically; restore the observed CSV order.
        lists = (
            *self.w['buckets'].values(),
            *self.w['publishers'].values(),
            *self.w['refs'].values(),
        )
        ordered = dict.fromkeys(self.stock)
        # Small control inputs borrow the real scope; binding-order checks are run
        # with the full RC9 table by the production replay, not synthesized here.
        self.index = {entry['gate']: [rid] for rid, entry in self.w['roots'].items()}
        for ids_in_scope in lists:
            self.assertTrue(all(rid in ordered for rid in ids_in_scope))

    def test_intercept_drift(self) -> None:
        self.w['fields'][menu.INTERCEPT][1] += '\n$drift'
        with self.assertRaisesRegex(ReviewRequired, '拦截'):
            menu.check_routes(self.stock, self.stock, self.w, set())

    def test_complete_bucket_and_script_do_not_accept_receipts(self) -> None:
        # Isolate the complete bucket guard and one per-row control from indexing.
        trigger = next(t for t in self.w['buckets'] if t != menu.INTERCEPT_TRIGGER)
        leaf = self.w['buckets'][trigger][0]
        with (
            patch.object(menu, 'full_bucket', return_value=self.index),
            patch.object(
                menu,
                'scan_bindings',
                return_value=(self.w['publishers'], self.w['refs']),
            ),
        ):
            base = self.stock | {'extra': self.stock[leaf] | {'id': 'extra'}}
            with self.assertRaisesRegex(ReviewRequired, '完整后继桶'):
                menu.check_routes(self.stock, base, self.w, set())
            # Preserve stock row fields and arrange the frozen bucket order.
            stock = {
                rid: self.stock[rid]
                for rid in dict.fromkeys(
                    [
                        *(rid for ids in self.w['buckets'].values() for rid in ids),
                        *self.stock,
                    ]
                )
            }
            menu.check_routes(stock, stock, self.w, set())
            base = stock | {
                menu.YARIBAY: stock[menu.YARIBAY] | {'script': menu.YARIBAY_ZH}
            }
            receipt = {f'rules.csv#{menu.YARIBAY}$script'}
            menu.check_routes(stock, base, self.w, receipt)
            base[menu.YARIBAY]['script'] += '\nAddTextSmall "extra"'
            with self.assertRaisesRegex(ReviewRequired, 'Yaribay5'):
                menu.check_routes(stock, base, self.w, receipt)


class ScriptlessTests(unittest.TestCase):
    def test_exact_options_and_receipt_are_both_required(self) -> None:
        self.assertEqual(len(scriptless.read_manifest()), 10)
        for e in scriptless.read_manifest():
            rid = e['rule']
            common = dict(trigger=e['trigger'], conditions=e['conditions'], script='')
            stock = {rid: common | dict(text=e['stock'], options=e['stock_options'])}
            old = {rid: stock[rid] | dict(options=e['rc8_options'])}
            base = {rid: stock[rid] | dict(options=e['merged_options'])}
            donor = {rid: old[rid] | dict(text=e['old'])}
            keys = {f'rules.csv#{rid}$options'}
            with self.subTest(rid=rid):
                scriptless.check_entry(e, stock, base, old, donor, keys)
                with self.assertRaisesRegex(ReviewRequired, '选项'):
                    scriptless.check_entry(e, stock, base, old, donor, set())
                base[rid]['options'] += '\nextra:extra'
                with self.assertRaisesRegex(ReviewRequired, '选项'):
                    scriptless.check_entry(e, stock, base, old, donor, keys)
                base[rid]['script'] = 'FireAll PopulateOptions'
                with self.assertRaisesRegex(ReviewRequired, '无脚本'):
                    scriptless.check_entry(e, stock, base, old, donor, keys)

    def test_dynamic_brackets_refused(self) -> None:
        self.assertEqual(scriptless.strip_literal_brackets('[literal]'), 'literal')
        for text in ('[ $playerName ]', '[outer[inner]]', '[broken', '[over\nline]'):
            with self.subTest(text=text), self.assertRaises(ReviewRequired):
                scriptless.strip_literal_brackets(text)


if __name__ == '__main__':
    unittest.main()

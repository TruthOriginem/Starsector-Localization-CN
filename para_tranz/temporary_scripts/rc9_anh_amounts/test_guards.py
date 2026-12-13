"""Focused tests of paired receipts, exact text, controls and inventory witnesses."""

import copy
import unittest

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)

from .guards import DATA, IDS, ITEMS, KEYS, verify_audit_overlay


def fixture():
    inventory = {('dummy', str(i), ''): None for i in range(11161)}
    for item, key in zip(ITEMS, KEYS, strict=True):
        inventory[key] = Candidate(
            *key,
            'same_key_same_source_candidate',
            item['source'],
            item['translation'],
            item['source'],
        )
    keys = list(inventory)
    for item, key in zip(ITEMS, KEYS, strict=True):
        old_index = keys.index(key)
        keys[item['index']], keys[old_index] = keys[old_index], keys[item['index']]
    inventory = {k: inventory[k] for k in keys}
    stock = {rid: dict(fields) for rid, fields in DATA['witness'].items()}
    for item, rid in zip(ITEMS, IDS, strict=True):
        stock[rid] = {**item['stock'], 'text': item['source']}
    for rid, witness in DATA['witness'].items():
        if 'action' in witness:
            stock[rid]['options'] = witness['action'] + ':Continue'
    overlay = copy.deepcopy(stock)
    return inventory, stock, overlay


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.inv, self.stock, self.overlay = fixture()

    def call(self, receipts):
        verify_audit_overlay(self.inv, self.stock, self.overlay, receipts)

    def translate(self):
        for rid, item in zip(IDS, ITEMS, strict=True):
            self.overlay[rid]['text'] = item['translation']

    def test_all_original(self):
        self.call(set())

    def test_both_exact(self):
        self.translate()
        self.call(set(KEYS))

    def test_partial_receipt(self):
        self.translate()
        with self.assertRaises(ReviewRequired):
            self.call({KEYS[0]})

    def test_missing_receipts(self):
        self.translate()
        with self.assertRaises(ReviewRequired):
            self.call(set())

    def test_receipts_without_translation(self):
        with self.assertRaises(ReviewRequired):
            self.call(set(KEYS))

    def test_half_written(self):
        self.overlay[IDS[0]]['text'] = ITEMS[0]['translation']
        with self.assertRaises(ReviewRequired):
            self.call(set(KEYS))

    def test_translation_drift(self):
        self.translate()
        self.overlay[IDS[0]]['text'] = self.overlay[IDS[0]]['text'].replace(
            ' 10,000 ', '10,000'
        )
        with self.assertRaises(ReviewRequired):
            self.call(set(KEYS))

    def test_highlight_script_drift(self):
        self.overlay[IDS[1]]['script'] += '\nBadCommand'
        with self.assertRaises(ReviewRequired):
            self.call(set())

    def test_reward_drift(self):
        self.overlay['anhRewardHigh']['script'] = self.overlay['anhRewardHigh'][
            'script'
        ].replace('17000', '10000')
        with self.assertRaises(ReviewRequired):
            self.call(set())

    def test_publisher_drift(self):
        self.overlay['anhCantinaAskTerroristC']['options'] = 'other:Continue'
        with self.assertRaises(ReviewRequired):
            self.call(set())

    def test_extra_action_with_receipt(self):
        rid = 'anhCantinaAskTransport'
        self.overlay[rid]['options'] += '\nanh_cantinaChargeMore:Continue'
        with self.assertRaises(ReviewRequired):
            self.call({('csv', RULES, f'rules.csv#{rid}$options')})

    def test_stock_text_drift_after_translation(self):
        self.translate()
        self.stock[IDS[0]]['text'] += '!'
        with self.assertRaises(ReviewRequired):
            self.call(set(KEYS))

    def test_reward_first_line_is_not_a_free_command(self):
        row = self.overlay['anhRewardLow']
        row['script'] = 'AddCredits 17000\n' + row['script'].split('\n', 1)[1]
        with self.assertRaises(ReviewRequired):
            self.call({('csv', RULES, 'rules.csv#anhRewardLow$script')})

    def test_option_receipt(self):
        key = ('csv', RULES, f'rules.csv#{IDS[0]}$options')
        self.overlay[IDS[0]]['options'] = ITEMS[0]['translated_options']
        with self.assertRaises(ReviewRequired):
            self.call(set())
        self.call({key})

    def test_inventory_drift(self):
        self.inv[KEYS[0]] = self.inv[KEYS[0]].__class__(
            *KEYS[0],
            'same_key_same_source_candidate',
            'bad',
            ITEMS[0]['translation'],
            ITEMS[0]['source'],
        )
        with self.assertRaises(ReviewRequired):
            self.call(set())


if __name__ == '__main__':
    unittest.main()

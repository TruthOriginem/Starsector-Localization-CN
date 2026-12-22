"""Focused tests for the RC9 display-only option witnesses."""

import unittest

from . import rule_options_display_rc9 as display
from .rule_options_same_source import Batch
from .rule_options_transaction import Witness


def row(
    trigger: str, *, conditions: str = '', script: str = '', options: str = ''
) -> dict[str, str]:
    return dict(trigger=trigger, conditions=conditions, script=script, options=options)


class DisplayOptionRulesTest(unittest.TestCase):
    def test_manifest_preserves_explicit_priorities_and_inactive_option(self) -> None:
        batch, proof = display.read_batch()
        self.assertEqual(len(batch.approvals), 16)
        self.assertEqual(
            proof['buckets'].keys(),
            {'ZGRstartPitch8opts', 'gaTJ_briefing5response', 'PKHackStoryWhatDo'},
        )
        by_id = {a.rule_id: a for a in batch.approvals}
        self.assertTrue(
            by_id['gaFC_relayObjectInteraction'].translation.startswith(
                '1:gaFC_installHack:'
            )
        )
        ulmus = by_id[display.ULMUS]
        self.assertEqual(
            ulmus.source.splitlines()[-1], ulmus.translation.splitlines()[-1]
        )
        self.assertIn('$global.jethroName', ulmus.translation)

    def test_hyphenated_alias_cannot_evade_prefix_guard(self) -> None:
        batch = Batch([], {}, {}, {})
        proof = display.RouteProof(
            rows={},
            layer_scripts={},
            routes={'test_action': ['choice']},
            prefix_routes={'test_action': ['choice']},
            publishers={'test_action': ['publisher']},
            buckets={},
            held={},
        )
        stock = {
            'choice': row('DialogOptionSelected', conditions='$option == test_action'),
            'publisher': row('Menu', options='1:test_action:Visible label'),
        }
        display.check_routes(stock, batch, proof, stock=True)
        new_route = row(
            'DialogOptionSelected', conditions='$option == test_action-shadow'
        )
        with self.assertRaisesRegex(
            display.ReviewRequired, 'prefix_routes/test_action'
        ):
            display.check_routes(stock | {'copy': new_route}, batch, proof, stock=False)
        with self.assertRaisesRegex(display.ReviewRequired, 'publishers/test_action'):
            display.check_routes(
                stock | {'other_pub': stock['publisher']}, batch, proof, stock=False
            )

    def test_rejects_delivery_hook_or_priority_drift(self) -> None:
        stock = {
            'publisher': row(
                'Menu', script='FireAll CorrectMenu', options='1:test_action:Continue'
            )
        }
        batch = Batch(
            [],
            {
                'publisher': Witness(
                    'Menu', '', 'FireAll CorrectMenu', ['1:test_action']
                )
            },
            {},
            {},
        )
        proof = display.RouteProof(
            rows={},
            layer_scripts={},
            routes={},
            prefix_routes={},
            publishers={},
            buckets={},
            held={},
        )
        display.check_routes(stock, batch, proof, stock=True)
        for field, value in (
            ('script', 'FireAll OtherMenu'),
            ('options', '2:test_action:继续'),
        ):
            with self.subTest(field=field), self.assertRaises(display.ReviewRequired):
                display.check_routes(
                    {'publisher': stock['publisher'] | {field: value}},
                    batch,
                    proof,
                    stock=False,
                )

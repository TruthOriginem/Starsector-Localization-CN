"""Reject drift and unsafe uses before deterministic sampling."""

import unittest
from dataclasses import asdict, replace

from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.rc8_cutover import candidate_risk as risk


class RiskTest(unittest.TestCase):
    def setUp(self):
        self.site = v3_snapshot._Site(
            'a.jar#000001', 'A', 'm', '()V', 3, 'Title', '标题'
        )
        self.pos = ('X', 'y', '()V', 3)
        self.rival = (*self.pos[:3], 8)
        self.inverse = {('A', 'm', '()V'): self.pos[:3]}
        self.stock = {self.pos: ('Title', 'w')}
        self.translated = {self.pos: ('标题', 'w')}
        self.edge = dict(
            start=3,
            use=4,
            operand=1,
            merged=False,
            forward_to=None,
            consumer=next(iter(risk._DISPLAY)),
        )
        self.uses = dict(edges=[self.edge], flags=[])
        self.task = dict(
            source=asdict(self.site),
            target=asdict(self.site),
            disposition='ordinary',
            physical=dict(owner='X', method='y', descriptor='()V', ldc=3),
            hold=None,
            group=None,
            reviewedLiteral='标题',
            authorizeWrite=False,
            inherit=False,
            targetUses=self.uses,
            targetFlags=[],
            ledgerDraftDiffers=False,
        )
        self.source = dict(evidence=self.uses, flags=[], occurrences=1)

    def test_exact_position_and_remaining_competitors(self):
        stock = self.stock | {self.rival: ('Title', 'w')}
        tasks = {self.site.key: self.task}
        self.assertEqual(
            risk._inspect(tasks, 'a.jar', stock, self.translated, set()),
            {self.pos: [3, 8]},
        )
        for jar, raw, out in [
            ('b.jar', stock, self.translated),
            ('a.jar', self.translated, self.translated),
            ('a.jar', stock, self.stock),
            ('a.jar', stock, {self.rival: ('标题', 'w')}),
        ]:
            with self.assertRaises(ValueError):
                risk._inspect(tasks, jar, raw, out, set())
        self.assertEqual(
            risk._inspect(tasks, 'a.jar', stock, self.stock, {self.site.key}),
            {self.pos: [3, 8]},
        )
        other = replace(self.site, key='a.jar#000002')
        tasks[other.key] = self.task | dict(source=asdict(other), target=asdict(other))
        with self.assertRaisesRegex(ValueError, 'readback'):
            risk._inspect(tasks, 'a.jar', stock, self.translated, set())

    def test_no_promotion_or_rebinding(self):
        for patch in (
            dict(inherit=True),
            dict(authorizeWrite=True),
            dict(group={'members': []}),
            dict(hold='guard'),
            dict(target=asdict(replace(self.site, descriptor='(I)V'))),
            dict(target=asdict(replace(self.site, draft='变更'))),
        ):
            with self.assertRaisesRegex(ValueError, 'ordinary'):
                risk._inspect(
                    {self.site.key: self.task | patch},
                    'a.jar',
                    self.stock,
                    self.translated,
                    set(),
                )

    def test_wrong_branch_insertion_and_window_change(self):
        sealed = self.translated | {self.rival: ('同文另一分支', 'w')}
        restored = {self.site.key: self.site}
        correct = self.stock | {self.rival: sealed[self.rival]}
        risk._check_delta(sealed, correct, restored, self.inverse)
        for bad in [
            self.stock,
            correct | {self.pos: ('Title', 'new')},
            correct | {(*self.pos[:3], 9): ('Title', 'w')},
            self.translated | {self.rival: ('Title', 'w')},
        ]:
            with self.assertRaises(ValueError):
                risk._check_delta(sealed, bad, restored, self.inverse)

    def test_flags_and_escapes_never_sampled(self):
        def screen(task):
            return risk._screen(
                self.task | task, self.source, {'matches': 1}, [3], False
            )[1]

        self.assertEqual(screen({}), [])
        for flag in (
            'field_use',
            'array_store',
            'return',
            'unknown',
            'possible_control',
        ):
            self.assertIn(flag, screen(dict(targetFlags=[flag])))
        for patch in (
            dict(operand=2),
            dict(start=2),
            dict(merged=True),
            dict(forward_to=4),
            dict(consumer='java/lang/String#contains#(Ljava/lang/CharSequence;)Z'),
        ):
            self.assertTrue(
                screen(dict(targetUses=dict(flags=[], edges=[self.edge | patch])))
            )
        self.assertIn(
            'shared_operand',
            screen(dict(targetUses=self.uses | dict(sharedOperandWith=['x']))),
        )
        self.assertIn(
            'format', screen(dict(source=asdict(replace(self.site, draft='{%s}'))))
        )
        self.assertIn(
            'competition',
            risk._screen(self.task, self.source, {'matches': 1}, [3, 8], False)[1],
        )
        self.assertIn(
            'quarantine',
            risk._screen(self.task, self.source, {'matches': 1}, [3], True)[1],
        )

    def test_sample_spreads_uses_and_methods_reproducibly(self):
        entries = {
            f'k{i:02}': dict(
                usage='title' if i == 29 else 'paragraph',
                method=['A', str(i // 10), '()V'],
                risks=[],
            )
            for i in range(30)
        }
        entries['a'] = dict(risks=['control'])
        self.assertEqual(risk._sample(entries), ['k00', 'k29', 'k10'])
        self.assertEqual(
            risk._sample(dict(reversed(entries.items()))), risk._sample(entries)
        )
        self.assertEqual(risk._sample(dict(list(entries.items())[:9])), [])

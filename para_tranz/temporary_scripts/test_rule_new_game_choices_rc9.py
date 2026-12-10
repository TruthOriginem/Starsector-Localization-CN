import csv
import io
import unittest

from .rule_body_firebest_handoff_rc9 import Rows
from .rule_data_guards import rule_rows
from .rule_new_game_choices_rc9 import (
    EXT_SPACER,
    SPACER,
    TRIGGER,
    patch_layer,
    read_batch,
    validate,
)
from .rule_options_first_batch import ReviewRequired


def as_csv(rows: Rows) -> str:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(
        stream,
        fieldnames=[
            'id',
            'trigger',
            'conditions',
            'script',
            'text',
            'options',
            'notes',
        ],
        lineterminator='\r\n',
    )
    writer.writeheader()
    writer.writerows(rows.values())
    return stream.getvalue()


def fixture(*, rc9: bool, translated: bool = False) -> Rows:
    result: Rows = {}

    def add(
        rid: str, trigger: str, gates: str = '', script: str = '', options: str = ''
    ) -> None:
        result[rid] = dict(
            id=rid,
            trigger=trigger,
            conditions=gates,
            script=script,
            text='',
            options=options,
            notes='',
        )

    add('initNewGameChoices', 'InitNewGameChoices', script=f'FireAll {TRIGGER}')
    for choice in read_batch():
        cond = ['CheckSetting enableSpacerStart'] if choice.rule == SPACER else []
        if rc9:
            cond.append('!$extendedMode')
        add(
            choice.rule,
            TRIGGER,
            '\n'.join(cond),
            choice.script[int(translated)],
            choice.options[int(translated)],
        )
        add(
            f'{choice.action}Picked',
            'NewGameOptionSelected',
            f'$option == {choice.action}',
            'NGCAddShip someVariant',
        )
        if rc9 and choice.rule == SPACER:
            add(
                EXT_SPACER,
                TRIGGER,
                '$extendedMode',
                'SetTooltip ngcSpacer "RC9 new mode"',
                '5:ngcSpacer:Obligation',
            )
    return result


class NewGameChoicesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.original = fixture(rc9=True)
        self.old = fixture(rc9=False)
        self.donor = fixture(rc9=False, translated=True)
        self.approved = read_batch()

    def patch(
        self, current: Rows, receipts: set[str] | None = None
    ) -> tuple[str, set[str]]:
        return patch_layer(
            as_csv(self.original),
            as_csv(current),
            self.old,
            self.donor,
            self.approved,
            receipts or set(),
        )

    def test_rewrites_exactly_six_pairs_and_repeats_cleanly(self) -> None:
        overlay, written = self.patch(self.original)
        self.assertEqual(len(written), 12)
        self.assertEqual(
            rule_rows(overlay), rule_rows(as_csv(fixture(rc9=True, translated=True)))
        )
        repeat = patch_layer(
            as_csv(self.original), overlay, self.old, self.donor, self.approved, written
        )
        self.assertEqual(repeat, (overlay, set()))
        self.assertEqual(rule_rows(overlay)[EXT_SPACER], self.original[EXT_SPACER])

    def test_rejects_partial_approval_or_unrecorded_writes(self) -> None:
        current = fixture(rc9=True)
        choice = self.approved[0]
        current[choice.rule]['options'] = choice.options[1]
        with self.assertRaises(ReviewRequired):
            self.patch(current, {f'rules.csv#{choice.rule}$options'})
        with self.assertRaises(ReviewRequired):
            self.patch(fixture(rc9=True, translated=True))

    def test_rejects_option_priority_change(self) -> None:
        choice = self.approved[0]
        changed = choice._replace(
            options=(
                choice.options[0],
                '7:' + choice.options[1].split(':', maxsplit=1)[1],
            )
        )
        with self.assertRaises(ReviewRequired):
            validate(changed)

    def test_rejects_escape_or_tooltip_receiver_change(self) -> None:
        choice = self.approved[0]
        for changed in (
            choice.script[1].replace(r'\n', ''),
            choice.script[1].replace('ngcWolf', 'ngcSpacer'),
        ):
            with self.subTest(changed=changed), self.assertRaises(ReviewRequired):
                validate(choice._replace(script=(choice.script[0], changed)))

    def test_rejects_spacer_gate_or_additional_receiver(self) -> None:
        current = fixture(rc9=True)
        current[EXT_SPACER]['conditions'] = ''
        with self.assertRaises(ReviewRequired):
            self.patch(current)
        current = fixture(rc9=True)
        current['competing'] = {**current['ngcWolfPicked'], 'id': 'competing'}
        with self.assertRaises(ReviewRequired):
            self.patch(current)

    def test_rejects_new_tooltip_highlight_dependency(self) -> None:
        current = fixture(rc9=True)
        current['ngcWolfPicked']['script'] = 'SetTooltipHighlights ngcWolf "Wolf"'
        with self.assertRaises(ReviewRequired):
            self.patch(current)


if __name__ == '__main__':
    unittest.main()

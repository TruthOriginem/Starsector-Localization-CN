"""Regression tests for the fixed RC9 relationship body overlay."""

import csv
import io
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_context31 import read_context_manifest
from para_tranz.temporary_scripts.rule_options_first_batch import read_manifest
from para_tranz.temporary_scripts.rule_options_state import (
    read_proof,
    read_state_manifest,
)
from para_tranz.temporary_scripts.rule_relationship_body_batch import (
    BASE_COUNT,
    BASE_RULE_COUNTS,
    HOOK,
    LEAF,
    ROUTE_COLUMNS,
    WITNESSES,
    apply_relationship_bodies,
    merge_ledger,
    read_approvals,
    write_relationship_batch,
)

FIELDS = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')


def to_csv(rows: dict[str, dict[str, str]]) -> str:
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\r\n')
    writer.writerow(FIELDS)
    writer.writerow(['# fixture', '', '', '', '', '', 'untouched \udc92'])
    for row in rows.values():
        writer.writerow(row.get(key, '').replace('\n', '\r\n') for key in FIELDS)
    return stream.getvalue()


class RelationshipBodiesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.targets = read_approvals()
        self.proof = json.loads(WITNESSES.read_text(encoding='utf-8'))
        self.stock: dict[str, dict[str, str]] = {}
        for trigger, rows in self.proof.items():
            for row in rows:
                rid = row[0]
                self.stock[rid] = dict(
                    zip(ROUTE_COLUMNS, row, strict=True),
                    trigger=trigger,
                    text='' if rid == HOOK else 'not approved',
                )
        for a in self.targets:
            self.stock[a.rule_id]['text'] = a.source
        self.zh = self.stock | {
            a.rule_id: dict(self.stock[a.rule_id], text=a.translation)
            for a in self.targets
        }
        self.base = self.stock | {
            HOOK: dict(
                self.stock[HOOK],
                options='marketConsiderHostile:考虑军事行动\ndefaultLeave:离开',
            ),
            'relLevelCooperative': dict(
                self.stock['relLevelCooperative'], text='已写通用正文'
            ),
        }
        self.prior_options = [
            *read_manifest(),
            *read_context_manifest(),
            *read_state_manifest(proof=read_proof()),
        ]
        for a in self.prior_options:
            self.base[a.rule_id] = dict(
                id=a.rule_id, trigger='Trigger', options=a.translation
            )
        self.ledger = [
            ['csv', RULES, a.key, 'verified_write'] for a in self.prior_options
        ]
        for field, count in BASE_RULE_COUNTS.items():
            remaining = count - (len(self.prior_options) if field == 'options' else 0)
            self.ledger.extend(
                ['csv', RULES, f'rules.csv#fixture{i}${field}', 'verified_write']
                for i in range(remaining)
            )
        self.ledger.extend(
            ['csv', 'data/fixture.csv', f'fixture.csv#{i}$text', 'verified_write']
            for i in range(BASE_COUNT - len(self.ledger))
        )

    def test_merge_changes_only_74_text_cells_and_preserves_layer(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            baseline, original, localized, output = (
                root / name for name in ('base', 'old', 'zh', 'merged')
            )
            stock = root / 'stock' / 'rules.csv'
            base_rules = baseline / 'overlay' / RULES
            for path, rows in (
                (stock, self.stock),
                (original / RULES, self.stock),
                (localized / RULES, self.zh),
                (base_rules, self.base),
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(to_csv(rows).encode('utf-8', 'surrogateescape'))
            old_ledger = baseline / 'verified-mapped.json'
            old_ledger.write_text(json.dumps(self.ledger), encoding='utf-8')
            sentinel = baseline / 'overlay' / 'retain.bin'
            sentinel.write_bytes(b'preserve\r\n\x80')
            before = base_rules.read_bytes()
            self.assertEqual(
                write_relationship_batch(
                    baseline, stock, output, original=original, localized=localized
                ),
                (74, 13_234),
            )
            expected = self.base | {
                a.rule_id: dict(self.base[a.rule_id], text=a.translation)
                for a in self.targets
            }
            raw = (output / 'overlay' / RULES).read_bytes()
            self.assertNotIn(b'\n', raw.replace(b'\r\n', b''))
            self.assertIn(b'# fixture,,,,,,untouched \x92\r\n', raw)
            actual_csv = io.StringIO(raw.decode('utf-8', 'surrogateescape'), newline='')
            expected_csv = io.StringIO(to_csv(expected), newline='')
            self.assertEqual(
                list(csv.reader(actual_csv)), list(csv.reader(expected_csv))
            )
            self.assertEqual(
                (output / 'overlay' / sentinel.name).read_bytes(), sentinel.read_bytes()
            )
            self.assertEqual(base_rules.read_bytes(), before)
            additions = [['csv', RULES, a.key, 'verified_write'] for a in self.targets]
            for name, expected_rows in (
                ('result.json', additions),
                ('verified-mapped.json', self.ledger + additions),
            ):
                self.assertEqual(
                    json.loads((output / name).read_text(encoding='utf-8')),
                    expected_rows,
                )

    def test_reject_drift_in_stock_bucket_base_leaf_and_interceptor(self) -> None:
        leaf = self.proof[LEAF][0][0]
        route_cases = (
            ({k: v for k, v in self.stock.items() if k != leaf}, self.base, 'RC9 原版'),
            (
                self.stock,
                self.base | {leaf: dict(self.base[leaf], script='Highlight Example')},
                LEAF,
            ),
            (
                self.stock,
                self.base
                | {
                    HOOK: dict(
                        self.base[HOOK],
                        conditions=self.base[HOOK]['conditions'].replace(
                            'PopulateOptions', LEAF
                        ),
                    )
                },
                '拦截器',
            ),
        )
        for stock, base, reason in route_cases:
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ReviewRequired, reason),
            ):
                apply_relationship_bodies(
                    to_csv(base),
                    to_csv(stock),
                    to_csv(self.stock),
                    to_csv(self.zh),
                    self.targets,
                    self.proof,
                )

    def test_reject_token_loss_even_if_old_translation_matches_manifest(self) -> None:
        target = next(a for a in self.targets if '$faction' in a.translation)
        bad = replace(target, translation=target.translation.replace('$faction', ''))
        zh = self.zh | {bad.rule_id: dict(self.zh[bad.rule_id], text=bad.translation)}
        approvals = [bad if a == target else a for a in self.targets]
        with self.assertRaisesRegex(ReviewRequired, '变量及标记'):
            apply_relationship_bodies(
                to_csv(self.base),
                to_csv(self.stock),
                to_csv(self.stock),
                to_csv(zh),
                approvals,
                self.proof,
            )

    def test_reject_ledger_collision_or_lost_prior_options(self) -> None:
        target = self.targets[0]
        corrupt = self.ledger.copy()
        row = next(
            i
            for i, entry in enumerate(corrupt)
            if entry[2].endswith('fixture0$text') and entry[1] == RULES
        )
        corrupt[row] = ['csv', RULES, target.key, 'verified_write']
        with self.assertRaisesRegex(ReviewRequired, '交叠'):
            merge_ledger(corrupt, self.targets, rule_rows(to_csv(self.base)))
        prior = self.prior_options[-1]
        base = self.base | {
            prior.rule_id: dict(self.base[prior.rule_id], options=prior.source)
        }
        with self.assertRaisesRegex(ReviewRequired, '选项层'):
            merge_ledger(self.ledger, self.targets, rule_rows(to_csv(base)))


if __name__ == '__main__':
    unittest.main()

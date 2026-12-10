"""State sidecar fixture: pin route controls, never write context or hold rows."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_context31 import read_context_manifest
from para_tranz.temporary_scripts.rule_options_first_batch import COLUMNS
from para_tranz.temporary_scripts.rule_options_state import (
    read_proof,
    read_state_manifest,
    verify_state_routes,
    write_state_batch,
)

HELD = ('BFFIapRaidOutro7', 'ZGRpreFirstVisitGreeting')


def make_csv(rows: dict[str, dict[str, str]]) -> str:
    s = io.StringIO(newline='')
    writer = csv.writer(s, lineterminator='\r\n')
    writer.writerow(
        ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    )
    writer.writerow(['# comment \udc93', '', '', '', '', '', ''])
    for rid, row in rows.items():
        writer.writerow(
            [
                rid,
                *(row[k] for k in ('trigger', 'conditions', 'script')),
                '正文\r\n接续',
                row['options'],
                '',
            ]
        )
    return s.getvalue()


class RuleOptionsStateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.proof = read_proof()
        self.approvals = read_state_manifest(proof=self.proof)
        self.context = read_context_manifest()
        self.rows = {
            rid: dict(
                trigger=w.trigger,
                conditions=w.conditions,
                script=w.script,
                options='\r\n'.join(f'{p}:Label' for p in w.selectors),
            )
            for rid, w in self.proof.witnesses.items()
        }
        self.rows['sal_optionLeave']['options'] = '100:defaultLeave:$salvageLeaveText'
        for action, targets in self.proof.direct.items():
            for rid in targets:
                self.rows.setdefault(
                    rid,
                    dict(
                        trigger='DialogOptionSelected',
                        conditions=f'$option == {action}',
                        script='',
                        options='',
                    ),
                )
        for a in (*self.approvals, *self.context):
            self.rows.setdefault(
                a.rule_id, dict(trigger='Other', conditions='', script='kept')
            )
            self.rows[a.rule_id]['options'] = a.source.replace('\n', '\r\n')
        for rid in HELD:
            self.rows[rid] = dict(
                trigger='Other',
                conditions='',
                script='kept',
                options='hold:Do not edit',
            )
        self.base = {k: dict(v) for k, v in self.rows.items()}
        for a in self.context:
            self.base[a.rule_id]['options'] = a.translation.replace('\n', '\r\n')
        tooltip = self.proof.witnesses['GHCheckCanDeploy'].localized_script
        assert tooltip is not None
        self.base['GHCheckCanDeploy']['script'] = tooltip

    def test_exact_scope_and_preserved_selectors(self) -> None:
        self.assertEqual(len(self.approvals), 7)
        self.assertEqual(sum(len(a.source.splitlines()) for a in self.approvals), 17)
        keys = {a.rule_id for a in self.approvals}
        self.assertTrue(keys.isdisjoint(HELD))
        self.assertTrue(keys.isdisjoint(a.rule_id for a in self.context))
        greeting = next(
            a for a in self.approvals if a.rule_id == 'defaultJaspisGreeting'
        )
        self.assertTrue(greeting.translation.startswith('0:cutCommLinkPolite:'))

    def test_exact_multiline_write_and_idempotent_repeat(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline, stock = root / 'base.csv', root / 'stock.csv'
            original = make_csv(self.base).encode('utf-8', 'surrogateescape')
            baseline.write_bytes(original)
            stock.write_bytes(make_csv(self.rows).encode('utf-8', 'surrogateescape'))
            out = root / 'result'
            self.assertEqual(write_state_batch(baseline, stock, out), (7, 0))
            expected = {k: dict(v) for k, v in self.base.items()}
            for approval in self.approvals:
                expected[approval.rule_id]['options'] = approval.translation.replace(
                    '\n', '\r\n'
                )
            result = (out / 'overlay' / RULES).read_bytes()
            self.assertEqual(
                result, make_csv(expected).encode('utf-8', 'surrogateescape')
            )
            self.assertEqual(baseline.read_bytes(), original)
            self.assertEqual(write_state_batch(out, stock, root / 'again'), (0, 7))
            self.assertEqual((root / 'again' / 'overlay' / RULES).read_bytes(), result)

    def test_31_context_entries_are_a_prerequisite(self) -> None:
        pending = self.context[-1]
        self.base[pending.rule_id]['options'] = pending.source
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline, stock = root / 'base.csv', root / 'stock.csv'
            baseline.write_bytes(make_csv(self.base).encode('utf-8', 'surrogateescape'))
            stock.write_bytes(make_csv(self.rows).encode('utf-8', 'surrogateescape'))
            with self.assertRaisesRegex(ReviewRequired, '先回放完整的 31 条'):
                write_state_batch(baseline, stock, root / 'blocked')
            self.assertFalse((root / 'blocked').exists())

    def test_reject_fixed_state_or_tail_drift_even_on_both_inputs(self) -> None:
        for rid, col, bad in (
            ('GHCheckCanDeploy', 'conditions', 'GateHaulerCMD canDeploy'),
            ('GHCheckCanDeploy', 'script', 'SetEnabled gh_deployGate true'),
            (
                'gh_deployGateSel',
                'options',
                'wrong_confirm:Deploy\r\ndefaultLeave:Leave',
            ),
            ('gh_deployConfirmSel', 'script', 'GateHaulerCMD noDeploy'),
            (
                'anhDiktatPatrolBluffEnd',
                'script',
                '$global.anh_diktatPatrolBluffed = false',
            ),
            ('sal_optionLeave', 'options', '100:defaultLeave:$differentText'),
        ):
            both = (
                {k: dict(v) for k, v in self.rows.items()},
                {k: dict(v) for k, v in self.base.items()},
            )
            for rows in both:
                rows[rid][col] = bad
            with (
                self.subTest(rule=rid, column=col),
                self.assertRaisesRegex(ReviewRequired, rid),
            ):
                verify_state_routes(make_csv(both[0]), make_csv(both[1]), self.proof)

    def test_reject_extra_direct_route_and_changed_unpinned_route(self) -> None:
        self.base['newOverride'] = dict(
            trigger='DialogOptionSelected',
            conditions='$option == salExplore score:1',
            script='',
            options='',
        )
        with self.assertRaisesRegex(ReviewRequired, 'salExplore.*直接后继'):
            verify_state_routes(make_csv(self.rows), make_csv(self.base), self.proof)
        del self.base['newOverride']
        self.base['salOHOGstart']['script'] = '$newState = true'
        with self.assertRaisesRegex(ReviewRequired, 'salOHOGstart.*控制字段'):
            verify_state_routes(make_csv(self.rows), make_csv(self.base), self.proof)

    def test_manifest_rejects_priority_change_in_both_columns_or_missing_mark(
        self,
    ) -> None:
        for rid, string_from, string_to, both, reason in (
            ('defaultJaspisGreeting', '0:', '1:', True, '优先级'),
            ('anhDiktatPatrolGreeting', ' (拖延时间)', '', False, '标记'),
        ):
            with self.subTest(rule=rid), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'wrong.tsv'
                with path.open('w', encoding='utf-8', newline='') as f:
                    w = csv.writer(f, delimiter='\t')
                    w.writerow(COLUMNS)
                    for a in self.approvals:
                        src, dst = a.source, a.translation
                        if a.rule_id == rid:
                            if both:
                                src = src.replace(string_from, string_to)
                            dst = dst.replace(string_from, string_to)
                        w.writerow((a.key, json.dumps(src), json.dumps(dst)))
                with self.assertRaisesRegex(ReviewRequired, reason):
                    read_state_manifest(path, proof=self.proof)

    def test_witness_rows_preserve_dynamic_label_and_allow_localized_tooltip(
        self,
    ) -> None:
        base = make_csv(self.base)
        verify_state_routes(make_csv(self.rows), base, self.proof)
        self.assertEqual(
            rule_rows(base)['sal_optionLeave']['options'],
            '100:defaultLeave:$salvageLeaveText',
        )
        self.assertIn(
            '星系内需要有稳定点', rule_rows(base)['GHCheckCanDeploy']['script']
        )


if __name__ == '__main__':
    unittest.main()

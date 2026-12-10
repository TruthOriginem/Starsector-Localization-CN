import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import read_option_manifest
from para_tranz.temporary_scripts.rule_options_pitch_gargoyle import (
    BASE_RULES,
    BASE_SIZE,
    CAVIN_JANGALA_MANIFEST,
    MANIFEST,
    MOVED,
    PitchGargoyleBatch,
    read_batch,
    replay,
    verify_routes,
)
from para_tranz.temporary_scripts.rule_options_same_source import files_in
from para_tranz.temporary_scripts.rule_options_transaction import (
    read_freighter_approval,
)

FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
OTHER = 'data/untouched.csv'


def fixture(plan: PitchGargoyleBatch, *, stock: bool) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict.fromkeys(FIELDS, '')
        | {
            'id': rid,
            'trigger': w.trigger,
            'conditions': w.conditions,
            'script': w.script,
            'options': '\n'.join(f'{sel}:Existing label' for sel in w.selectors),
            'text': '新版原文' if stock else '已有正文译文',
            'notes': 'keep',
        }
        for rid, w in plan.batch.controls.items()
    }
    for rid, cell in (plan.stock_nonmerc if stock else plan.layer_nonmerc).items():
        rows[rid]['options'] = cell
    for rid, cell in plan.batch.held.items():
        rows[rid] = dict.fromkeys(FIELDS, '') | {'id': rid, 'options': cell}
    prev = [read_freighter_approval(), *read_option_manifest(CAVIN_JANGALA_MANIFEST)]
    for a in prev:
        rows[a.rule_id] = dict.fromkeys(FIELDS, '') | {
            'id': a.rule_id,
            'options': a.source if stock else a.translation,
        }
    for a in plan.batch.approvals:
        rows[a.rule_id]['options'] = a.source
    return rows


def encode(rows: dict[str, dict[str, str]]) -> bytes:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\r\n')
    writer.writeheader()
    writer.writerow({'id': '# preserve', 'notes': 'embedded: comment, not a rule'})
    writer.writerows(rows.values())
    return stream.getvalue().encode('utf-8')


def receipt(key: str) -> list[str]:
    return ['csv', RULES, key, 'verified_write']


def fake_ledger() -> list[list[str]]:
    ledger = [
        receipt(a.key)
        for a in [
            read_freighter_approval(),
            *read_option_manifest(CAVIN_JANGALA_MANIFEST),
        ]
    ]
    for field, count in BASE_RULES.items():
        for i in range(count - (len(ledger) if field == 'options' else 0)):
            ledger.append(receipt(f'rules.csv#synthetic{i}${field}'))
    return ledger + [
        ['csv', OTHER, f'synthetic{i}', 'verified_write']
        for i in range(BASE_SIZE - len(ledger))
    ]


class PitchGargoyleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = read_batch()

    def test_exact_overlay_delta_and_replay(self) -> None:
        with TemporaryDirectory() as sandbox:
            root = Path(sandbox)
            rows = fixture(self.plan, stock=False)
            ledger = fake_ledger()
            stock, base = self.prepare(root, rows, ledger)
            first, second = root / 'first', root / 'second'
            self.assertEqual(replay(base, stock, first), (5, 0, 13_565))
            self.assertEqual(replay(first, stock, second), (0, 5, 13_565))
            for a in self.plan.batch.approvals:
                rows[a.rule_id]['options'] = a.translation
            self.assertEqual((first / 'overlay' / RULES).read_bytes(), encode(rows))
            expected = [receipt(a.key) for a in self.plan.batch.approvals]
            self.assertEqual(self.read_json(first, 'result.json'), expected)
            self.assertEqual(
                self.read_json(first, 'verified-mapped.json'), ledger + expected
            )
            self.assertEqual(
                self.read_json(second, 'verified-mapped.json'), ledger + expected
            )
            self.assertEqual(self.read_json(second, 'result.json'), [])
            self.assertEqual(files_in(first / 'overlay'), {RULES, OTHER})
            self.assertEqual(files_in(second / 'overlay'), {RULES, OTHER})
            for path in (RULES, OTHER):
                self.assertEqual(
                    (first / 'overlay' / path).read_bytes(),
                    (second / 'overlay' / path).read_bytes(),
                )
            self.assertEqual((first / 'overlay' / OTHER).read_bytes(), b'untouched\xff')

    def test_routes_and_out_of_scope_labels_fail_closed(self) -> None:
        for rid, field, value, message in (
            (
                'ZGRstartPitch10mercsAnother',
                'conditions',
                '$option == zgr_makePitch10',
                '条件',
            ),
            ('ZGRstartPitch11', 'script', 'FireBest WrongBucket', '脚本'),
            (
                'ZGRstartPitch10another',
                'options',
                'zgr_makePitch11:不同台词',
                '普通远征',
            ),
            (
                'GAKAarroyoGetHackHardware',
                'options',
                '11:gaKA_arroyoExpenses:wrong',
                '优先级',
            ),
            (
                'GAKAarroyoInstallHack',
                'conditions',
                '$gaKA_stage == GET_HACK_HARDWARE',
                '条件',
            ),
            ('GAKAarroyoGargoyleExpensesSel', 'script', 'AddCredits 10000', '脚本'),
            ('convEndNoText', 'script', 'EndConversation', '脚本'),
            (
                'ArroyoAskAboutZGR4found',
                'options',
                'arroyo_askAboutZGR5a:不同台词',
                '暂挂',
            ),
            ('lptOfferTextBarRich', 'options', 'contact_acceptBar:接受', '暂挂'),
        ):
            with self.subTest(rid=rid, field=field):
                rows = fixture(self.plan, stock=False)
                rows[rid][field] = value
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_routes(rows, self.plan, stock=False)

    def test_old_publisher_extra_publisher_and_reordered_dispatch_fail_closed(
        self,
    ) -> None:
        rows = fixture(self.plan, stock=False)
        publisher = rows['GAKAarroyoInstallHack']
        for rid, error in ((next(iter(MOVED)), '旧发布'), ('extra', '阶段发布者')):
            with self.subTest(rid=rid), self.assertRaisesRegex(ReviewRequired, error):
                verify_routes(
                    rows | {rid: publisher | {'id': rid}}, self.plan, stock=False
                )
        rid = 'ZGRstartPitch10another'
        rows[rid] = rows.pop(rid)
        with self.assertRaisesRegex(ReviewRequired, '派发候选或顺序'):
            verify_routes(rows, self.plan, stock=False)

    def test_wrong_base_old_receipts_and_partial_application_fail_before_output(
        self,
    ) -> None:
        previous = read_option_manifest(CAVIN_JANGALA_MANIFEST)
        a = self.plan.batch.approvals[0]
        for case, message in (
            ('old_base', 'Cavin/Jangala'),
            ('one_receipt_missing', 'Cavin/Jangala'),
            ('one_value_missing', 'Cavin/Jangala'),
            ('old_receipt', '旧锚'),
            ('partial', '部分写入'),
            ('narrower_ledger', '台账不完整'),
        ):
            with self.subTest(case=case), TemporaryDirectory() as sandbox:
                root = Path(sandbox)
                rows = fixture(self.plan, stock=False)
                ledger = fake_ledger()
                if case == 'old_base':
                    for item in previous:
                        ledger.remove(receipt(item.key))
                        rows[item.rule_id]['options'] = item.source
                elif case == 'one_receipt_missing':
                    ledger.remove(receipt(previous[1].key))
                elif case == 'one_value_missing':
                    rows[previous[1].rule_id]['options'] = previous[1].source
                elif case == 'old_receipt':
                    ledger.append(receipt(f'rules.csv#{next(iter(MOVED))}$options'))
                elif case == 'partial':
                    rows[a.rule_id]['options'] = a.translation
                    ledger.append(receipt(a.key))
                else:
                    ledger.pop()
                stock, base = self.prepare(root, rows, ledger)
                output = root / 'output'
                with self.assertRaisesRegex(ReviewRequired, message):
                    replay(base, stock, output)
                self.assertFalse(output.exists())

    def test_manifest_rejects_action_or_priority_changes(self) -> None:
        raw = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as sandbox:
            path = Path(sandbox) / 'modified.tsv'
            path.write_text(
                raw.replace('10:gaKA_arroyoExpenses', '11:gaKA_arroyoExpenses'),
                encoding='utf-8',
            )
            with self.assertRaisesRegex(ReviewRequired, '优先级'):
                read_batch(manifest=path)

    def prepare(
        self, root: Path, rows: dict[str, dict[str, str]], ledger: list[list[str]]
    ) -> tuple[Path, Path]:
        stock = root / 'stock' / 'rules.csv'
        stock.parent.mkdir()
        stock.write_bytes(encode(fixture(self.plan, stock=True)))
        base = root / 'base'
        rules_file = base / 'overlay' / RULES
        rules_file.parent.mkdir(parents=True)
        rules_file.write_bytes(encode(rows))
        (base / 'overlay' / OTHER).write_bytes(b'untouched\xff')
        (base / 'verified-mapped.json').write_text(json.dumps(ledger), encoding='utf-8')
        return stock, base

    @staticmethod
    def read_json(root: Path, name: str) -> object:
        return json.loads((root / name).read_text(encoding='utf-8'))

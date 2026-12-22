import unittest

from para_tranz.temporary_scripts import rule_body_ome_rc9 as ome_body
from para_tranz.temporary_scripts import rule_nonbody_ome_rc9 as ome_nonbody
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import rule_key
from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired


def _synthetic_tables() -> tuple[
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
    ome_body.Witness,
    ome_body.ManifestData,
]:
    witness = ome_body.read_witness()
    manifest = ome_body.read_manifest(witness=witness)
    stock = {
        rid: {**row, 'text': manifest.old_texts.get(rid, ''), 'notes': ''}
        for rid, row in manifest.routes.items()
    }
    for item in ome_nonbody.read_manifest():
        stock[item.rule_id][item.field] = item.rc9_stock
    for hold in ome_nonbody.read_holds():
        stock[hold.rule_id][hold.field] = hold.rc9_stock
    stock |= witness['external_refs']
    stock['gaATGkantasDenHostileOverride1'] = {
        'id': 'gaATGkantasDenHostileOverride1',
        'trigger': 'FireAllIntercept',
        'conditions': '',
        'script': '',
        'text': '',
        'options': '',
        'notes': '',
    }
    for trigger, count in ome_body.BUCKETS.items():
        present = sum(1 for r in stock.values() if r['trigger'] == trigger)
        for idx in range(count - present):
            sid = f'stub_{trigger}_{idx}'
            stock[sid] = {
                'id': sid,
                'trigger': trigger,
                'conditions': '',
                'script': '',
                'text': '',
                'options': '',
                'notes': '',
            }
    for idx in range(10627 - len(stock)):
        sid = f'stub_other_{idx}'
        stock[sid] = {
            'id': sid,
            'trigger': 'OtherTrigger',
            'conditions': '',
            'script': '',
            'text': '',
            'options': '',
            'notes': '',
        }
    base = {k: dict(v) for k, v in stock.items()}
    for rid, pre in witness['preexisting_ome_writes'].items():
        for field, val in pre.items():
            base[rid][field] = val
    for approval in manifest.approvals:
        base[approval.rule_id]['text'] = approval.translation
    return stock, base, witness, manifest


class OmeNonBodyTest(unittest.TestCase):
    def test_partition_covers_6_approved_and_2_holds(self) -> None:
        approvals = ome_nonbody.read_manifest()
        holds = ome_nonbody.read_holds()
        self.assertEqual(len(approvals), 6)
        self.assertEqual(len(holds), 2)
        self.assertEqual(
            {a.key for a in approvals} | {h.key for h in holds},
            ome_nonbody.TARGET_8_KEYS,
        )
        self.assertEqual(
            {h.key for h in holds},
            {
                'rules.csv#ome_askSkillsSelNoSkillAdmin$script',
                'rules.csv#ome_askHireSelMerc$script',
            },
        )

    def test_display_script_guard_rejects_control_or_indent_drift(self) -> None:
        approvals = {a.rule_id: a for a in ome_nonbody.read_manifest()}
        for item in approvals.values():
            if item.field == 'script':
                ome_nonbody.verify_display_script_migration(
                    item.rule_id, item.rc9_stock, item.candidate
                )

        # Mutate CallEvent printActive in ome_askHireSel
        bad_call = approvals['ome_askHireSel'].candidate.replace(
            'CallEvent $ome_eventRef printActive',
            'CallEvent $ome_eventRef printSkills',
        )
        with self.assertRaisesRegex(ReviewRequired, 'unapproved command line'):
            ome_nonbody.verify_display_script_migration(
                'ome_askHireSel', approvals['ome_askHireSel'].rc9_stock, bad_call
            )

        # Mutate SetStoryOption point cost in ome_hireOptionsNormalMerc
        bad_story = approvals['ome_hireOptionsNormalMerc'].candidate.replace(
            ' 1 hireMerc ', ' 2 hireMerc '
        )
        with self.assertRaisesRegex(ReviewRequired, 'SetStoryOption'):
            ome_nonbody.verify_display_script_migration(
                'ome_hireOptionsNormalMerc',
                approvals['ome_hireOptionsNormalMerc'].rc9_stock,
                bad_story,
            )

        # Mutate indentation on held ome_askHireSelMerc
        holds = {h.rule_id: h for h in ome_nonbody.read_holds()}
        bad_indent = holds['ome_askHireSelMerc'].rc8_zh
        with self.assertRaisesRegex(ValueError, 'display markup/var error|indentation'):
            ome_nonbody.verify_display_script_migration(
                'ome_askHireSelMerc', holds['ome_askHireSelMerc'].rc9_stock, bad_indent
            )

    def test_guard_accepts_batch1_bodies_and_rejects_other_control_drift(self) -> None:
        stock, base, witness, body_manifest = _synthetic_tables()
        approvals = ome_nonbody.read_manifest()
        holds = ome_nonbody.read_holds()
        rc8 = {k: dict(v) for k, v in stock.items()}
        donor = {k: dict(v) for k, v in stock.items()}
        for hold in holds:
            rc8[hold.rule_id][hold.field] = hold.rc8_orig
            donor[hold.rule_id][hold.field] = hold.rc8_zh
        for item in approvals:
            if item.rule_id == 'ome_askHireSel':
                d_lines = item.candidate.split('\n')
                donor[item.rule_id][item.field] = '\n'.join(
                    [d_lines[0], *d_lines[1:3], d_lines[4], *d_lines[5:]]
                )
            else:
                donor[item.rule_id][item.field] = item.candidate

        receipts: set[tuple[str, str, str]] = set()
        for rid, pre in witness['preexisting_ome_writes'].items():
            for field in pre:
                receipts.add(rule_key(rid, field))
        for body_app in body_manifest.approvals:
            receipts.add(rule_key(body_app.rule_id, 'text'))
        prior_rule_keys = {k for _, _, k in receipts}

        buckets = ome_nonbody.guard_baseline(
            stock,
            base,
            rc8,
            donor,
            prior_rule_keys,
            receipts,
            approvals,
            holds,
            witness,
            body_manifest,
        )
        self.assertEqual({k: len(v) for k, v in buckets.items()}, ome_body.BUCKETS)

        # Reject missing Batch 1 receipt
        with self.assertRaisesRegex(ValueError, '规则字段与回执不符|缺少'):
            ome_nonbody.guard_baseline(
                stock,
                base,
                rc8,
                donor,
                prior_rule_keys - {'rules.csv#ome_greeting$text'},
                receipts - {rule_key('ome_greeting', 'text')},
                approvals,
                holds,
                witness,
                body_manifest,
            )

        # Reject unapproved control change on a Batch 1 body rule
        bad_cond = {k: dict(v) for k, v in base.items()}
        bad_cond['ome_greeting']['conditions'] = '$ome_hireable score:99'
        with self.assertRaisesRegex(
            ValueError, '条件或选项结构漂移|控制或元数据字段漂移'
        ):
            ome_nonbody.guard_baseline(
                stock,
                bad_cond,
                rc8,
                donor,
                prior_rule_keys,
                receipts,
                approvals,
                holds,
                witness,
                body_manifest,
            )

        # Reject unreceipted display change on an unrelated rule
        bad_stub = {k: dict(v) for k, v in base.items()}
        bad_stub['stub_DialogOptionSelected_0']['text'] = '漂移文本'
        with self.assertRaisesRegex(ValueError, '规则字段与回执不符|缺回执'):
            ome_nonbody.guard_baseline(
                stock,
                bad_stub,
                rc8,
                donor,
                prior_rule_keys,
                receipts,
                approvals,
                holds,
                witness,
                body_manifest,
            )

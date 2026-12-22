"""Replay the 13 approved RC9 historian bodies, never their predicates or timer."""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import TypedDict

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import write_layer
from .rule_body_firebest_handoff_rc9 import ROOT
from .rule_body_greetings_rc9 import require
from .rule_data_guards import BODY_COMMAND_FAMILIES, VARIABLE, check_rule_text
from .rule_options_first_batch import RULES, Approval, read_rules_file, rule_rows

MANIFEST = Path(__file__).with_suffix('.json')
TRIGGER = 'HistorianBackstoryBlurb'
IDS = {
    TRIGGER + n
    for n in (
        '05',
        '13',
        '14',
        '16',
        '21',
        '26',
        '27',
        '03',
        '07',
        '12',
        '18',
        '19',
        '22',
    )
}
FIELDS = ('conditions', 'script', 'options')
FLAGS19 = ('!$global.sd7s_decryptedAndradaFiles', '!$global.sd7s_missionCompleted')
Rows = dict[str, dict[str, str]]


class Entry(TypedDict):
    id: str
    stock: str
    donor: str
    spans: list[tuple[str, str]]
    variables: dict[str, int]


class Manifest(TypedDict):
    bucket: dict[str, list[str]]
    entries: list[Entry]


def read_manifest() -> Manifest:
    return json.loads(MANIFEST.read_text(encoding='utf-8'))


def make_approval(entry: Entry) -> Approval:
    rid, english, donor = entry['id'], entry['stock'], entry['donor']
    body = donor
    for before, after in entry['spans']:
        require(
            bool(before) and body.count(before) == 1, f'{rid}: donor span not unique'
        )
        body = body.replace(before, after, 1)
    require(
        Counter(VARIABLE.findall(body))
        == Counter(VARIABLE.findall(donor)) + Counter(entry['variables']),
        f'{rid}: unapproved pronoun delta',
    )
    require(not check_rule_text(english, body), f'{rid}: invalid text markup/variables')
    require(
        '\nOR\n' not in english
        and '\nOR\n' not in body
        and english.count('\n\n') == body.count('\n\n'),
        f'{rid}: unexpected text alternatives or paragraph boundaries',
    )
    return Approval(rule_key(rid, 'text')[2], rid, english, body)


def validate(
    manifest: Manifest, stock: Rows, layer: Rows, old: Rows, localized: Rows
) -> list[Approval]:
    frozen = list(manifest['bucket'].items())
    entries = manifest['entries']
    require(len(frozen) == 29, 'expected complete 29-rule historian bucket')
    require(
        len(entries) == len(IDS) and {entry['id'] for entry in entries} == IDS,
        'historian approval IDs differ',
    )
    for name, rows in (('RC9 stock', stock), ('baseline', layer)):
        actual = [
            (rid, [row[field] for field in FIELDS])
            for rid, row in rows.items()
            if row['trigger'] == TRIGGER
        ]
        require(actual == frozen, f'{name}: complete historian bucket or order differs')
    approvals = []
    for entry in entries:
        rid = entry['id']
        n = rid[-2:]
        unseen = f'!WasHistorianBlurbShown historyBlurb{n}'
        gates = '\n'.join((unseen, *FLAGS19)) if n == '19' else unseen
        timer = f'SetHistorianBlurbShownAfterDelay historyBlurb{n}'
        require(
            bool(BODY_COMMAND_FAMILIES['historian'].fullmatch(timer)), f'{rid}: timer'
        )
        english, donor = entry['stock'], entry['donor']
        prior_text = english
        if n == '07':
            spelling = 'their quotidian moral framing'
            require(
                english.count(spelling) == 1 and '道德框架' in donor, f'{rid}: spelling'
            )
            prior_text = english.replace(spelling, 'their quotidian morale framing', 1)
        for name, rows, cond, body in (
            ('RC9 stock', stock, gates, english),
            ('baseline', layer, gates, english),
            ('RC8 stock', old, unseen, prior_text),
            ('RC8 donor', localized, unseen, donor),
        ):
            row = rows.get(rid)
            require(
                row is not None
                and [row[f] for f in ('trigger', *FIELDS, 'text')]
                == [TRIGGER, cond, timer, '', body],
                f'{rid}: {name} route, text or option drift',
            )
        approvals.append(make_approval(entry))
    return approvals


def replay(
    baseline: Path, stock: Path, output: Path, structured_jars: Path
) -> tuple[int, int]:
    manifest = read_manifest()
    original = rule_rows(read_rules_file(stock))
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    approvals = validate(manifest, original, original, old, donor)

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        stock_rows, baseline_rows = map(rule_rows, (raw_stock, raw_base))
        require(
            validate(manifest, stock_rows, baseline_rows, old, donor) == approvals,
            'historian source changed while preparing the replay',
        )
        verify_rule_receipts(
            stock_rows, baseline_rows, {('csv', RULES, key) for key in keys}
        )
        return {
            # Matches the existing offline VerifyHistorianBucket contract.
            'native.json': {
                'bucket_ids': list(manifest['bucket']),
                'entries': [
                    {'id': a.rule_id, 'stock': a.source, 'translation': a.translation}
                    for a in approvals
                ],
            },
        }

    return write_layer(
        baseline, stock, output, approvals, guard, structured_jars=structured_jars
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output', 'structured-jars'):
        parser.add_argument('--' + name, type=Path, required=True)
    count, total = replay(**vars(parser.parse_args()))
    print(f'PASS {total - count:,} + {count} = {total:,}; 673 unchanged data files')

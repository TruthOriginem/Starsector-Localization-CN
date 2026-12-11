"""Replay two exact RC8 Arroyo/ZGR old bodies at three RC9 display destinations."""

import csv
import json
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import TypedDict

from . import rule_options_pitch_gargoyle as pitch
from .rule_body_academy import FALLBACKS, LOAN, full_bucket, read_witness
from .rule_body_display_overlay_rc9 import run_cli, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, scan_bindings
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    check_options,
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from .rule_options_first_batch import RULES, Approval, read_rules_file

MANIFEST = Path(__file__).with_suffix('.tsv')
ROUTES = Path(__file__).with_name('rule_body_arroyo_zgr_routes_rc9.json')
PAIRS = Path(__file__).with_name('rule_zgr_pairs_rc9.json')
LPT = 'lptOfferTextBarRich'
LPT_SOURCE = 'contact_acceptBar:Accept\ncontact_declineBarNoContinue:Decline'
LPT_TRANSLATION = 'contact_acceptBar:接受\ncontact_declineBarNoContinue:拒绝'
PICK = 'DialogOptionSelected'
BUCKETS = {
    'ArroyoAskAboutZGR1opts': 5,
    'ArroyoAskAboutZGR2opts': 4,
    'ZGRstartPitch8opts': 9,
    'FireAllIntercept': 1,
}
GATES = {
    'arroyo_askAboutZGR',
    'arroyo_askAboutZGRoptAresp',
    'arroyo_askAboutZGRoptEresp',
    'arroyo_askAboutZGR2',
    'arroyo_askAboutZGR3a',
    'arroyo_askAboutZGR3b',
    'arroyo_askAboutZGR3c',
    'arroyo_askAboutZGR3d',
    'arroyo_askAboutZGR4',
    'zgr_makePitch7',
    'zgr_makePitch8',
    'zgr_makePitch9a',
    'zgr_makePitch9b',
    'zgr_makePitch10',
}
RELOCATED = {
    'ArroyoAskAboutZGR4': ('ArroyoAskAboutZGR4found', 'ArroyoAskAboutZGR4noOMKI'),
    'ZGRstartPitch10z': ('ZGRstartPitch10mercs',),
}
TARGETS = {rid for group in RELOCATED.values() for rid in group}
WATCH = {'GS_ZGR_MERC_cont1Sel', 'ZGRfirstVisitIntro6'}
NORMAL = 'ZGRstartPitch10'
ASK = '$player.askedArroyoAboutZGR = true'
HAS = '$global.foundOneslaught'
HINT = '$global.gaDHO_zgrHintedButDidNotNameThreat'
MERC = '$global.foundZGRabyssMercs'
ARROYO = '$option == arroyo_askAboutZGR4'
ZGR = '$option == zgr_makePitch10\n' + MERC
CONDITIONS = {
    'ArroyoAskAboutZGR4found': ARROYO + '\n' + HAS,
    'ArroyoAskAboutZGR4noOMKI': ARROYO + '\n' + HINT + '\n!' + HAS,
    'ZGRstartPitch10mercs': ZGR,
}
COLUMNS = ('old_key', 'new_key', 'rc9_original_json', 'rc8_translation_json')


class Witness(TypedDict):
    buckets: dict[str, list[str]]
    gates: dict[str, list[str]]
    publishers: dict[str, list[str]]
    scripts: dict[str, list[str]]
    controls: Rows


def key(rid: str, field: str = 'text') -> str:
    return f'rules.csv#{rid}${field}'


def mapped() -> dict[str, list[str]]:
    return {key(src): [key(dest) for dest in group] for src, group in RELOCATED.items()}


def read(path: Path) -> Rows:
    return rule_rows(read_rules_file(path))


def check_previous(current: Rows, ledger: set[str], normal: str) -> None:
    ids = {'ZGRstartPitch10mercs', 'ZGRstartPitch10mercsAnother'}
    prior = [a for a in pitch.read_batch().batch.approvals if a.rule_id in ids]
    require(
        len(prior) == 2 and {a.rule_id for a in prior} == ids,
        'existing pitch option inventory drift',
    )
    for a in prior:
        require(
            a.key in ledger and current[a.rule_id]['options'] == a.translation,
            'missing existing pitch option receipt: ' + a.key,
        )
    require(
        key(NORMAL) in ledger and current[NORMAL]['text'] == normal,
        'normal pitch text/receipt changed',
    )


def approvals(stock: Rows, old: Rows, donor: Rows) -> list[tuple[str, Approval]]:
    entries = []
    for rid, group in RELOCATED.items():
        original, translated = old[rid], donor[rid]
        condition, script = (ARROYO, ASK) if len(group) == 2 else (ZGR, '')
        need_paragraphs = 2 if len(group) == 2 else 0
        require(
            rid not in stock and all(n not in old and n not in donor for n in group),
            'old/new identity drift ' + rid,
        )
        shape = (PICK, condition, script)
        fields = ('trigger', 'conditions', 'script')
        require(
            all(tuple(o[k] for k in fields) == shape for o in (original, translated)),
            'old routing drift ' + rid,
        )
        require(
            check_options(original['options'], translated['options']) is None,
            'old donor option action drift ' + rid,
        )
        for target in group:
            r = stock[target]
            require(
                tuple(r[k] for k in fields) == (PICK, CONDITIONS[target], script)
                and r['options'] == original['options'],
                'RC9 target route drift ' + target,
            )
            en, zh = r['text'], translated['text']
            require(
                en == original['text'] and en != zh and check_rule_text(en, zh) is None,
                'text/variable drift ' + target,
            )
            require(
                all(
                    len(rule_text_alternatives(x)) == 1
                    and x.count('\n\n') == need_paragraphs
                    for x in (en, zh)
                ),
                'paragraph/OR drift ' + target,
            )
            entries.append((rid, Approval(key(target), target, en, zh)))
    require(
        old[NORMAL]['text'] == stock[NORMAL]['text'] == old['ZGRstartPitch10z']['text']
        and donor[NORMAL]['text'] == donor['ZGRstartPitch10z']['text'],
        'ordinary pitch no longer the already covered exact same body',
    )
    return entries


def graph(rows: Rows, index: dict[str, list[str]]) -> Witness:
    order = {
        t: [rid for rid, row in rows.items() if row['trigger'] == t] for t in BUCKETS
    }
    require(
        {t: len(ids) for t, ids in order.items()} == BUCKETS,
        'menu or intercept bucket incomplete',
    )
    selected = {a: index.get(a, []) for a in sorted(GATES)}
    pubs, refs = scan_bindings(rows, GATES | BUCKETS.keys())
    require(
        selected['arroyo_askAboutZGR4']
        == [
            'ArroyoAskAboutZGR4found',
            'ArroyoAskAboutZGR4noOMKI',
            'ArroyoAskAboutZGR4b',
        ],
        'Arroyo continuation candidate drift',
    )
    require(
        selected['zgr_makePitch10']
        == [
            NORMAL,
            'ZGRstartPitch10another',
            'ZGRstartPitch10mercsAnother',
            'ZGRstartPitch10mercs',
        ],
        'ZGR continuation candidate drift',
    )
    require(
        refs['zgr_makePitch10']
        == ['ZGRstartPitch9a', 'ZGRstartPitch9aNoThreat', 'ZGRstartPitch9b']
        and not pubs['zgr_makePitch10'],
        'pitch continuation caller drift',
    )
    require(
        pubs['arroyo_askAboutZGR4'] == [f'ArroyoAskAboutZGR3{c}' for c in 'abcd']
        and not refs['arroyo_askAboutZGR4'],
        'Arroyo continuation publisher drift',
    )
    require(
        pubs['zgr_makePitch9a'] == ['ZGRstartPitch8respA']
        and pubs['zgr_makePitch9b'] == ['ZGRstartPitch8respB'],
        'pitch question publisher changed',
    )
    ids = (
        set(FALLBACKS)
        | {LOAN}
        | WATCH
        | {
            rid
            for d in (order, selected, pubs, refs)
            for group in d.values()
            for rid in group
        }
    )
    return dict(
        buckets=order,
        gates=selected,
        publishers=pubs,
        scripts=refs,
        controls={rid: rows[rid] for rid in sorted(ids)},
    )


def validate(
    stock: Rows, current: Rows, witness: Witness, ledger: set[str], normal: str
) -> Witness:
    idx = full_bucket(stock, current, read_witness())
    optplan = pitch.read_batch()
    pitch.verify_routes(stock, optplan, stock=True)
    verify_pitch_current(stock, current, optplan, ledger)
    check_previous(current, ledger, normal)
    check_pairs(stock, current, ledger)

    s, b = graph(stock, idx), graph(current, idx)
    require(s == witness, 'stock frozen controls drift')
    require(
        s['buckets'] == b['buckets']
        and s['gates'] == b['gates']
        and s['publishers'] == b['publishers']
        and s['scripts'] == b['scripts'],
        'merged route structure drift',
    )
    check_fields(s['controls'], b['controls'], ledger)
    return s


def check_fields(stock: Rows, current: Rows, ledger: set[str]) -> None:
    pairs = check_pairs(stock, current, ledger)
    for rid, before in stock.items():
        after = current[rid]
        allowed_script = rid in pairs
        require(
            before.keys() == after.keys()
            and all(
                before[k] == after[k]
                for k in before
                if k not in {'options', 'text'}
                and not (k == 'script' and allowed_script)
            ),
            'control shape changed ' + rid,
        )
        require(
            before['options'] == after['options']
            or (
                key(rid, 'options') in ledger
                and check_options(before['options'], after['options']) is None
            ),
            'option control/receipt changed ' + rid,
        )
        require(
            before['text'] == after['text'] or key(rid) in ledger,
            'unreceipted body ' + rid,
        )


def pair_data() -> dict[str, dict[str, dict[str, str]]]:
    pairs = json.loads(PAIRS.read_text(encoding='utf-8'))
    require(
        set(pairs) == {'ZGRstartPitch0OMKI', 'ZGRstartPitch4OMKI'}
        and all(set(fields) == {'script', 'text'} for fields in pairs.values()),
        'ZGR pair inventory changed',
    )
    return pairs


def check_pairs(stock: Rows, current: Rows, ledger: set[str]) -> set[str]:
    checked: set[str] = set()
    for rid, fields in pair_data().items():
        if rid not in stock:
            continue
        require(
            rid in current and set(fields) == {'script', 'text'}, 'pair missing ' + rid
        )
        source = tuple(fields[f]['source'] for f in ('script', 'text'))
        translation = tuple(fields[f]['translation'] for f in ('script', 'text'))
        before = tuple(stock[rid][f] for f in ('script', 'text'))
        after = tuple(current[rid][f] for f in ('script', 'text'))
        receipts = {key(rid, f) for f in ('script', 'text')}
        require(
            stock[rid].keys() == current[rid].keys()
            and all(
                stock[rid][f] == current[rid][f]
                for f in stock[rid]
                if f not in {'script', 'text'}
            ),
            'pair control changed ' + rid,
        )
        require(before == source, 'pair source changed ' + rid)
        require(
            (after == source and not (receipts & ledger))
            or (after == translation and receipts <= ledger),
            'pair payload or receipts changed ' + rid,
        )
        checked.add(rid)
    return checked


def verify_pitch_current(
    stock: Rows, current: Rows, plan: pitch.PitchGargoyleBatch, ledger: set[str]
) -> None:
    old, donor = (
        read(ROOT / folder / RULES) for folder in ('game data', 'localization')
    )
    source, translated = (
        rows['ArroyoAskAboutZGR4']['options'] for rows in (old, donor)
    )
    expected = {LPT: (LPT_SOURCE, LPT_TRANSLATION)} | {
        rid: (source, translated)
        for rid in ('ArroyoAskAboutZGR4found', 'ArroyoAskAboutZGR4noOMKI')
    }
    held = dict(plan.batch.held)
    for rid, (original, translation) in expected.items():
        value = current[rid]['options']
        require(
            stock[rid]['options'] == held[rid] == original,
            'held stock options changed ' + rid,
        )
        require(
            value == original
            and key(rid, 'options') not in ledger
            or value == translation
            and key(rid, 'options') in ledger
            and check_options(original, value) is None,
            'held option payload or receipt changed ' + rid,
        )
        held[rid] = value
    batch = replace(plan.batch, held=held)
    pitch.verify_routes(current, replace(plan, batch=batch), stock=False)


def scan_java(stock_file: Path) -> None:
    names = (
        TARGETS
        | {
            'arroyo_askAboutZGR4',
            'zgr_makePitch10',
            'zgr_makePitch9a',
            'zgr_makePitch9b',
        }
        | (BUCKETS.keys() - {'FireAllIntercept'})
    )
    needles = [
        (word, b'\x01' + len(word).to_bytes(2, 'big') + word.encode('ascii'))
        for word in names
    ]
    for jar in ['starfarer.api.jar', 'starfarer_obf.jar']:
        with zipfile.ZipFile(stock_file.parents[2] / jar) as arc:
            for name in arc.namelist():
                if name.endswith('.class'):
                    data = arc.read(name)
                    for word, needle in needles:
                        require(
                            needle not in data,
                            f'unreviewed Java literal reference {word}: {jar}:{name}',
                        )


def check_manifest(rel: list[tuple[str, Approval]], manifest: Path = MANIFEST) -> None:
    expected = [(key(rid), e.key, e.source, e.translation) for rid, e in rel]
    with manifest.open(encoding='utf-8', newline='') as file:
        lines = csv.reader(file, delimiter='\t', strict=True)
        require(tuple(next(lines, [])) == COLUMNS, 'approved manifest columns drift')
        actual = [
            (src, dest, json.loads(en), json.loads(zh)) for src, dest, en, zh in lines
        ]
    require(actual == expected, 'approved split or text drift')


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    proof: Witness = json.loads(ROUTES.read_text(encoding='utf-8'))
    old, donor = (
        read(ROOT / folder / RULES) for folder in ('game data', 'localization')
    )
    en = read(stock)
    rel = approvals(en, old, donor)
    check_manifest(rel)
    normal = donor[NORMAL]['text']
    a = [e for _, e in rel]

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        original, current = map(rule_rows, (raw_stock, raw_base))
        require(
            original == en and not (mapped().keys() & keys),
            'stock drift or old key already receipted',
        )
        validate(original, current, proof, keys, normal)
        scan_java(stock.resolve())
        require(
            all(current[e.rule_id]['text'] == e.source for e in a),
            'an approved target body is not original',
        )
        texts = {
            e.rule_id: dict(
                stock=rule_text_alternatives(e.source)[0],
                baseline=rule_text_alternatives(e.source)[0],
                localized=rule_text_alternatives(e.translation)[0],
            )
            for e in a
        }
        texts[NORMAL] = dict(
            stock=rule_text_alternatives(original[NORMAL]['text'])[0],
            baseline=rule_text_alternatives(normal)[0],
            localized=rule_text_alternatives(normal)[0],
        )
        fixture = dict(
            buckets={PICK: [rid for rid, row in en.items() if row['trigger'] == PICK]}
            | proof['buckets'],
            texts=texts,
        )
        return {'native.json': fixture, 'relocated.json': mapped()}

    return write_layer(baseline, stock, output, a, guard)


if __name__ == '__main__':
    run_cli(__doc__, replay)

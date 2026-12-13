"""Windows RC8 price and character label trials. Never publish a write plan."""

import argparse
import os
import tempfile
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from . import format_uses
from .format_audit import diagnose
from .keyboard import _classpath, _java
from .legacy import read_legacy
from .rehearse import API, OBF, _encode, _guard, isolated_output, publish_report
from .trial import build_trial, trial_plan

_PRICE = 'com/fs/starfarer/ui/impl/StandardTooltipV2$15'
_BUTTON = 'com/fs/starfarer/ui/newui/thissuper'
_INIT = 'com/fs/starfarer/ui/newui/L'
_INIT_DESC = (
    '(Lcom/fs/starfarer/coreui/OO0o;Lcom/fs/starfarer/api/campaign/'
    'SectorEntityToken;ZLcom/fs/starfarer/ui/interfacenew;)V'
)
# Physical ordinal, English, legacy Chinese. Each suffix has its own identity.
_SITES = {
    4706: (87, 'Sells for: ', '出售：每单位 '),
    4707: (93, ' per unit.', ' 。'),
    4708: (116, 'Price: ', '购买：每单位 '),
    4709: (122, ' per unit.', ' 。'),
    4710: (142, 'Base value: ', '基础价值：{'),
    4711: (148, ' per unit.', ' 。'),
    4994: (564, 'Character', '角色技能'),
    5042: (27, 'Character +', '角色技能 [C] +'),
    5043: (46, 'Character', '角色技能 [C]'),
}


def _key(n: int) -> str:
    return f'{OBF}#{n:06d}'


def _select(resolved: dict, legacy: dict) -> dict:
    reviews = {}
    for n, (ordinal, original, previous) in _SITES.items():
        key = _key(n)
        row = resolved[key]
        old = legacy[row['oldKey']]
        site = diagnose(old, row)
        if n == 4994:
            binding = _INIT, '<init>', _INIT_DESC
        elif n in (5042, 5043):
            binding = _BUTTON, 'advanceImpl', '(F)V'
        else:
            binding = _PRICE, 'advance', '(F)V'
        blocked = n in (4710, 5042, 5043)
        require(
            (site['owner'], site['method'], site['descriptor']) == binding
            and site['ldc'] == ordinal
            and old['stage'] == 1
            and (old['original'], old['translation']) == (original, previous)
            and _guard(old)
            == ('unsupported control marker in translation' if blocked else None),
            f'{key}: unexpected binding, draft or guard',
        )
        if not blocked:
            site.pop('queue')  # Neighbouring labels are evidence, not rejections.
        site.update(original=original, previous=previous, blocked=blocked)
        if binding[0] == _PRICE:
            site.update(
                group=('sell', 'buy', 'base')[(n - 4706) // 2],
                proposed='基础价值：每单位 ' if n == 4710 else previous,
            )
        else:
            # A bare Chinese label would discard the automatically generated shortcut.
            site.update(group='character', proposed=None)
        reviews[key] = site
    return reviews


def _terminals(graph: str, reviews: dict) -> None:
    uses = format_uses.parse_uses(graph, reviews)
    for key, site in reviews.items():
        actual = [
            (t['instruction'], t['operand'], t['consumer'].partition('#(')[0])
            for t in uses[key]['terminals']
        ]
        if site['owner'] == _PRICE:
            expected = [
                (164, 0, 'java/lang/String#equals'),
                (168, 1, _PRICE + '#setText'),
                (171, 1, 'field#' + _PRICE + '#ÕôØo00#Ljava/lang/String;'),
            ]
        elif site['owner'] == _INIT:
            expected = [(571, 1, _BUTTON + '#addButton')]
        else:
            expected = [
                (site['ldc'] + 1, 1, 'com/fs/graphics/A/oo' + 'O' * 254 + '#Object')
            ]
        require(actual == expected, f'{key}: unexpected label consumer')


def _probes(
    work: Path, cp: str, jar: Path, api: Path, mode: str, reviews: dict
) -> list[str]:
    field = {'stock': 'original', 'shadow': 'previous', 'trial': 'proposed'}[mode]
    values = {
        key: {'translation': site[field] or site['original']}
        for key, site in reviews.items()
    }
    graph = format_uses._probe(cp, jar, work, reviews, values)
    _terminals(graph, reviews)
    normal = values[_key(5043)]['translation']
    buttons = _java(work, cp, 'VerifyCharacterButton', 'rc8', str(jar), normal)
    require(
        buttons
        == [
            f'PASS rc8 normal={normal} plus={normal} + writes=8 flashes=1 '
            'missingButtonNPE=4 superCalls=12'
        ],
        f'{mode}: character refresh drift',
    )
    language = {'stock': 'en', 'shadow': 'legacy', 'trial': 'zh'}[mode]
    prices = _java(work, cp, 'VerifyPriceCache', str(jar), str(api), language)

    def label(n: int, amount: str) -> str:
        return (
            values[_key(n)]['translation'] + amount + values[_key(n + 1)]['translation']
        )

    require(
        prices
        == [
            f'PASS width={width} base={label(4710, "1,234¢")} '
            f'sell={label(4706, "1,235¢")} buy={label(4708, "1,235¢")} '
            'frames=12 writes=8 sameTextWarningSuppressed=true'
            for width in ('-1.0', '240.0')
        ],
        f'{mode}: price cache drift',
    )
    return buttons + prices


def replay(
    shadow: Path, patched: Path, obf_report: Path, output: Path, probe_classpath: str
) -> dict:
    output = isolated_output(output, shadow, patched, obf_report.parent)
    shadow, patched = shadow.resolve(strict=True), patched.resolve(strict=True)
    report = read_json(obf_report)
    legacy = read_legacy(
        PROJECT_DIRECTORY / 'para_tranz/output/starfarer_obf.json', OBF, report
    )
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    reviews = _select(origins.verify_jar(shadow, report, OBF, links), legacy)
    prices = {k: s for k, s in reviews.items() if s['proposed'] is not None}
    cp = _classpath(*(Path(p) for p in probe_classpath.split(os.pathsep)))
    with tempfile.TemporaryDirectory(dir=output.parent) as local:
        work = Path(local)
        plan = trial_plan(shadow / f'{OBF}.draft-writes.tsv', work, prices)
        candidate = build_trial(cp, shadow, patched, work, plan, prices, OBF)
        probes = {
            mode: _probes(work, cp, jar, api, mode, reviews)
            for mode, jar, api in (
                ('stock', patched / OBF, patched / API),
                ('shadow', shadow / 'result' / OBF, shadow / 'result' / API),
                ('trial', candidate, patched / API),
            )
        }
    audit = dict(
        mode='offline_rc8_display_state_review',
        releaseReady=False,
        platformVerified=False,
        draftWrites=0,
        trialWrites=len(prices),
        reviews=reviews,
        probes=probes,
    )
    publish_report(output, 'display-state.json', _encode(audit))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('shadow', 'patched', 'obf-report', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    parser.add_argument('--probe-classpath', required=True)
    audit = replay(**vars(parser.parse_args()))
    print('Offline only; trial sites:', audit['trialWrites'])


if __name__ == '__main__':
    main()

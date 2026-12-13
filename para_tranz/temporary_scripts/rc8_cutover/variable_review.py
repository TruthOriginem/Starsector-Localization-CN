"""Read-only RC8 variable review. Never authorize markers or emit a write plan."""

import argparse
import base64
import os
import tempfile
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from . import format_uses
from .format_audit import _VARIABLE, diagnose
from .keyboard import _classpath, _java
from .legacy import read_legacy
from .rehearse import API, OBF, _encode, _guard, isolated_output, publish_report

_CMD = 'com/fs/starfarer/api/impl/campaign/rulecmd/'
_SPECIAL = _CMD + 'salvage/special/'
_WAIT_SYNTAX = 'Wait $handle duration $finished $interrupted $inProgress <text>'
_ARTICLES = {5880, 5926, 5999}
_TOKENS = {'$shortName': '探测船', '$nameInText': '废弃调查船', '$aOrAn': ''}
_LOCATIONS = set(range(5816, 5837))
_PREFIXES = _LOCATIONS - {5817, 5822, 5825, 5826, 5827, 5835}
_ORBITING = {5816, 5821, 5823}
_HINTS = {
    'Wait': '保留 Wait 命令和六个参数的顺序；duration 表示时长数值。',
    'initNothing': '辐射清空存储器。两处同文须保留独立键。',
    'BreadcrumbSpecial': '当前交互对象与情报中发现的目标不同，联审对话和情报。',
    'CargoManifestSpecial': '复核送往地点所修饰的对象及废墟分支重复的“发现”。',
    'DomainSurveyDerelictSpecial': '核对是谁最后发现了目标，连同位置补语复审。',
    'ShipRecoverySpecial': '默认描述接出“位于附近位置”，同时核对自定义描述和单复数。',
    'SurveyDataSpecial': '联审行星冠词、类型和位置；005994 是正则匹配参数。',
    'TransmitterTrapSpecial': '原文 inside 未明说发信器是隐藏的。',
}
# Physical LDC, method-local terminal and consumer. Offsets count real instructions.
_SITES = {
    5476: ('Wait', 'execute', 6, 7, 'diagnostic'),
    5876: ('BreadcrumbSpecial', 'initEntityLocation', 95, 221, 'addText'),
    5880: ('BreadcrumbSpecial', 'initEntityLocation', 116, 235, 'getString'),
    5888: ('CargoManifestSpecial', 'initManifest', 17, 51, 'addText'),
    5924: ('DomainSurveyDerelictSpecial', 'initNothing', 1, 2, 'addText'),
    5925: (
        'DomainSurveyDerelictSpecial',
        'initSurveyParentEntity',
        21,
        101,
        'getString',
    ),
    5926: (
        'DomainSurveyDerelictSpecial',
        'initSurveyParentEntity',
        23,
        119,
        'getString',
    ),
    5932: (
        'DomainSurveyDerelictSpecial',
        'initSurveyParentEntity',
        78,
        101,
        'getString',
    ),
    5934: (
        'DomainSurveyDerelictSpecial',
        'initSurveyParentEntity',
        91,
        119,
        'getString',
    ),
    5954: ('ShipRecoverySpecial', 'addInitialText', 170, 179, 'addText'),
    5993: ('SurveyDataSpecial', 'initNothing', 1, 2, 'addText'),
    5995: ('SurveyDataSpecial', 'initPlanetSurveyData', 54, 201, 'addText'),
    5999: ('SurveyDataSpecial', 'initPlanetSurveyData', 72, 239, 'getString'),
    6019: ('TransmitterTrapSpecial', 'initEntityLocation', 40, 41, 'addText'),
}


def _key(n: int) -> str:
    return f'{API}#{n:06d}'


def _select(rows: dict, legacy: dict) -> dict:
    reviews = {}
    for key, row in rows.items():
        old = legacy[row['oldKey']]
        if _guard(old):
            site = diagnose(old, row)
            if site['queue'] == 'variables':
                reviews[key] = site
    require(reviews.keys() == {_key(n) for n in _SITES}, 'Variable queue drift')
    for n, (owner, method, ldc, _, role) in _SITES.items():
        key = _key(n)
        row, site = rows[key], reviews[key]
        diagnostic = role == 'diagnostic'
        descriptor = (
            '(Ljava/lang/String;Lcom/fs/starfarer/api/campaign/InteractionDialogAPI;'
            'Ljava/util/List;Ljava/util/Map;)Z'
            if diagnostic
            else '()V'
        )
        require(
            site['owner'] == (_CMD if diagnostic else _SPECIAL) + owner
            and site['method'] == method
            and site['descriptor'] == descriptor
            and site['ldc'] == ldc,
            f'{key}: variable site drift',
        )
        if diagnostic:
            require(
                row['original'] == 'Wait usage: ' + _WAIT_SYNTAX
                and not row['translation'].endswith(_WAIT_SYNTAX),
                'Wait syntax drift',
            )
            source = target = _VARIABLE.findall(_WAIT_SYNTAX)
            site['suggestedDiagnostic'] = 'Wait 用法：' + _WAIT_SYNTAX
        elif n in _ARTICLES:
            source, target = ['$aOrAn', '$nameInText'], ['$nameInText']
        else:
            source = target = ['$shortName']
        for field, tokens in [('original', source), ('translation', target)]:
            text = row[field]
            require(
                _VARIABLE.findall(text) == tokens and text.count('$') == len(tokens),
                f'{key}: unexpected variables in {field}',
            )
        site.update(
            original=row['original'],
            previous=row['translation'],
            hint=_HINTS['initNothing' if method == 'initNothing' else owner]
            + (' 复核省略冠词及“一处”的适用范围。' if n in _ARTICLES else ''),
            decision='review_syntax'
            if diagnostic
            else 'review_article'
            if n in _ARTICLES
            else 'review_entity',
        )
    return reviews


def _samples(rows: dict) -> dict[str, tuple[int | str, ...]]:
    # Only cargo is also captured at addText. Other composites model the indicated
    # branch with sample names, not a claim about a particular campaign entity.
    location = rows[_key(5819)]['translation'] + '，位于 Galatia 星系'
    cases = {
        'breadcrumb': (5876, 5877, '一艘货船', 5878, location, 5879),
        'breadcrumbIntel': (5880, '一艘货船', 5881, location, 5882),
        'domainEmpty': (5924,),
        'domain': (5925, 5928, '勘探母舰', 5929, 5932, location, 5933),
        'domainIntel': (5926, 5930, '勘探母舰', 5931, 5934, location, 5935),
        'surveyEmpty': (5993,),
        'transmitter': (6019,),
    }
    for n in (5888, 5889, 5890):
        cases[f'cargo{n}'] = (5891, n, 5892, 5893, 'supplies, ', 5894)
    for ship in (5939, 5941):
        for start in (5949, 5953):
            cases[f'recovery{ship}_{start}'] = (
                start,
                ship,
                ' ',
                5948,
                start + 1,
                start + 2,
                ship + 1,
                start + 3,
            )
    for n in (5995, 5999, 6003):
        cases[f'survey{n}'] = (
            n,
            'Ancyra',
            n + 1,
            '',  # Simulate an empty PlanetSpecAPI.getAOrAn(), not the entity token.
            ' ',
            '类地行星',
            n + 2,
            location.replace(rows[_key(5994)]['translation'], '', 1),
            n + 3,
        )
    return cases


def _compose(rows: dict, parts: tuple[int | str, ...], field: str) -> str:
    return ''.join(rows[_key(p)][field] if isinstance(p, int) else p for p in parts)


def _verify_uses(
    work: Path, cp: str, patched: Path, shadow: Path, rows: dict, reviews: dict
) -> dict:
    numbers = {
        n for parts in _samples(rows).values() for n in parts if isinstance(n, int)
    }
    require(
        numbers & _SITES.keys() == _SITES.keys() - {5476}, 'Incomplete sample coverage'
    )
    witnesses = {_key(n) for n in numbers | {5994} | _LOCATIONS if n not in _SITES}
    sites = reviews | {k: diagnose(rows[k], rows[k]) for k in witnesses}
    english = {k: {'translation': rows[k]['original']} for k in sites}
    base = format_uses._probe(cp, patched / API, work, sites, english)
    sealed = format_uses._probe(cp, shadow / 'result' / API, work, sites, rows)
    require(base == sealed, 'Variable dataflow drift')
    uses = format_uses.parse_uses(sealed, sites)
    for n, (_, _, _, end, role) in _SITES.items():
        key = _key(n)
        site = reviews[key]
        consumer = {
            'diagnostic': 'com/fs/starfarer/api/util/RuleException#<init>#'
            '(Ljava/lang/String;)V',
            'getString': site['owner']
            + '#getString#(Ljava/lang/String;)Ljava/lang/String;',
            'addText': site['owner'] + '#addText#(Ljava/lang/String;)V',
        }[role]
        require(
            uses[key]['terminals']
            == [dict(instruction=end, operand=1, consumer=consumer)],
            f'{key}: unexpected variable consumer',
        )
        site['uses'] = uses[key]
    pattern = _key(5994)
    require(
        sites[pattern]['owner'] == _SPECIAL + 'SurveyDataSpecial'
        and sites[pattern]['method'] == 'initPlanetSurveyData'
        and sites[pattern]['ldc'] == 48
        and rows[pattern]['original'] == 'located '
        and rows[pattern]['translation'] == '正'
        and uses[pattern]['terminals']
        == [
            dict(
                instruction=50,
                operand=1,
                consumer='java/lang/String#replaceFirst#(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;',
            )
        ],
        'Survey location pattern drift',
    )
    for n in _LOCATIONS:
        site = sites[_key(n)]
        require(
            site['owner'] == _SPECIAL + 'BreadcrumbSpecial'
            and site['method'] == 'getLocatedString'
            and site['descriptor']
            == '(Lcom/fs/starfarer/api/campaign/SectorEntityToken;Z)Ljava/lang/String;',
            f'{n}: location producer drift',
        )
    return {
        k: dict(
            original=rows[k]['original'],
            previous=rows[k]['translation'],
            method=sites[k]['method'],
            ldc=sites[k]['ldc'],
            uses=uses[k],
        )
        for k in sorted(witnesses)
    }


def _location_controls(rows: dict) -> dict:
    # Compare only the two known literal regexes. Appended names are synthetic.
    controls = {}
    for n in sorted(_PREFIXES):
        row = rows[_key(n)]
        require(
            row['original'].startswith('orbiting ' if n in _ORBITING else 'located ')
            and row['translation'].startswith('正'),
            f'{n}: location prefix drift',
        )
        for field in ('original', 'translation'):
            pattern = rows[_key(5994)][field]
            text = row[field] + '正阳'
            controls[f'{n}:{field}'] = dict(
                text=text, pattern=pattern, result=text.replace(pattern, '', 1)
            )
    controls['hypothetical:noPrefix'] = dict(
        text='位于正阳星系', pattern='正', result='位于阳星系'
    )
    return controls


def _probe_line(name: str, *values: str) -> str:
    fields = [base64.b64encode(s.encode()).decode('ascii') for s in values]
    return '\t'.join([name, *fields]) + '\n'


def _run(
    work: Path, cp: str, shadow: Path, patched: Path, rows: dict
) -> tuple[dict, dict]:
    core = shadow / 'game-rc8/starsector-core'
    deps = [
        core / f for f in ('lwjgl.jar', 'lwjgl_util.jar', 'log4j-1.2.9.jar', 'json.jar')
    ]
    cases = _samples(rows)
    controls = _location_controls(rows)
    for mode, folder, field in [
        ('base', patched, 'original'),
        ('shadow', shadow / 'result', 'translation'),
    ]:
        runtime = _classpath(folder / API, *deps) + os.pathsep + cp
        require(
            _java(work, runtime, 'VerifyRc8WaitUsage', mode, rows[_key(5476)][field])
            == [f'PASS Wait {mode}: counts=8 syntax={str(mode == "base").lower()}'],
            f'Missing Wait evidence: {mode}',
        )
        cargo = [_compose(rows, cases[f'cargo{n}'], field) for n in (5888, 5889, 5890)]
        require(
            _java(work, runtime, 'VerifyRc8CargoManifest', *cargo)
            == ['PASS RC8 cargo: branches=3'],
            f'Missing cargo evidence: {mode}',
        )
    request = work / 'tokens.tsv'
    results = {}
    with request.open('w', encoding='utf-8', newline='\n') as out:
        for name, parts in cases.items():
            text = _compose(rows, parts, 'translation')
            expected = _VARIABLE.sub(lambda m: _TOKENS[m[0]], text)
            require('$' not in expected, f'{name}: unexpected residual token')
            results[name] = dict(
                parts=list(parts),
                text=text,
                substituted=expected,
                capturedAtAddText=name.startswith('cargo'),
            )
            out.write(_probe_line(name, text, expected))
        for name, sample in controls.items():
            out.write(
                _probe_line(name, sample['text'], sample['result'], sample['pattern'])
            )
    runtime = (
        _classpath(
            shadow / 'result' / API,
            shadow / 'result' / OBF,
            core / 'fs.common_obf.jar',
            core / 'fs.sound_obf.jar',
            core / 'xstream-1.4.10.jar',
            *deps,
        )
        + os.pathsep
        + cp
    )
    require(
        _java(
            work,
            runtime,
            'VerifyRc8SalvageTokens',
            str(request),
            native=core / 'native/windows',
        )
        == [
            f'PASS RC8 tokens: samples={len(cases)} controls=4 patterns={len(controls)}'
        ],
        'Missing token replacement evidence',
    )
    return results, controls


def replay(
    shadow: Path, patched: Path, api_report: Path, output: Path, probe_classpath: str
) -> dict:
    output = isolated_output(output, shadow, patched, api_report.parent)
    shadow = shadow.resolve(strict=True)
    report = read_json(api_report)
    legacy = read_legacy(
        PROJECT_DIRECTORY / 'para_tranz/output/starfarer.api.json', API, report
    )
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    rows = origins.verify_jar(shadow, report, API, links)
    reviews = _select(rows, legacy)
    cp = _classpath(*(Path(p) for p in probe_classpath.split(os.pathsep)))
    with tempfile.TemporaryDirectory(dir=output.parent) as local:
        work = Path(local)
        witnesses = _verify_uses(work, cp, patched, shadow, rows, reviews)
        samples, controls = _run(work, cp, shadow, patched, rows)
    audit = dict(
        mode='offline_rc8_variable_review',
        releaseReady=False,
        platformVerified=False,
        writes=0,
        reviews=reviews,
        witnesses=witnesses,
        samples=samples,
        locationControls=controls,
        simulatedTokens=_TOKENS,
    )
    publish_report(output, 'variables.json', _encode(audit))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('shadow', 'patched', 'api-report', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    parser.add_argument('--probe-classpath', required=True)
    audit = replay(**vars(parser.parse_args()))
    print('Offline only; variable reviews:', len(audit['reviews']))


if __name__ == '__main__':
    main()

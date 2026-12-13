"""Offline Windows RC8 argument review. No inherited stages or platform output."""

import argparse
import base64
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.jar_loader import v3_snapshot
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from . import format_uses, highlights
from .format_audit import diagnose
from .keyboard import _classpath, _java
from .legacy import read_legacy
from .rehearse import API, _encode, _guard, isolated_output, publish_report

_WRITER = 'org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain'
# Group boundaries follow the display call, not the placement of %s in the old draft.
_IMPL = 'com/fs/starfarer/api/impl/'
_BAR = _IMPL + 'campaign/intel/bar/events/'
_GROUPS = {
    'craft': (
        _BAR + 'LuddicCraftBarEvent',
        'getMainText',
        '()Ljava/lang/String;',
        (2420, 2421, 2422),
    ),
    'path': (
        _BAR + 'LuddicPathBaseBarEvent',
        'optionSelected',
        '(Ljava/lang/String;Ljava/lang/Object;)V',
        (2460, 2461),
    ),
    'event': (
        _IMPL + 'campaign/intel/events/BaseEventIntel$2',
        'createTooltip',
        '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/Object;)V',
        (3099,),
    ),
    'cr': (
        _IMPL + 'combat/CRPluginImpl',
        'getCREffectDescription',
        '(FLjava/lang/String;Lcom/fs/starfarer/api/fleet/FleetMemberAPI;)'
        'Lcom/fs/starfarer/api/combat/CombatReadinessPlugin$CREffectDescriptionForTooltip;',
        tuple(range(7086, 7092)),
    ),
}
# Physical ordinal, exact English fragment, proposed stage-0 wording.
_PROPOSALS = {
    2420: (
        37,
        ' explains that there are %s units of domestic goods gathering dust ',
        '接着解释说，有 %s 单位的日用品一直积压在',
    ),
    2421: (
        39,
        'in a guild warehouse. If they could be quietly sold at even the '
        'under-market price ',
        '行会仓库里。哪怕低于市价，只要能以',
    ),
    2422: (
        41,
        "of %s each, don't mind the tariffs, it'd be nothing more than an act "
        'of charity.',
        '每单位 %s 的价格悄悄卖掉，撇开关税不谈，也算是做了件善事。',
    ),
    2460: (68, 'You estimate that doing as ', '你估计，满足'),
    2461: (
        73,
        ' asks will run you about %s. You have %s available.',
        '的要求要花 %s 左右。你目前有 %s 可用。',
    ),
    3099: (
        5,
        'Something might occur when event progress reaches %s points. What that is, '
        'if anything, will be determined when event progress reaches %s points.',
        '事件进展达到 %s 点时，可能会有事情发生。'
        '是否发生、具体发生什么，将在进展达到 %s 点时确定。',
    ),
    7086: (
        58,
        'The %s is not ready for combat and can not be deployed in battle.',
        '该%s尚未做好战斗准备，无法在战斗中部署。',
    ),
    7087: (
        75,
        'The %s suffers from degraded performance and runs the risk of permanent '
        'and damaging malfunctions if deployed.',
        '该%s性能下降，部署后可能发生造成永久性损坏的故障。',
    ),
    7088: (
        92,
        'The %s suffers from degraded performance and runs the risk of weapon and '
        'engine malfunctions during combat.',
        '该%s性能下降，战斗中武器和引擎可能发生故障。',
    ),
    7089: (
        111,
        'The %s suffers from degraded performance during combat.',
        '该%s在战斗中的性能有所下降。',
    ),
    7090: (130, 'The %s has standard combat performance.', '该%s的战斗性能正常。'),
    7091: (
        140,
        'The %s benefits from improved combat performance.',
        '该%s的战斗性能有所提升。',
    ),
}


def _key(number: int) -> str:
    return f'{API}#{number:06d}'


def _select(resolved: dict, legacy: dict) -> dict:
    reviews = {}
    for key, row in resolved.items():
        old = legacy[row['oldKey']]
        if _guard(old):
            site = diagnose(old, row)
            if site['queue'] == 'argument_change' or key == _key(2420):
                reviews[key] = site
    require(reviews.keys() == {_key(n) for n in _PROPOSALS}, 'Argument queue drift')
    members = [n for *_, numbers in _GROUPS.values() for n in numbers]
    require(sorted(members) == sorted(_PROPOSALS), 'Argument groups drift')
    for name, (owner, method, descriptor, numbers) in _GROUPS.items():
        for n in numbers:
            key = _key(n)
            site = reviews[key]
            index, original, draft = _PROPOSALS[n]
            require(
                site['owner'] == owner
                and site['method'] == method
                and site['descriptor'] == descriptor
                and site['ldc'] == index
                and resolved[key]['original'] == original
                and site['queue']
                == ('wrapped_placeholders' if n == 2420 else 'argument_change'),
                f'{key}: wrong argument binding',
            )
            v3_snapshot._validate_write(key, original, draft)
            site.update(
                group=name,
                original=original,
                previous=resolved[key]['translation'],
                proposed=draft,
            )
    return reviews


def _trial(manifest: Path, work: Path, reviews: dict) -> Path:
    """Only the isolated trial activates rows in a complete snapshot."""
    source = work / 'draft.json'
    v3_snapshot.export_snapshot(
        manifest, source, reference_version='0.98a-RC8', include_drafts=True
    )
    rows = read_json(source)
    groups = work / 'groups.tsv'
    groups.write_text(
        'group\tkey\n' + ''.join(f'{s["group"]}\t{k}\n' for k, s in reviews.items()),
        encoding='utf-8',
    )
    out = work / 'trial.tsv'

    def run(active: set[str]) -> int:
        data = [
            r
            | {
                'translation': reviews[r['key']]['proposed'],
                'stage': int(r['key'] in active),
            }
            if r['key'] in reviews
            else r
            for r in rows
        ]
        source.write_bytes(_encode(data))
        return v3_snapshot.import_snapshot(manifest, source, out, review_groups=groups)

    require(run(set()) == 0 and out.read_bytes() == b'', 'Draft must emit zero writes')
    active = set(reviews)
    require(run(active) == len(active), 'Incomplete trial')
    expected = ''.join(
        s.render_write(reviews[k]['proposed'])
        for k, s in v3_snapshot._read_manifest(manifest).items()
        if k in active
    ).encode()
    require(out.read_bytes() == expected, 'Unexpected argument trial writes')
    for key, site in reviews.items():
        group = site['group']
        if len(_GROUPS[group][-1]) == 1:
            continue
        try:
            run(active - {key})
        except ValueError as exc:
            require(
                str(exc).endswith(
                    f'review group {group!r} requires nonempty approved '
                    f'rewrites for: {key}'
                )
                and out.read_bytes() == expected,
                'Unexpected partial import result',
            )
        else:
            raise ValueError(f'Partial group accepted without {key}')
    return out


def _masks(cp: str, shadow: Path, work: Path, reviews: dict) -> int:
    def word(n: int) -> str:
        return reviews[_key(n)]['proposed']

    request = work / 'arguments.tsv'
    expected = {}
    with request.open('w', encoding='utf-8', newline='\n') as out:
        for who in ('他', '她'):
            for name, template, amounts in (
                (
                    'craft',
                    who + word(2420) + word(2421) + word(2422),
                    [('1,000', '50¢'), ('10', '10¢'), ('1,000', '50 星币')],
                ),
                (
                    'path',
                    word(2460) + who + word(2461),
                    [
                        ('10,000¢', '8,000¢'),
                        ('10,000¢', '10,000¢'),
                        ('10,000¢', '12,000¢'),
                        ('10,000 星币', '10,000 星币'),
                    ],
                ),
                ('event', word(3099), [('100', '50'), ('100', '100'), ('100', '10')]),
            ):
                if name == 'event' and who == '她':
                    continue
                for i, pair in enumerate(amounts):
                    case = f'{who}{i}'
                    text, mask = highlights._expected(template, list(pair), '')
                    expected[name, case] = mask
                    fields = [
                        base64.b64encode(v.encode()).decode('ascii')
                        for v in (template, text, *pair)
                    ]
                    out.write('\t'.join([name, case, *fields]) + '\n')
        # A punctuation boundary loses the cost and assigns its slot to the balance.
        bad = '要花 %s。你目前有 %s 可用。'
        amount = '10,000¢'
        text, mask = highlights._expected(bad, [amount, amount], '')
        expected['control', 'equal'] = mask.replace('0', '.').replace('1', '0')
        fields = [
            base64.b64encode(v.encode()).decode('ascii')
            for v in (bad, text, amount, amount)
        ]
        out.write('\t'.join(['control', 'equal', *fields]) + '\n')
    for mode in ('stock', 'shadow'):
        require(
            highlights._run(cp, shadow / 'game-rc8/starsector-core', request, mode)
            == expected,
            f'Argument highlight drift: {mode}',
        )
    return len(expected) - 1


def _build(
    cp: str,
    shadow: Path,
    patched: Path,
    work: Path,
    plan: Path,
    reviews: dict,
    resolved: dict,
) -> Path:
    candidate = work / 'candidate' / API
    candidate.parent.mkdir()
    original = (patched / API).resolve(strict=True)
    _java(
        work,
        cp,
        _WRITER,
        str(original),
        str(shadow / f'{API}.tiny'),
        str(plan),
        str(candidate),
    )
    with ZipFile(original) as base, ZipFile(candidate) as result:
        require(base.namelist() == result.namelist(), 'Jar entry drift')
        changed = {n for n in base.namelist() if base.read(n) != result.read(n)}
        require(
            changed == {s['owner'] + '.class' for s in reviews.values()},
            'Unexpected edited classes',
        )
    graphs = []
    for jar, values in (
        (shadow / 'result' / API, resolved),
        (candidate, {k: {'translation': s['proposed']} for k, s in reviews.items()}),
    ):
        graphs.append(format_uses._probe(cp, jar, work, reviews, values))
    require(graphs[0] == graphs[1], 'Argument dataflow drift')
    for key, use in format_uses.parse_uses(graphs[0], reviews).items():
        site = reviews[key]
        (terminal,) = use['terminals']
        expected = {
            'craft': (44, 0, 'opcode#176'),  # ARETURN; the base event adds the text.
            'path': (91, 1, 'com/fs/starfarer/api/campaign/TextPanelAPI#addPara'),
            'event': (32, 1, 'com/fs/starfarer/api/ui/TooltipMakerAPI#addPara'),
            'cr': (
                260,
                1,
                'com/fs/starfarer/api/combat/CombatReadinessPlugin'
                '$CREffectDescriptionForTooltip#setString',
            ),
        }[site['group']]
        require(
            (
                terminal['instruction'],
                terminal['operand'],
                terminal['consumer'].partition('#(')[0],
            )
            == expected,
            f'{key}: unexpected terminal',
        )
        site['terminal'] = terminal
    return candidate


def _calls(
    cp: str,
    shadow: Path,
    patched: Path,
    work: Path,
    candidate: Path,
    reviews: dict,
    resolved: dict,
) -> None:
    core = shadow / 'game-rc8/starsector-core'
    deps = [
        core / name
        for name in ('json.jar', 'lwjgl_util.jar', 'log4j-1.2.9.jar', 'lwjgl.jar')
    ]
    key = _key(3099)
    for mode, jar, text in (
        ('stock', patched / API, resolved[key]['original']),
        ('shadow', shadow / 'result' / API, resolved[key]['translation']),
        ('candidate', candidate, reviews[key]['proposed']),
    ):
        runtime = _classpath(jar, *deps) + os.pathsep + cp
        require(
            _java(work, runtime, 'VerifyRc8EventArguments', mode, text)
            == [f'PASS {mode} event: 83,27 x 2'],
            f'Unexpected event arguments: {mode}',
        )
    templates = work / 'cr.txt'
    templates.write_text(
        ''.join(reviews[_key(n)]['proposed'] + '\n' for n in _GROUPS['cr'][-1]),
        encoding='utf-8',
    )
    require(
        _java(
            work,
            _classpath(candidate, *deps) + os.pathsep + cp,
            'VerifyRc8CrArguments',
            str(templates),
        )
        == ['PASS 90 checks (6 states x 5 names x 3 fleet modes)'],
        'Unexpected combat readiness arguments',
    )


def replay(
    shadow: Path,
    patched: Path,
    api_report: Path,
    output: Path,
    probe_classpath: str,
    probe_highlights: bool = False,
) -> dict:
    output = isolated_output(output, shadow, patched, api_report.parent)
    shadow = shadow.resolve(strict=True)
    report = read_json(api_report)
    legacy = read_legacy(
        PROJECT_DIRECTORY / 'para_tranz/output/starfarer.api.json', API, report
    )
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    resolved = origins.verify_jar(shadow, report, API, links)
    reviews = _select(resolved, legacy)
    cp = _classpath(*(Path(p) for p in probe_classpath.split(os.pathsep)))
    with tempfile.TemporaryDirectory(dir=output.parent) as local:
        work = Path(local)
        plan = _trial(shadow / f'{API}.draft-writes.tsv', work, reviews)
        candidate = _build(cp, shadow, patched, work, plan, reviews, resolved)
        _calls(cp, shadow, patched, work, candidate, reviews, resolved)
        masks = _masks(cp, shadow, work, reviews) if probe_highlights else None
    audit = dict(
        mode='offline_rc8_argument_review',
        releaseReady=False,
        platformVerified=False,
        draftWrites=0,
        trialWrites=len(reviews),
        eventChecksPerJar=2,
        combatReadinessChecks=90,
        punctuationControl=probe_highlights,
        highlightSamplesPerRenderer=masks,
        reviews=reviews,
    )
    publish_report(output, 'arguments.json', _encode(audit))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('shadow', 'patched', 'api-report', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    parser.add_argument('--probe-classpath', required=True)
    parser.add_argument(
        '--probe-highlights',
        action='store_true',
        help='Trusted RC8 matcher children only (-Xverify:none)',
    )
    audit = replay(**vars(parser.parse_args()))
    print('Offline only; trial sites:', audit['trialWrites'])


if __name__ == '__main__':
    main()

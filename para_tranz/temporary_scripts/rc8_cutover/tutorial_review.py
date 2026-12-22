"""Separate Windows RC8 legacy tutorial steps from the title screen's plugins."""

import argparse
import os
import re
import tempfile
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from . import format_uses
from .format_audit import diagnose
from .keyboard import _classpath, _java
from .legacy import read_legacy
from .rehearse import API, OBF, _encode, _guard, _probe, isolated_output, publish_report
from .variable_review import _probe_line

_ROOT = 'com/fs/starfarer/tutorial/'
_MAIN = 'org.fossic.starsector.preprocessing.Rc8Tutorial'
_ROUTES = 'PASS RC8 routes: classes=6382 plugins=3 legacySteps=16 constructorRefs=0'
_LONG = 'o' + 'O' * 255
# Physical step, LDC and terminal instruction, excluding debug nodes.
_TAGS = {
    4082: ('B', 0, 4),
    4083: ('C', 24, 28),
    4084: ('C', 52, 56),
    4085: ('C', 71, 75),
    4087: ('F', 21, 33),
    4088: ('F', 0, 1),
    4089: ('G', 0, 1),
    4090: ('O0OO', 6, 18),
    4091: ('o0OO', 43, 59),
    4092: ('o0OO', 3, 11),
    4093: (_LONG, 19, 23),
    4094: (_LONG, 0, 4),
}
# Argument order in the Object[] (not local assignment order), then counts
# before, inside and after the highlighted interval.
_BINDINGS = {
    4087: (('map', 'pause'), (2, 0, 0)),
    4090: (('map', 'pause'), (0, 2, 0)),
    4091: (('map', 'autopilot', 'pause'), (2, 1, 0)),
    4092: (('map',), (0, 1, 0)),
}
_INPUTS = {
    'distinct': dict(map='Ctrl+M', pause='Space', autopilot='Alt+A'),
    'same': dict.fromkeys(('map', 'pause', 'autopilot'), 'TAB'),
    'unbound': dict.fromkeys(('map', 'pause', 'autopilot'), ''),
}
_LEGACY = {'combat/': range(4060, 4081), 'oOOO/': range(4081, 4095)}
_PLUGINS = {
    'OoOO': range(4019, 4060),
    'super': range(4095, 4159),
    'void': range(4159, 4218),
}


def _key(n: int) -> str:
    return f'{OBF}#{n:06d}'


def _groups(rows: dict) -> dict[str, list[str]]:
    groups = {}
    for name, numbers in (_LEGACY | _PLUGINS).items():
        prefix = _ROOT + name
        keys = sorted(
            k
            for k, r in rows.items()
            if (
                r['class'].startswith(prefix)
                if name.endswith('/')
                else r['class'] == prefix + '.class'
                or r['class'].startswith(prefix + '$')
            )
        )
        require(keys == [_key(n) for n in numbers], f'Tutorial ownership drift: {name}')
        groups[name] = keys
    return groups


def _parts(n: int, text: str, translated: bool) -> tuple[str, str, str]:
    match = re.fullmatch(r'([^<>]*)<highlight>([^<>]+)</highlight>([^<>]*)', text)
    require(
        match is not None and bool(match[2].strip()), f'{n}: invalid highlight interval'
    )
    assert match is not None
    parts = match[1], match[2], match[3]
    token = '{%s}' if translated else '%s'
    counts = tuple(part.count(token) for part in parts)
    require(
        counts == _BINDINGS.get(n, ((), (0, 0, 0)))[1]
        and not set(text.replace(token, '')) & set('%％{}'),
        f'{n}: misplaced tutorial binding',
    )
    return parts


def _samples(n: int, row: dict) -> dict:
    names = _BINDINGS[n][0] if n in _BINDINGS else ()
    samples = {}
    for field in ('original', 'translation'):
        text = row[field]
        parts = _parts(n, text, field == 'translation')
        for mode, keys in _INPUTS.items() if names else [('static', {})]:
            args = [keys[name] for name in names]
            # Empty fields ask the Java probe to format a null reference.
            cursor = iter(key or 'null' for key in args)
            rendered = [re.sub('%s', lambda _: next(cursor), part) for part in parts]
            samples[f'{n}:{field}:{mode}'] = dict(
                text=''.join(rendered), highlight=rendered[1], args=args
            )
    return samples


def _verify_uses(
    work: Path, cp: str, patched: Path, shadow: Path, rows: dict, groups: dict
) -> dict:
    keys = {k for group in groups.values() for k in group} | {_key(2644), _key(2670)}
    sites = {k: diagnose(rows[k], rows[k]) for k in keys}
    english = {k: {'translation': rows[k]['original']} for k in keys}
    base = format_uses._probe(cp, patched / OBF, work, sites, english)
    sealed = format_uses._probe(cp, shadow / 'result' / OBF, work, sites, rows)
    require(base == sealed, 'Tutorial dataflow drift')
    uses = format_uses.parse_uses(sealed, sites)
    for n in range(4159, 4217):
        k = _key(n)
        require(
            sites[k]['owner'] == _ROOT + 'void'
            and sites[k]['method'] == 'createScript'
            and sites[k]['descriptor'] == '()V'
            and [t['consumer'] for t in uses[k]['terminals']] == ['opcode#83'],
            f'{k}: fleet plugin array use drift',
        )
    lookup = _key(4217)
    require(
        sites[lookup]['owner'] == _ROOT + 'void$1'
        and rows[lookup]['original'] == 'Deploy'
        and uses[lookup]['terminals']
        == [
            dict(
                instruction=61,
                operand=1,
                consumer=_ROOT
                + 'void#findButtonWithText#(Ljava/lang/String;)Lcom/fs/starfarer/ui/c;',
            )
        ],
        'Fleet tutorial button lookup drift',
    )
    for n in (2644, 2670):
        row = rows[_key(n)]
        require(
            (row['original'], row['translation']) == ('Direct Orders', '直接命令'),
            'Direct Orders witness drift',
        )
    for n, (owner, ldc, end) in _TAGS.items():
        k = _key(n)
        site, use = sites[k], uses[k]
        direct = n in {4082, 4088, 4089, 4090, 4092, 4094}
        method, desc = (
            ('Ò00000', '()Ljava/lang/String;') if direct else ('super', '(F)V')
        )
        consumer = (
            'opcode#176' if direct else _ROOT + 'o0OO#o00000#(Ljava/lang/String;)V'
        )
        require(
            site['owner'] == _ROOT + 'oOOO/' + owner
            and site['method'] == method
            and site['descriptor'] == desc
            and site['ldc'] == ldc
            and use['terminals']
            == [dict(instruction=end, operand=0 if direct else 1, consumer=consumer)]
            and use['flags'] == ([] if n in (4088, 4089) else ['string_format']),
            f'{k}: unexpected tutorial use',
        )
    return {
        k: dict(
            owner=s['owner'],
            method=s['method'],
            descriptor=s['descriptor'],
            ldc=s['ldc'],
            uses=uses[k],
        )
        for k, s in sites.items()
    }


def _trial(manifest: Path, work: Path, legacy: dict, rows: dict) -> dict:
    """Demonstrate why dropping just the twelve blocked keys is insufficient."""
    source = work / 'draft.json'
    v3_snapshot.export_snapshot(
        manifest, source, reference_version='0.98a-RC8', include_drafts=True
    )
    snapshot = read_json(source)
    active = {_key(n) for numbers in _LEGACY.values() for n in numbers}
    blocked = {_key(n) for n in _TAGS}
    errors = {}
    for row in snapshot:
        k = row['key']
        require(row['stage'] == 0, f'{k}: expected draft')
        old = legacy[rows[k]['oldKey']]
        if k in active:
            require(
                old['stage'] > 0
                and all(row[f] == old[f] for f in ('original', 'translation')),
                f'{k}: history drift',
            )
            row['stage'] = old['stage']
        if message := _guard(old):
            if diagnose(old, rows[k])['queue'] == 'highlight_tags':
                errors[k] = message
    require(
        errors.keys() == blocked and next(iter(errors)) == _key(4082),
        'Tutorial guard queue drift',
    )
    _probe(manifest, work, snapshot, errors)
    out = work / 'trial.tsv'
    for row in snapshot:
        if row['key'] in blocked:
            row['stage'] = 0
    source.write_bytes(_encode(snapshot))
    sites = v3_snapshot._read_manifest(manifest)
    expected = ''.join(
        s.render_write(s.draft) for k, s in sites.items() if k in active - blocked
    ).encode()
    require(
        v3_snapshot.import_snapshot(manifest, source, out) == 23
        and out.read_bytes() == expected,
        'Unexpected partial tutorial plan',
    )
    # A live plugin page must still be independently selectable when the old
    # controller is excluded. This is a trial stage, never an approval.
    control = _key(4159)
    for row in snapshot:
        row['stage'] = int(row['key'] == control)
    source.write_bytes(_encode(snapshot))
    require(
        v3_snapshot.import_snapshot(manifest, source, out) == 1
        and out.read_bytes()
        == sites[control].render_write(sites[control].draft).encode(),
        'Unexpected plugin control plan',
    )
    for row in snapshot:
        row['stage'] = 0
    source.write_bytes(_encode(snapshot))
    require(
        v3_snapshot.import_snapshot(manifest, source, out) == 0
        and not out.read_bytes(),
        'Legacy tutorial leaked writes',
    )
    return dict(
        blocked=errors,
        pluginControl=control,
        unguardedSiblings=sorted(active - blocked),
        retained=sorted(active),
    )


def _run(work: Path, cp: str, patched: Path, shadow: Path, rows: dict) -> dict:
    core = shadow / 'game-rc8/starsector-core'
    for folder, libs in [(patched, patched), (shadow / 'result', core)]:
        jars = [
            folder / OBF,
            folder / API,
            libs / 'fs.common_obf.jar',
            libs / 'fs.sound_obf.jar',
        ]
        require(
            _java(
                work, cp, _MAIN + 'Routes', *(str(j.resolve(strict=True)) for j in jars)
            )
            == [_ROUTES],
            'Missing tutorial route evidence',
        )
        require(
            _java(work, cp, _MAIN + 'Bindings', str(jars[0].resolve(strict=True)))
            == ['PASS RC8 bindings: templates=4 slots=8'],
            'Missing tutorial binding evidence',
        )
    samples = {}
    request = work / 'markup.tsv'
    with request.open('w', encoding='utf-8', newline='\n') as out:
        for n in _TAGS:
            row = rows[_key(n)]
            for name, sample in _samples(n, row).items():
                field = name.split(':')[1]
                out.write(
                    _probe_line(
                        name,
                        row[field],
                        sample['text'],
                        sample['highlight'],
                        *sample['args'],
                    )
                )
                samples[name] = sample
    deps = [core / f for f in ('lwjgl.jar', 'lwjgl_util.jar', 'log4j-1.2.9.jar')]
    for libs in (patched, core):
        runtime = _classpath(libs / 'fs.common_obf.jar', *deps) + os.pathsep + cp
        require(
            _java(work, runtime, 'VerifyRc8TutorialMarkup', str(request))
            == [f'PASS RC8 markup: samples={len(samples)}'],
            'Missing tutorial markup evidence',
        )
    return samples


def replay(
    shadow: Path, patched: Path, obf_report: Path, output: Path, probe_classpath: str
) -> dict:
    output = isolated_output(output, shadow, patched, obf_report.parent)
    shadow = shadow.resolve(strict=True)
    patched = patched.resolve(strict=True)
    report = read_json(obf_report)
    legacy = read_legacy(
        PROJECT_DIRECTORY / 'para_tranz/output/starfarer_obf.json', OBF, report
    )
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    rows = origins.verify_jar(shadow, report, OBF, links)
    origins.skill_commas(report, rows)
    require(len(rows) == 5050 and len(legacy) == 5513, 'Incomplete RC8 snapshot')
    groups = _groups(rows)
    cp = _classpath(*(Path(p) for p in probe_classpath.split(os.pathsep)))
    with tempfile.TemporaryDirectory(dir=output.parent) as local:
        work = Path(local)
        trial = _trial(shadow / f'{OBF}.draft-writes.tsv', work, legacy, rows)
        sites = _verify_uses(work, cp, patched, shadow, rows, groups)
        samples = _run(work, cp, patched, shadow, rows)
    audit = dict(
        mode='offline_rc8_tutorial_review',
        releaseReady=False,
        platformVerified=False,
        writes=0,
        groups=groups,
        sites=sites,
        trial=trial,
        samples=samples,
        bindings={_key(n): list(v[0]) for n, v in _BINDINGS.items()},
    )
    publish_report(output, 'tutorial.json', _encode(audit))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('shadow', 'patched', 'obf-report', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    parser.add_argument('--probe-classpath', required=True)
    audit = replay(**vars(parser.parse_args()))
    print('Offline only; legacy tutorial keys:', len(audit['trial']['retained']))


if __name__ == '__main__':
    main()

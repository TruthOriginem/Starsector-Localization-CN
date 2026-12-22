"""Rehearse the RC8 shadow key change offline. Emit an audit, never upload files."""

import argparse
import json
import ntpath
import os
import tempfile
from collections import Counter
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from . import highlights, layout
from .fonts import prepare_fonts
from .format_audit import diagnose
from .format_uses import trace
from .legacy import read_legacy
from .model import Snapshot, append_safe, restore, verify_after

API = 'starfarer.api.jar'
OBF = 'starfarer_obf.jar'
# Distinguish the 30 deliberately omitted load candidates from 1,124 non-candidates.
HISTORY = {
    API: {'missing': 684, 'needs_special': 2, 'unchanged': 2, 'internal_id': 3},
    OBF: {'missing': 433, 'needs_special': 5, 'unchanged': 8, 'dialog_control': 17},
}


def _encode(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True) + '\n'
    ).encode()


def _history(row: dict) -> str:
    status, reason = row['status'], row['reason']
    if (status, reason) in {
        ('missing', 'no_legacy_ldc_for_exact_utf8'),
        ('needs_special', 'legacy_string_used_as_field_or_bootstrap_constant'),
    }:
        return status
    require(
        status == 'candidate' and reason == 'one_legacy_ldc_and_equivalent_method',
        f'Unexpected legacy status: {status}',
    )
    if row['original'] == row['translation']:
        return 'unchanged'
    if (
        row['class']
        == 'com/fs/starfarer/api/impl/campaign/fleets/PatrolAssignmentAIV4.class'
        and row['original'] == 'd'
    ):
        return 'internal_id'
    if row['class'] == 'com/fs/starfarer/campaign/A/E.class' and row['original'] in {
        'Cut comm link',
        'Persuade',
        'Surrender',
        'Threaten',
    }:
        return 'dialog_control'
    raise ValueError(f'Unexplained exclusion: {row["oldKey"]}')


def _guard(row: dict) -> str | None:
    if row['stage'] <= 0 or row['original'] == row['translation']:
        return None
    try:
        v3_snapshot._validate_write(row['key'], row['original'], row['translation'])
    except ValueError as exc:
        return str(exc).removeprefix(row['key'] + ': ')
    return None


def _probe(manifest: Path, work: Path, additions: list[dict], errors: dict) -> None:
    """Confirm the real importer refuses the *whole* file, without masking any row."""
    active = work / 'inherited.json'
    active.write_bytes(_encode(additions))
    output = work / 'trial.tsv'
    sentinel = b'preserve earlier output\n'
    output.write_bytes(sentinel)
    if errors:
        try:
            v3_snapshot.import_snapshot(manifest, active, output)
        except ValueError as exc:
            key = next(iter(errors))
            require(
                str(exc) == f'{key}: {errors[key]}', 'Unexpected importer rejection'
            )
            require(output.read_bytes() == sentinel, 'Rejected import changed output')
        else:
            raise ValueError('Importer unexpectedly accepted blocked text')
    else:
        v3_snapshot.import_snapshot(manifest, active, output)
        require(
            output.read_bytes() == manifest.read_bytes().replace(b'\r\n', b'\n'),
            'Inherited writes differ from the shadow manifest',
        )


def _prepare(
    jar: str,
    shadow: Path,
    report: dict,
    links: dict[str, str],
    snapshot: Path,
    work: Path,
    probe_classpath: str | None,
    probe_highlights: bool = False,
    fonts: dict[str, Path] | None = None,
) -> tuple[list[dict], list[dict], dict]:
    legacy = read_legacy(snapshot, jar, report)
    resolved = origins.verify_jar(shadow, report, jar, links)
    if jar == OBF:
        origins.skill_commas(report, resolved)
    sites = read_json(shadow / f'{jar}.sites.json')['sites']
    manifest = shadow / f'{jar}.draft-writes.tsv'
    draft = work / 'draft.json'
    v3_snapshot.export_snapshot(
        manifest, draft, reference_version='0.98a-RC8', include_drafts=True
    )
    writes = work / 'draft.tsv'
    require(
        v3_snapshot.import_snapshot(manifest, draft, writes) == 0
        and writes.read_bytes() == b'',
        'Draft export unexpectedly writes to Jar',
    )
    additions = read_json(draft)
    require({row['key'] for row in additions} == resolved.keys(), 'Draft key drift')
    errors = {}
    reviews = {}
    mapping = {}
    for row in additions:
        key = row['key']
        old = legacy[links[key]]
        target = sites[key.split('#')[1]]
        expected = (
            '参考游戏版本：0.98a-RC8\n词条格式：v3\n'
            f'中间名：{target["owner"].replace("/", ".")}#'
            f'{target["method"]}{target["descriptor"]}'
        )
        require(row['context'] == expected, f'{key}: v3 context drift')
        require(
            resolved[key]['reason'] == 'one_legacy_ldc_and_equivalent_method',
            f'{key}: unexpected load evidence',
        )
        require(
            row['stage'] == 0
            and row['original'] == old['original']
            and row['translation'] == old['translation']
            and old['stage'] > 0
            and old['original'] != old['translation'],
            f'{key}: not an active historical write',
        )
        # Model what happens if the exact historical status survives a key change.
        # Neither the model nor its audit grants review or permission to import.
        row['stage'] = old['stage']
        if message := _guard(row):
            errors[key] = message
            reviews[key] = diagnose(row, resolved[key])
        mapping[old['key']] = key
    history = {
        r['oldKey']: _history(r)
        for r in report['entries']
        if r['oldKey'] not in mapping
    }
    require(dict(Counter(history.values())) == HISTORY[jar], f'{jar}: history drift')
    _probe(manifest, work, additions, errors)
    probe = None
    if probe_classpath is not None:
        probe = trace(probe_classpath, shadow / 'result' / jar, work, reviews, resolved)
        if probe_highlights:
            probe['highlights'] = highlights.probe(
                probe_classpath, shadow, work, reviews, resolved
            )
            cases = probe['highlights']['cases']
            require(
                sum(cases['distinct'].values()) == {API: 407, OBF: 10}[jar]
                and sum(cases.get('example', {}).values()) == (8 if jar == API else 0),
                f'{jar}: RC8 renderer coverage drift',
            )
            if fonts:
                probe['layout'] = layout.probe(
                    probe_classpath, shadow, work, reviews, resolved, fonts
                )
    rows = []
    for old_key, old in legacy.items():
        key = mapping.get(old_key)
        rows.append(
            {
                'oldKey': old_key,
                'newKey': key,
                'oldStage': old['stage'],
                'status': origins.STATUS if key else history[old_key],
                'emptyTranslation': old['translation'] == '',
                'guard': errors.get(key),
                'formatReview': reviews.get(key),
            }
        )
    return (
        list(legacy.values()),
        additions,
        {
            'oldFile': snapshot.name,
            'newFile': snapshot.name,
            'legacy': len(legacy),
            'mapped': len(additions),
            'historyOnly': dict(Counter(history.values())),
            'simulatedStages': dict(Counter(str(row['stage']) for row in additions)),
            'emptyTranslations': sum(row['translation'] == '' for row in additions),
            'defaultGuardFailures': dict(Counter(errors.values())),
            'formatQueues': dict(Counter(r['queue'] for r in reviews.values())),
            'formatProbe': probe,
            'inheritedImportRejected': bool(errors),
            'entries': rows,
        },
    )


def _roundtrip(before: Snapshot, additions: Snapshot, work: Path) -> int:
    # Feed actual serialized, reordered observations to reconciliation and recovery.
    after = append_safe(before, additions)
    observed = {}
    for filename, values in after.items():
        path = work / filename
        path.write_bytes(_encode(values[::-1]))
        observed[filename] = read_json(path)
    verify_after(before, additions, observed)
    require(
        _encode(append_safe(observed, additions)) == _encode(observed),
        'Second append changed the observation',
    )
    recovered = restore(before, additions, observed)
    require(_encode(recovered) == _encode(before), 'Restored fields or order differ')
    return sum(map(len, observed.values()))


def isolated_output(output: Path, *sources: Path) -> Path:
    """Resolve once and refuse overwrites, source directories and repository output."""
    require(
        output.is_absolute()
        and '..' not in output.parts
        and not ntpath.isreserved(output.name),
        'Use an absolute output path without .. or reserved names',
    )
    parent = output.parent.resolve(strict=True)
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    output = parent / output.name
    inputs = [*sources, PROJECT_DIRECTORY]
    require(
        bool(output.name)
        and parent.is_relative_to(temp)
        and not any(parent.is_relative_to(path.resolve(strict=True)) for path in inputs)
        and not os.path.lexists(output),
        'Use a new, isolated output under TEMP',
    )
    return output


def publish_report(output: Path, filename: str, raw: bytes) -> None:
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        ready = Path(staging) / 'ready'
        ready.mkdir()
        (ready / filename).write_bytes(raw)
        ready.rename(output)


def rehearse(
    shadow: Path,
    snapshot: Path,
    api_report: Path,
    obf_report: Path,
    output: Path,
    *,
    probe_classpath: str | None = None,
    probe_highlights: bool = False,
    probe_layout: Path | None = None,
) -> dict:
    """Publish one non-importable report outside the repository and input trees."""
    require(not probe_highlights or bool(probe_classpath), 'Missing --probe-classpath')
    require(not probe_layout or probe_highlights, 'Missing --probe-highlights')
    output = isolated_output(
        output,
        shadow,
        snapshot,
        api_report.parent,
        obf_report.parent,
        *([probe_layout.parent] if probe_layout else []),
    )
    parent = output.parent
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    before: Snapshot = {}
    additions: Snapshot = {}
    files = {}
    with tempfile.TemporaryDirectory(dir=parent) as local:
        area = Path(local)
        fonts = prepare_fonts(probe_layout, area) if probe_layout else None
        for jar, source in ((API, api_report), (OBF, obf_report)):
            filename = jar.removesuffix('.jar') + '.json'
            work = area / jar
            work.mkdir()
            before[filename], additions[filename], files[jar] = _prepare(
                jar,
                shadow,
                read_json(source),
                links,
                snapshot / filename,
                work,
                probe_classpath,
                probe_highlights,
                fonts,
            )
        count = _roundtrip(before, additions, area)
        report = {
            'mode': 'offline_rc8_shadow_only',
            'platformVerified': False,
            'releaseReady': False,
            'observedRows': count,
            'recoveredRows': sum(map(len, before.values())),
            'files': files,
        }
        raw = _encode(report)
    # No importable rehearsal files survive, even on a late failure.
    publish_report(output, 'rehearsal.json', raw)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('shadow', 'snapshot', 'api-report', 'obf-report', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    parser.add_argument(
        '--probe-classpath',
        help='Run compiled AuditRc8FormatUses against shadow/result',
    )
    parser.add_argument(
        '--probe-highlights',
        action='store_true',
        help='Run trusted RC8 matchers in isolated JDK 17 children (-Xverify:none)',
    )
    parser.add_argument(
        '--probe-layout',
        type=Path,
        metavar='M1_MANIFEST',
        help='With --probe-highlights, test wrapping with three RC8 fonts',
    )
    result = rehearse(**vars(parser.parse_args()))
    for jar, stats in result['files'].items():
        print(
            jar,
            'mapped:',
            stats['mapped'],
            'default guard failures:',
            sum(stats['defaultGuardFailures'].values()),
        )
    print('Offline rehearsal only. No platform cutover or Jar writes authorized.')


if __name__ == '__main__':
    main()

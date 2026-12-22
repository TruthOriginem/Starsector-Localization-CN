"""Bootstrap or rescan provisional RC8 Windows Tiny/sites pairs, without writes."""

import argparse
import json
import os
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from para_tranz.jar_loader import v3_sites
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from .keyboard import _classpath, _java
from .rehearse import API, OBF, _encode, isolated_output
from .site_fields import validate_site_fields, with_site_fields

_VERSION = '0.98a-RC8'
_SCANNER = 'org.fossic.starsector.preprocessing.TargetSiteEvidence'


def _scan(
    work: Path, cp: str, patched: Path, pairs: Path, jar: str
) -> list[v3_sites.Load]:
    archive = (patched / jar).resolve(strict=True)
    tiny = (pairs / f'{jar}.tiny').resolve(strict=True)
    require(
        archive.name == jar
        and archive.parent == patched
        and tiny.parent == pairs
        and tiny.name == f'{jar}.tiny',
        f'Wrong inputs: {jar}',
    )
    validate_site_fields(tiny.read_text(encoding='utf-8'), api=jar == API)
    path = work / f'{jar}.tsv'
    # The faction name picker is implemented by the sibling API, not the obfuscated Jar.
    dependencies = [str(patched / API)] if jar == OBF else []
    _java(work, cp, _SCANNER, str(archive), str(tiny), str(path), *dependencies)
    return v3_sites.read_evidence(path)


def _bootstrap(
    shadow: Path,
    reports: dict[str, Path],
    patched: Path,
    pairs: Path,
    work: Path,
    cp: str,
) -> dict[str, dict[str, v3_snapshot._Site]]:
    """Only this one-time step may seed the anchor from a proven old ordinal."""
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    baseline = {}
    for jar, report in reports.items():
        origins.verify_jar(shadow, read_json(report), jar, links)
        sites = v3_snapshot._read_manifest(shadow / f'{jar}.draft-writes.tsv')
        baseline[jar] = sites
        tiny = f'{jar}.tiny'
        if jar == API:
            text = (shadow / tiny).read_bytes().decode('utf-8')
            (pairs / tiny).write_bytes(with_site_fields(text).encode('utf-8'))
        else:
            shutil.copyfile(shadow / tiny, pairs / tiny)
        by_location = {
            (load.method, load.ordinal): load
            for load in _scan(work, cp, patched, pairs, jar)
        }
        entries = {}
        for key, site in sites.items():
            method = site.owner, site.method, site.descriptor
            load = by_location.get((method, site.ordinal))
            if load is None or load.original != site.original:
                raise ValueError(f'{key}: unverified post-patch source')
            entries[key.partition('#')[2]] = dict(
                state='candidate', sites=[load.candidate()]
            )
        data = dict(
            schemaVersion=1,
            status=origins.STATUS,
            version=_VERSION,
            platform='windows',
            jar=jar,
            nextEntryId=origins.JARS[jar] + 1,
            entries=entries,
        )
        (pairs / f'{jar}.sites.json').write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return baseline


def _round_trip(work: Path, jar: str, results: dict[str, v3_sites.Result]) -> int:
    """Exercise the existing one-site bridge in scratch with no active translations."""
    manifest = work / f'{jar}.manifest'
    snapshot = work / f'{jar}.json'
    plan = work / f'{jar}.writes'
    rows = []
    for key, result in results.items():
        if result.status != 'unique':
            continue
        require(len(result.loads) == 1, f'{key}: single-site bridge only')
        (load,) = result.loads
        site = v3_snapshot._Site(key, *load.method, load.ordinal, load.original, '')
        rows.append(site.render_write(''))
    manifest.write_bytes(''.join(rows).encode())
    count = v3_snapshot.export_snapshot(manifest, snapshot, reference_version=_VERSION)
    require(
        count == len(rows)
        and v3_snapshot.import_snapshot(manifest, snapshot, plan) == 0
        and plan.read_bytes() == b'',
        f'{jar}: nonempty stage-zero replay',
    )
    return count


def _rescan(pairs: Path, patched: Path, work: Path, cp: str) -> dict:
    """No old keys, draft manifest, ordinals, or historical report inputs here."""
    audit = {}
    for jar, size in origins.JARS.items():
        loads = _scan(work, cp, patched, pairs, jar)
        path = pairs / f'{jar}.sites.json'
        require(path.resolve(strict=True) == path, f'Unexpected sites path: {jar}')
        results = v3_sites.resolve(
            path, loads, jar=jar, version=_VERSION, platform='windows'
        )
        require(
            results.keys() == {f'{jar}#{i:06}' for i in range(1, size + 1)}
            and read_json(path)['nextEntryId'] == size + 1,
            f'{jar}: incomplete provisional baseline',
        )
        audit[jar] = dict(
            scanned=len(loads),
            counts=dict(Counter(r.status for r in results.values())),
            uniqueBy=dict(Counter(r.proof for r in results.values() if r.proof)),
            stageZeroChecked=_round_trip(work, jar, results),
            entries={
                key: dict(
                    status=r.status,
                    proof=r.proof,
                    ordinals=[s.ordinal for s in r.loads],
                )
                for key, r in results.items()
            },
        )
    return dict(mode='rc8_candidate_sites', releaseReady=False, writes=0, jars=audit)


def _compare(
    work: Path, audit: dict, baseline: dict[str, dict[str, v3_snapshot._Site]]
) -> None:
    for jar, sites in baseline.items():
        rediscovered = v3_snapshot._read_manifest(work / f'{jar}.manifest')
        for key, old in sites.items():
            entry = audit['jars'][jar]['entries'][key]
            if entry['status'] == 'unique':
                require(
                    entry['ordinals'] == [old.ordinal]
                    and rediscovered[key].render_write('') == old.render_write(''),
                    f'{key}: incorrect rediscovery',
                )
            else:
                require(
                    key not in rediscovered
                    and entry['status']
                    in ('ambiguous_same_text', 'ambiguous_shape', 'no_consumer'),
                    f'{key}: failed to reproduce anchor',
                )


def replay(
    patched: Path,
    output: Path,
    probe_classpath: str,
    *,
    pairs: Path | None = None,
    shadow: Path | None = None,
    api_report: Path | None = None,
    obf_report: Path | None = None,
) -> dict:
    patched = patched.resolve(strict=True)
    cp = _classpath(*(Path(p) for p in probe_classpath.split(os.pathsep)))
    sources = [patched]
    if pairs is not None:
        require(
            shadow is None and api_report is None and obf_report is None,
            'Rescan takes only target pairs and post-patch Jars',
        )
        pairs = pairs.resolve(strict=True)
        sources.append(pairs)
    elif shadow is None or api_report is None or obf_report is None:
        raise ValueError('Bootstrap needs shadow and both historical reports')
    else:
        sources.extend([shadow, api_report.parent, obf_report.parent])
    output = isolated_output(output, *sources)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        ready = work / 'ready'
        ready.mkdir()
        baseline = None
        if pairs is None:
            assert (
                shadow is not None and api_report is not None and obf_report is not None
            )
            pairs = ready / 'mappings' / _VERSION / 'windows'
            pairs.mkdir(parents=True)
            seed = work / 'seed'
            seed.mkdir()
            baseline = _bootstrap(
                shadow, {API: api_report, OBF: obf_report}, patched, pairs, seed, cp
            )
        audit = _rescan(pairs, patched, work, cp)
        if baseline is not None:
            _compare(work, audit, baseline)
        (ready / 'audit.json').write_bytes(_encode(audit))
        ready.rename(output)
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('patched', 'output', 'shadow', 'api-report', 'obf-report', 'pairs'):
        parser.add_argument(
            '--' + flag, type=Path, required=flag in ('patched', 'output')
        )
    parser.add_argument('--probe-classpath', required=True)
    audit = replay(**vars(parser.parse_args()))
    for jar, data in audit['jars'].items():
        print(jar, data['scanned'], data['counts'])


if __name__ == '__main__':
    main()

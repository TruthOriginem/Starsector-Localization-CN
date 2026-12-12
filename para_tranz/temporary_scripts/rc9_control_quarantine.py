"""Rebuild the Windows RC9 control-key quarantine in a fresh TEMP directory."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import (
    _read_manifest,
    _unique_members,
    import_snapshot,
)
from para_tranz.temporary_scripts.verify_jar_v3_obf_player_xp_bonus_max_mult import (
    JARS,
    ROOT,
    compile_builder,
    run_rc9_build,
)

API, OBF = JARS[:2]
V3 = ROOT / 'para_tranz/jar_v3'
BINDINGS = V3 / 'bindings/0.98.5a-RC9/windows/post-display'
PROBES = ('VerifyControlQuarantine', 'VerifyMissionMemoryControls')
HOLDS = {
    API: frozenset(f'{API}#{n:06d}' for n in (625, 626, 627)),
    OBF: frozenset(
        f'{OBF}#{n:06d}' for n in (1951, *range(2045, 2054), *range(2066, 2082))
    ),
}
OWNERS = {
    API: {'com/fs/starfarer/api/impl/campaign/FleetInteractionDialogPluginImpl.class'},
    OBF: {
        'com/fs/starfarer/campaign/ui/marketinfo/o0Oo.class',
        'com/fs/starfarer/campaign/ui/marketinfo/privatesuper.class',
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_rows(path: Path) -> list[dict]:
    data = json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members
    )
    require(
        isinstance(data, list) and all(isinstance(r, dict) for r in data),
        f'Invalid rows: {path}',
    )
    return data


def save(path: Path, data: object) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )


def quarantine_rows(jar: str, rows: list[dict]) -> list[dict]:
    """Retain the draft and context; no occurrence or text based replacement."""
    require(jar in HOLDS, f'Unexpected Jar: {jar}')
    seen = set()
    result = []
    for row in rows:
        key = row.get('key')
        if not isinstance(key, str) or not key.startswith(jar + '#') or key in seen:
            raise ValueError(f'Foreign or duplicate key: {key}')
        seen.add(key)
        if key in HOLDS[jar]:
            stage = row.get('stage')
            require(
                type(stage) is int and stage in (1, 3), f'Not an active control: {key}'
            )
            result.append(row | {'stage': 0})
        else:
            result.append(row.copy())
    require(HOLDS[jar] <= seen, f'Missing control keys: {jar}')
    return result


def verify_delta(jar: str, before: dict, after: dict) -> None:
    require(jar in HOLDS and HOLDS[jar] <= before.keys(), f'Incomplete input: {jar}')
    require(all(k.startswith(jar + '#') for k in before), f'Foreign key: {jar}')
    expected = {k: v for k, v in before.items() if k not in HOLDS[jar]}
    require(after == expected, f'Unexpected write delta: {jar}')


def prepare_jar(jar: str, formal: Path, tmp: Path, candidate: Path) -> dict:
    manifest = tmp / f'{jar}.tsv'
    merge_manifest(V3 / 'stable' / manifest.name, BINDINGS / manifest.name, manifest)
    require(
        manifest.read_bytes() == (formal / manifest.name).read_bytes(),
        f'Binding drift: {jar}',
    )
    sites = _read_manifest(manifest)
    original = formal / f'{jar}.guard-pass-preview.json'
    rows = read_rows(original)
    staged = quarantine_rows(jar, rows)
    snapshot = candidate / 'snapshots' / f'{jar}.json'
    save(snapshot, staged)
    before = formal / 'writes' / f'{jar}.writes.tsv'
    after = candidate / 'writes' / before.name
    restored = tmp / 'restored' / before.name

    def emit(source: Path, destination: Path) -> None:
        import_snapshot(
            manifest,
            source,
            destination,
            review_groups=V3 / 'review_groups' / manifest.name,
            literal_percent_sites=BINDINGS / f'{jar}.literal-percent.tsv'
            if jar == API
            else None,
        )

    emit(original, restored)
    require(restored.read_bytes() == before.read_bytes(), f'Preview drift: {jar}')
    previous = _read_manifest(before)
    require(
        all(r['translation'] == sites[r['key']].draft for r in rows),
        f'Draft drift: {jar}',
    )
    held = set()
    for line in (formal / f'{jar}.held.tsv').read_text(encoding='utf-8').splitlines():
        key, reason = line.split('\t', 1)
        require(
            key not in held and reason.startswith(key + ': '), f'Invalid hold: {key}'
        )
        held.add(key)
    require(held == sites.keys() - previous.keys(), f'Hold drift: {jar}')
    emit(snapshot, after)
    current = _read_manifest(after)
    verify_delta(jar, previous, current)
    rollback = {r['key']: r['stage'] for r in rows if r['key'] in HOLDS[jar]}
    recovered = [
        r | {'stage': rollback[r['key']]} if r['key'] in rollback else r
        for r in read_rows(snapshot)
    ]
    require(recovered == rows, f'Snapshot round trip failed: {jar}')
    reversal = tmp / f'{jar}.restore.json'
    save(reversal, recovered)
    emit(reversal, restored)
    require(
        restored.read_bytes() == before.read_bytes(), f'Irreversible quarantine: {jar}'
    )
    return {
        'original_writes': len(previous),
        'candidate_writes': len(current),
        'previous_holds': len(held),
        'candidate_holds': len(sites) - len(current),
        'previous_stages': rollback,
    }


def compare_archives(baseline: Path, rebuilt: Path, *, quarantine: bool) -> None:
    for jar in JARS:
        with ZipFile(baseline / jar) as a, ZipFile(rebuilt / jar) as b:
            require(
                a.namelist() == b.namelist()
                and len(set(a.namelist())) == len(a.namelist()),
                f'Archive drift: {jar}',
            )
            changed = {k for k in a.namelist() if a.read(k) != b.read(k)}
            expected = OWNERS.get(jar, set()) if quarantine else set()
            require(changed == expected, f'Unexpected entry delta: {jar}: {changed}')
    for name in ('structure-patches.tsv', 'ordinary-site-delta.tsv'):
        require(
            (baseline / name).read_bytes() == (rebuilt / name).read_bytes(),
            f'Patch drift: {name}',
        )


def run_probes(cp: str, tmp: Path, core: Path, baseline: Path, candidate: Path) -> str:
    src = ROOT / 'jar_pre_processing/src/test/resources/v3'
    classpath = os.pathsep.join([cp, str(core / '*')])
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-proc:none',
            '-cp',
            classpath,
            '-d',
            str(tmp / 'classes'),
            *[str(src / f'{name}.java') for name in PROBES],
        ],
        cwd=tmp,
        check=True,
    )
    messages = []
    for probe in PROBES:
        result = subprocess.run(
            [
                'java',
                '-Dfile.encoding=UTF-8',
                '-Dstdout.encoding=UTF-8',
                '-Dstderr.encoding=UTF-8',
                '-Xverify:all',
                '-cp',
                classpath,
                probe,
                str(core),
                str(baseline),
                str(candidate),
            ],
            cwd=tmp,
            check=True,
            stdout=subprocess.PIPE,
            encoding='utf-8',
        )
        messages.append(result.stdout)
    return ''.join(messages)


def build(formal: Path, core: Path, output: Path) -> dict:
    formal, core = formal.resolve(strict=True), core.resolve(strict=True)
    parent = output.parent.resolve(strict=True)
    destination = parent / output.name
    require(
        parent.is_relative_to(Path(tempfile.gettempdir()).resolve())
        and not any(destination.is_relative_to(p) for p in (formal, core, ROOT))
        and not os.path.lexists(destination),
        'Use a new isolated TEMP directory outside the inputs',
    )
    with tempfile.TemporaryDirectory(dir=parent, prefix='rc9-control-') as directory:
        tmp = Path(directory)
        stage = tmp / 'candidate'
        (stage / 'snapshots').mkdir(parents=True)
        (stage / 'writes').mkdir()
        (tmp / 'restored').mkdir()
        report = {jar: prepare_jar(jar, formal, tmp, stage) for jar in HOLDS}
        cp = compile_builder(tmp)
        baseline = formal / 'reviewed'
        for root in (tmp, stage):
            is_candidate = root == stage
            writes = stage / 'writes' if is_candidate else tmp / 'restored'
            rebuilt = root / 'reviewed'
            log = root / 'build.log'
            try:
                run_rc9_build(
                    cp,
                    core,
                    formal / f'{API}.tiny',
                    formal / f'{OBF}.tiny',
                    writes,
                    rebuilt,
                    log,
                )
            except RuntimeError as exc:
                raise RuntimeError(log.read_text(encoding='utf-8')[-2000:]) from exc
            compare_archives(baseline, rebuilt, quarantine=is_candidate)
            count = 'candidate_writes' if is_candidate else 'original_writes'
            expected = ['jar\twrites', *[f'{j}\t{report[j][count]}' for j in HOLDS]]
            require(
                (rebuilt / 'ordinary-writes.tsv')
                .read_text(encoding='utf-8')
                .splitlines()
                == expected,
                'Count drift',
            )
        probe_log = run_probes(cp, tmp, core, baseline, stage / 'reviewed')
        (stage / 'probes.log').write_text(probe_log, encoding='utf-8')
        save(stage / 'quarantine.json', report)
        require(not os.path.lexists(destination), 'Destination already exists')
        stage.rename(destination)
        return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--formal', type=Path, required=True)
    parser.add_argument('--stock-core', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(build(args.formal, args.stock_core, args.output), ensure_ascii=False)
    )


if __name__ == '__main__':
    main()

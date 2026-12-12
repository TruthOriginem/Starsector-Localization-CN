"""Ephemeral RC9 control vs. faction-name hold. Never publishes a Jar or snapshot."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from para_tranz.jar_loader.v3_snapshot import _read_manifest, import_snapshot
from para_tranz.temporary_scripts.audit_rc9_jar_transition import (
    BINDINGS,
    ROOT,
    V3,
    read_json,
    require,
)
from para_tranz.temporary_scripts.verify_jar_v3_obf_player_xp_bonus_max_mult import (
    JARS,
    compile_builder,
    run_rc9_build,
)

OBF = 'starfarer_obf.jar'
OWNER = 'com/fs/starfarer/campaign/ui/marketinfo/o0Oo.class'
HOLD = {f'{OBF}#{n:06d}' for n in (*range(2045, 2054), *range(2066, 2082))}


def prepare(formal: Path, tmp: Path) -> Path:
    writes = tmp / 'writes'
    writes.mkdir()
    for jar in JARS[:2]:
        name = f'{jar}.writes.tsv'
        original = _read_manifest(formal / 'writes' / name)
        hide = HOLD if jar == OBF else set()
        require(hide <= original.keys(), 'Expected affected RC9 rehearsal')
        snapshot = tmp / f'{jar}.json'
        rows = read_json(formal / f'{jar}.guard-pass-preview.json')
        for row in rows:
            if row['key'] in hide:
                row['stage'] = 0
        snapshot.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        import_snapshot(
            formal / f'{jar}.tsv',
            snapshot,
            writes / name,
            review_groups=V3 / 'review_groups' / f'{jar}.tsv',
            literal_percent_sites=None
            if jar == OBF
            else BINDINGS / f'{jar}.literal-percent.tsv',
        )
        require(
            _read_manifest(writes / name)
            == {k: v for k, v in original.items() if k not in hide},
            f'Unexpected write delta: {jar}',
        )
    return writes


def compare(baseline: Path, rebuilt: Path, candidate: bool) -> None:
    for jar in JARS:
        with ZipFile(baseline / jar) as a, ZipFile(rebuilt / jar) as b:
            require(
                sorted(a.namelist()) == sorted(b.namelist())
                and len(set(a.namelist())) == len(a.namelist()),
                f'Entry drift: {jar}',
            )
            changed = [key for key in a.namelist() if a.read(key) != b.read(key)]
            expected = [OWNER] if candidate and jar == OBF else []
            require(changed == expected, f'Unexpected class delta in {jar}: {changed}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock-core', type=Path, required=True)
    parser.add_argument('--formal', type=Path, required=True)
    args = parser.parse_args()
    formal, core = (
        args.formal.resolve(strict=True),
        args.stock_core.resolve(strict=True),
    )
    with tempfile.TemporaryDirectory(prefix='rc9-faction-check-') as directory:
        tmp = Path(directory)
        candidate_writes = prepare(formal, tmp)
        cp = compile_builder(tmp)
        probe = (
            ROOT
            / 'jar_pre_processing/src/test/resources/v3/VerifyFactionNameControls.java'
        )
        subprocess.run(
            [
                'javac',
                '-J-Dfile.encoding=UTF-8',
                '-encoding',
                'UTF-8',
                '--release',
                '17',
                '-cp',
                cp,
                '-d',
                str(tmp / 'classes'),
                str(probe),
            ],
            check=True,
        )
        for mode, source in [
            ('control', formal / 'writes'),
            ('candidate', candidate_writes),
        ]:
            log = tmp / f'{mode}.log'
            try:
                run_rc9_build(
                    cp,
                    core,
                    formal / 'starfarer.api.jar.tiny',
                    formal / f'{OBF}.tiny',
                    source,
                    tmp / mode,
                    log,
                )
            except RuntimeError as exc:
                raise RuntimeError(log.read_text(encoding='utf-8')[-2000:]) from exc
            compare(formal / 'reviewed', tmp / mode, mode == 'candidate')
        subprocess.run(
            [
                'java',
                '-Dfile.encoding=UTF-8',
                '-Xverify:all',
                '-cp',
                cp,
                'VerifyFactionNameControls',
                str(core / OBF),
                str(formal / 'reviewed' / OBF),
                str(tmp / 'candidate' / OBF),
            ],
            check=True,
        )


if __name__ == '__main__':
    main()

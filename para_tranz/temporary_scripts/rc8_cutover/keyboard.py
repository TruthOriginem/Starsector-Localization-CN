"""Rebuild the sealed Windows RC8 keyboard experiment; keep only a JSON audit."""

import argparse
import base64
import os
import subprocess
import tempfile
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from .legacy import read_legacy
from .rehearse import API, OBF, _encode, isolated_output, publish_report

_REPLAY = 'org.fossic.starsector.preprocessing.ReplayRc8Keyboard'
_PROBE = 'VerifyRc8KeyboardSentinels'
_DELTA = 'PASS RC8 keyboard: loads=20590 translated=5046 retained=4 changedClasses=6'
_MODES = ['original', 'shadow', 'candidate']


def _request(resolved: dict[str, dict]) -> bytes:
    """Use physical sites already proven against tiny, the v3 manifest and v2."""
    sites = set()
    lines = []
    for key, row in sorted(resolved.items()):
        (load,) = row['loads']
        index = load['instruction']
        owner = row['class'].removesuffix('.class')
        require(type(index) is int and index >= 0, f'Invalid ordinal: {key}')
        site = owner, load['method'], load['descriptor'], str(index)
        require(site not in sites, f'Duplicate physical site: {key}')
        sites.add(site)
        fields = [key, *site]
        require(
            all(s and not any(c in s for c in '\t\r\n') for s in fields),
            f'Invalid site fields: {key}',
        )
        for field in ('original', 'translation'):
            fields.append(base64.b64encode(row[field].encode('utf-8')).decode('ascii'))
        lines.append('\t'.join(fields) + '\n')
    return ''.join(lines).encode('utf-8')


def _java(
    work: Path, cp: str, main: str, *args: str, native: Path | None = None
) -> list[str]:
    env = os.environ.copy()
    env['JAVA_TOOL_OPTIONS'] = (
        f'-Dfile.encoding=UTF-8 "-Djava.io.tmpdir={work}" "-Duser.home={work}"'
    )
    options = ['-Dfile.encoding=UTF-8']
    if native is not None:
        options.append(f'-Djava.library.path={native.resolve(strict=True)}')
    result = subprocess.run(
        ['java', *options, '-cp', cp, main, *args],
        cwd=work,
        env=env,
        check=True,
        stdout=subprocess.PIPE,
        encoding='utf-8',
    )
    return [line for line in result.stdout.splitlines() if line.startswith('PASS ')]


def _classpath(*files: Path) -> str:
    return os.pathsep.join(str(path.resolve(strict=True)) for path in files)


def replay(
    shadow: Path,
    patched: Path,
    obf_report: Path,
    output: Path,
    probe_classpath: str,
) -> dict:
    """Never install a Jar, change a stage, or leave an importable plan behind."""
    snapshot = PROJECT_DIRECTORY / 'para_tranz/output/starfarer_obf.json'
    stock = PROJECT_DIRECTORY / 'game data'
    sealed = shadow / 'result'
    libs = shadow / 'game-rc8/starsector-core'
    output = isolated_output(output, shadow, patched, obf_report.parent)
    report = read_json(obf_report)
    legacy = read_legacy(snapshot, OBF, report)
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    resolved = origins.verify_jar(shadow, report, OBF, links)
    origins.skill_commas(report, resolved)
    require(len(legacy) == 5513 and len(resolved) == 5050, 'Incomplete RC8 snapshot')
    cp = _classpath(*(Path(entry) for entry in probe_classpath.split(os.pathsep)))
    deps = [
        libs / name
        for name in ('lwjgl.jar', 'log4j-1.2.9.jar', 'json.jar', 'lwjgl_util.jar')
    ]
    common = 'fs.common_obf.jar'
    with tempfile.TemporaryDirectory(dir=output.parent) as local:
        work = Path(local)
        plan = work / 'resolved.tsv'
        plan.write_bytes(_request(resolved))
        candidate = work / 'candidate' / OBF
        candidate.parent.mkdir()
        result = _java(
            work,
            cp,
            _REPLAY,
            str((patched / OBF).resolve(strict=True)),
            str((sealed / OBF).resolve(strict=True)),
            str(plan),
            str(candidate),
        )
        require(result == [_DELTA], 'Missing or unexpected RC8 delta')
        result = _java(
            work,
            cp,
            _PROBE,
            '--original-cp',
            _classpath(stock / OBF, stock / API, stock / common, *deps),
            '--shadow-cp',
            _classpath(sealed / OBF, sealed / API, patched / common, *deps),
            '--candidate-cp',
            _classpath(candidate, sealed / API, patched / common, *deps),
        )
        require(
            result
            == [*(f'PASS {mode}' for mode in _MODES), 'PASS all requested modes'],
            'Missing or unexpected RC8 behavioral evidence',
        )
    audit = {
        'mode': 'offline_rc8_keyboard_only',
        'releaseReady': False,
        'platformVerified': False,
        'jar': OBF,
        'historicalWrites': len(resolved),
        'originalStringLoads': 20590,
        'replayedWrites': len(resolved) - 4,
        'retainedEnglish': ['003865', '003866', '004003', '004004'],
        'displayLabels': ['003828', '003829'],
        'changedClasses': 6,
        'displayCalls': {'settings': 4, 'tutorial': 21},
        'behaviorChecked': _MODES,
    }
    publish_report(output, 'keyboard.json', _encode(audit))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('shadow', 'patched', 'obf-report', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    parser.add_argument('--probe-classpath', required=True)
    print(_encode(replay(**vars(parser.parse_args()))).decode(), end='')


if __name__ == '__main__':
    main()

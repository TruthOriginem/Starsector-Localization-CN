"""Replay #63 against the installed RC9 Java classes, with process-local sinks."""

import argparse
import base64
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.temporary_scripts.rule_options_transaction import read_proof

FREIGHTER_ID = 'hmdfLookAtFreighterAristo'

SRC = Path(__file__).with_name('rule_options_transaction_freighter_runtime')
PACKAGE = 'transaction.freighter'
SETTINGS = {
    'ruleCommandPackages': r'\[([^\]]+)\]',
    'ext_shipBuyPriceMult': r'\[([\d., ]+)\]',
    'ext_worseHandMeDownFreighterPriceMult': r'(\d+(?:\.\d+)?)',
}


def export_fixture(core: Path, baseline: Path | None, output: Path) -> None:
    stock = core / RULES
    layer = output / 'delta'
    # Exercise the real batch CLI. The verifier does not import its new private
    # APIs; the pre-commit stash can temporarily expose the previous writer.
    subprocess.run(
        [
            sys.executable,
            '-B',
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.rule_options_transaction',
            '--freighter-only',
            '--baseline',
            str((baseline or stock).resolve()),
            '--stock',
            str(stock),
            '--output',
            str(layer),
        ],
        cwd=Path(__file__).resolve().parents[2],
        check=True,
    )
    vanilla = rule_rows(read_rules_file(stock))
    localized = rule_rows(read_rules_file(layer / 'overlay' / RULES))
    proof = read_proof()
    buckets = [
        *(
            proof.direct[k]
            for k in ('hmdf_start', 'hmdf_look', 'contact_accept', 'contact_decline')
        ),
        *(
            proof.hooks[k]
            for k in (
                'ContactPrintAcceptText',
                'ContactPrintDeclineText',
                'ContactPostAccept',
            )
        ),
    ]
    included = {rid for bucket in buckets for rid in bucket}
    with (output / 'rules.tsv').open('w', encoding='utf-8', newline='\n') as stream:
        for rid, row in vanilla.items():
            if rid not in included:
                continue
            values = [
                row[k]
                for k in ('id', 'trigger', 'conditions', 'script', 'text', 'options')
            ]
            values.append(
                localized[rid]['options'] if rid == FREIGHTER_ID else row['options']
            )
            cells = (
                base64.b64encode(v.encode('utf-8', errors='replace')).decode('ascii')
                for v in values
            )
            stream.write('\t'.join(cells) + '\n')
    settings = (core / 'data/config/settings.json').read_text(encoding='utf-8-sig')
    for key, pattern in SETTINGS.items():
        matches = re.findall(rf'"{key}"\s*:\s*{pattern}', settings)
        if len(matches) != 1:
            raise ReviewRequired(f'RC9 settings.json 未找到唯一的 {key}')
        values = (
            re.findall(r'"([\w.]+)"', matches[0])
            if key == 'ruleCommandPackages'
            else [v.strip() for v in matches[0].split(',')]
        )
        (output / f'{key}.txt').write_text('\n'.join(values) + '\n', encoding='utf-8')


def run(game: Path, asm_repo: Path, baseline: Path | None) -> None:
    core = game / 'starsector-core'
    bundled_java = game / 'jre/bin/java.exe'
    asm = [
        asm_repo / name / '9.7.1' / f'{name}-9.7.1.jar' for name in ('asm', 'asm-tree')
    ]
    inputs = [
        bundled_java,
        core / RULES,
        core / 'data/config/settings.json',
        core / 'starfarer_obf.jar',
        core / 'starfarer.api.jar',
        *asm,
    ]
    for path in inputs:
        if not path.is_file():
            raise ReviewRequired(f'缺少复验依赖：{path}')
    output = Path(mkdtemp(prefix='starsector-rc9-freighter-replay-'))
    print(f'复验输出：{output}', flush=True)
    export_fixture(core, baseline, output)
    build, overlay = output / 'build', output / 'class-overlay'
    build.mkdir()
    jars = str(core / '*')
    cp = os.pathsep.join
    jobs = [
        [
            'javac',
            '--release',
            '17',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '-cp',
            cp([*map(str, asm), jars]),
            '-d',
            str(build),
            str(SRC / 'Overlay.java'),
            str(SRC / 'Replay.java'),
        ],
        [
            'java',
            '-Dfile.encoding=UTF-8',
            '-cp',
            cp([str(build), *map(str, asm)]),
            f'{PACKAGE}.Overlay',
            str(core / 'starfarer_obf.jar'),
            str(core / 'starfarer.api.jar'),
            str(overlay),
        ],
        [
            str(bundled_java),
            '-Dfile.encoding=UTF-8',
            '-Djava.awt.headless=true',
            '-Duser.language=en',
            '-Duser.country=US',
            '-Xverify:none',
            '-cp',
            cp([str(overlay), str(build), jars]),
            f'{PACKAGE}.Replay',
            str(output),
        ],
    ]
    log = output / 'jvm-replay.log'
    with log.open('wb') as stream:
        for command in jobs:
            subprocess.run(
                command, cwd=output, stdout=stream, stderr=subprocess.STDOUT, check=True
            )
    print(log.read_text(encoding='utf-8', errors='replace'), end='')
    print(f'日志：{log}')


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--game',
        type=Path,
        required=True,
        help='含 starsector-core / jre 的 RC9 Windows 游戏根',
    )
    cli.add_argument(
        '--asm-repo', type=Path, default=Path.home() / '.m2/repository/org/ow2/asm'
    )
    cli.add_argument('--baseline', type=Path, help='可选的已核对合并层或 rules.csv')
    args = cli.parse_args()
    try:
        run(args.game.resolve(), args.asm_repo.resolve(), args.baseline)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()

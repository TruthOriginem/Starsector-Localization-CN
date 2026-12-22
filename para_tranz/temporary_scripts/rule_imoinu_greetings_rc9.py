"""Replay the two reachable pure-display RC8 Imoinu greeting relocations in RC9."""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (  # noqa: E402
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import (  # noqa: E402
    verify_readback,
    write_json,
)
from para_tranz.temporary_scripts.rule_body_firebest50 import files_in  # noqa: E402
from para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 import (  # noqa: E402
    Rows,
    read_ledger,
)
from para_tranz.temporary_scripts.rule_body_greetings_rc9 import require  # noqa: E402
from para_tranz.temporary_scripts.rule_data_guards import (  # noqa: E402
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (  # noqa: E402
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
)

MANIFEST = HERE / 'rule_imoinu_greetings_rc9.tsv'
WITNESS = HERE / 'rule_imoinu_greetings_rc9_witness.json'
PROBE = 'VerifyImoinuGreetingsRc9'
COLUMNS = (
    'old_key',
    'new_key',
    'rc9_row_json',
    'rc8_original_json',
    'rc8_translation_json',
    'rc9_translation_json',
)
RELOCATED = {
    'ImoinuUmbraGreeting2': 'ImoinuGreetDefaultAgain',
    'ImoinuUmbraGreetingSupplied2': 'ImoinuGreetDefaultAgainNice',
}
# Remaining 9 missing_key entries in Imoinu*/imoinu* that must remain untouched.
EXCLUDED_OLD_IDS = (
    'ImoinuUmbraGreetingSupplied',  # ImoinuGreetDefaultNice shadowed (1 vs 3)
    'ImoinuUmbraGreetingsLiar',  # 2-to-1 merge + copyedits into ImoinuGreetDefaultLiar
    'ImoinuUmbraGreetingsLiarAgain',  # 2-to-1 merge + "." -> "?" copyedit
    'ImoinuKatoUmbraSupportedCheck',  # script split & reworded (30d -> month/days)
    'imoinuUmbraOfferHelpCheckArms',  # qty 10 -> 40, one-time, tooltip moved
    'imoinuUmbraOfferHelpCheckCredits',  # deleted in RC9
    'imoinuUmbraOfferHelpCheckSup',  # qty 100 -> 200, one-time, tooltip moved
    'imoinuUmbraOfferHelpCredits',  # deleted in RC9
    'imoinuUmbraOfferHelpBack',  # deleted (replaced by imoinuUmbra_offerHelpDoneCheck)
)
ROW_FIELDS = {'id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes'}


@dataclass(frozen=True)
class Entry:
    old_id: str
    approval: Approval
    stock_row: dict[str, str]
    old_source: str
    old_translation: str


def read_entries(path: Path = MANIFEST) -> list[Entry]:
    entries: list[Entry] = []
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.reader(stream, delimiter='\t', strict=True)
        require(tuple(next(reader, [])) == COLUMNS, 'Imoinu 迁位清单表头不符')
        for old_key, new_key, raw_row, raw_en8, raw_zh8, raw_zh9 in reader:
            row = json.loads(raw_row)
            en8, zh8, zh9 = map(json.loads, (raw_en8, raw_zh8, raw_zh9))
            require(
                isinstance(row, dict)
                and row.keys() == ROW_FIELDS
                and all(isinstance(v, str) for v in row.values()),
                f'{new_key}：冻结的 RC9 规则行无效',
            )
            new_id = row['id']
            old_id = old_key.removeprefix('rules.csv#').removesuffix('$text')
            require(
                old_key == f'rules.csv#{old_id}$text'
                and new_key == f'rules.csv#{new_id}$text'
                and RELOCATED.get(old_id) == new_id,
                f'{old_key} -> {new_key}：超出批准的 Imoinu 迁位范围',
            )
            require(
                row['trigger'] == 'ImoinuGreeting'
                and row['script'] == ''
                and row['options'] == ''
                and en8 == row['text']
                and zh8 == zh9
                and en8 != zh9
                and check_rule_text(row['text'], zh9) is None
                and [s.count('\n\n') for s in rule_text_alternatives(row['text'])]
                == [s.count('\n\n') for s in rule_text_alternatives(zh9)],
                f'{new_key}：非纯显示或同源校验失败',
            )
            entries.append(
                Entry(
                    old_id=old_id,
                    approval=Approval(new_key, new_id, row['text'], zh9),
                    stock_row=row,
                    old_source=en8,
                    old_translation=zh8,
                )
            )
    require(
        tuple((e.old_id, e.approval.rule_id) for e in entries)
        == tuple(RELOCATED.items()),
        'Imoinu 迁位清单成员或顺序不符',
    )
    return entries


def check_controls(
    stock: Rows,
    baseline: Rows,
    old: Rows,
    donor: Rows,
    entries: list[Entry],
    witness: dict[str, Any],
) -> None:
    require(list(stock) == list(baseline), 'RC9 原版与基底规则顺序或集合漂移')
    for rid in RELOCATED:
        require(rid not in stock and rid not in baseline, f'旧规则仍加载：{rid}')
    for rid in EXCLUDED_OLD_IDS:
        require(rid not in stock and rid not in baseline, f'排除规则仍加载：{rid}')
    require(
        'ImoinuGreetDefaultNice' in stock
        and stock['ImoinuUmbraGreeting']['script'].splitlines()[0]
        == '$contact_printedFirstReturnGreeting = true 0',
        'ImoinuUmbraGreeting 首行置位见证漂移（决定 DefaultNice 遮蔽）',
    )
    for trigger, expected_ids in witness['buckets'].items():
        actual_ids = [rid for rid, row in stock.items() if row['trigger'] == trigger]
        require(actual_ids == expected_ids, f'原生桶 {trigger} 漂移')
    for rid, expected_row in witness['controls'].items():
        require(stock.get(rid) == expected_row, f'原版控制行漂移：{rid}')
        base_row = baseline.get(rid, {})
        for field in ('trigger', 'conditions', 'script'):
            require(
                base_row.get(field) == expected_row[field],
                f'基底控制字段已变化：{rid}.{field}',
            )
        if expected_row['trigger'] == 'ImoinuGreeting' or rid in (
            'convDefault',
            'ImoinuUmbraGreeting',
        ):
            require(
                base_row == expected_row,
                f'基底未写目标/入口行已变化：{rid}',
            )
    for entry in entries:
        rid = entry.approval.rule_id
        require(
            stock.get(rid) == entry.stock_row and baseline.get(rid) == entry.stock_row,
            f'{rid}：RC9 原版或基底目标行漂移',
        )
        require(
            old.get(entry.old_id, {}).get('text') == entry.old_source
            and donor.get(entry.old_id, {}).get('text') == entry.old_translation,
            f'{entry.old_id}：RC8 原文或旧译漂移',
        )


def check_dispatch_log(mode: str, stdout: str, stderr: str) -> Counter[str]:
    """Separate known load-time parser warnings from execution diagnostics."""
    warning = re.compile(r'^WARNING: variable \[.+\] only used once; rule id: \[.+\]$')
    diagnostic = re.compile(r'(?i)(?:\bwarn(?:ing)?\b|\berror\b|\bexception\b)')
    lines = stdout.splitlines()
    require(lines.count('RUNTIME_BEGIN') == 1, f'{mode}: 缺少唯一执行期标记')
    marker = lines.index('RUNTIME_BEGIN')
    load, runtime = lines[:marker], lines[marker + 1 :]
    warnings = Counter(line for line in load if warning.fullmatch(line))
    require(sum(warnings.values()) == 502, f'{mode}: 原版装载诊断数量漂移')
    require(
        not any(
            diagnostic.search(line)
            and not warning.fullmatch(line)
            and not line.startswith('INFO ')
            for line in load
        ),
        f'{mode}: 意外装载诊断',
    )
    require(
        not any(diagnostic.search(line) for line in runtime), f'{mode}: 执行期出现诊断'
    )
    errors = [
        line
        for line in stderr.splitlines()
        if not re.match(
            r'^OpenJDK .* warning: Options -Xverify:none and -noverify', line
        )
    ]
    require(not errors, f'{mode}: stderr 非空: {errors}')
    require(
        any(line.startswith(f'PASS {mode}:') for line in runtime),
        f'{mode}: 缺少完成标记',
    )
    return warnings


def verify_greeting_dispatch(
    core: Path, baseline: Path, overlay: Path, jars: Path, witness: Path
) -> str:
    """Compare native stock and reviewed execution, rejecting runtime diagnostics."""
    java = core.parent / 'jre/bin/java.exe'
    names = (
        'starfarer_obf.jar',
        'starfarer.api.jar',
        'fs.common_obf.jar',
        'fs.sound_obf.jar',
    )
    reviewed = [jars / name for name in names]
    require(
        java.is_file() and all(p.is_file() for p in reviewed),
        '缺少 RC9 JRE 或正式四 Jar',
    )
    with TemporaryDirectory(prefix='rc9-imoinu-native-') as directory:
        scratch = Path(directory)
        log_config = scratch / 'log4j.properties'
        log_config.write_text(
            'log4j.rootLogger=INFO, stdout\n'
            'log4j.appender.stdout=org.apache.log4j.ConsoleAppender\n'
            'log4j.appender.stdout.Target=System.out\n'
            'log4j.appender.stdout.layout=org.apache.log4j.PatternLayout\n'
            'log4j.appender.stdout.layout.ConversionPattern=%p %c - %m%n\n',
            encoding='ascii',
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
                str(core / '*'),
                '-d',
                str(scratch),
                str(HERE / 'VerifyAddTextSmall.java'),
                str(HERE / f'{PROBE}.java'),
            ],
            cwd=scratch,
            check=True,
        )
        outputs = []
        load_warnings = []
        for mode, csv_path in (
            ('stock', core / RULES),
            ('baseline', baseline),
            ('overlay', overlay),
        ):
            inputs = scratch / mode
            (inputs / RULES).parent.mkdir(parents=True)
            shutil.copyfile(csv_path, inputs / RULES)
            active = [] if mode == 'stock' else reviewed
            jar = core / names[0] if mode == 'stock' else reviewed[0]
            result = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={log_config.as_uri()}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    ';'.join(map(str, [scratch, *active, core / '*'])),
                    PROBE,
                    mode,
                    str(inputs),
                    str(witness),
                    str(scratch),
                    str(jar),
                ],
                cwd=scratch,
                check=True,
                capture_output=True,
                encoding='utf-8',
            )
            warnings = check_dispatch_log(mode, result.stdout, result.stderr)
            load_warnings.append(warnings)
            outputs.append(result.stdout + result.stderr)
        require(
            load_warnings[0] == load_warnings[1] == load_warnings[2],
            '装载期诊断多重集不一致',
        )
        traces = [
            (scratch / f'trace-{mode}.json').read_bytes()
            for mode in ('stock', 'baseline', 'overlay')
        ]
        displays = [
            (scratch / f'displays-{mode}.json').read_bytes()
            for mode in ('stock', 'baseline', 'overlay')
        ]
        require(
            traces[0] == traces[1] == traces[2]
            and displays[0] == displays[1]
            and displays[1] != displays[2],
            '原生控制轨迹或显示差异不符',
        )
        return ''.join(outputs)


def replay(
    baseline: Path,
    stock: Path,
    jars: Path,
    output: Path,
) -> tuple[int, int]:
    baseline, stock, jars, output = (
        p.resolve() for p in (baseline, stock, jars, output)
    )
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    require(
        output != temp
        and output.is_relative_to(temp)
        and output.parent.is_dir()
        and not output.exists()
        and not any(output.is_relative_to(p) for p in (ROOT, baseline, core, jars)),
        '输出须为仓库和输入之外的全新 TEMP 目录',
    )
    entries = read_entries()
    witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    tree = baseline / 'overlay'
    files = files_in(tree)
    target_keys = {e.approval.key for e in entries}
    old_keys = {f'rules.csv#{rid}$text' for rid in RELOCATED} | {
        f'rules.csv#{rid}${"script" if "Check" in rid else "text"}'
        for rid in EXCLUDED_OLD_IDS
    }
    prior = read_ledger(baseline, files, target_keys | old_keys)
    indexed = {(k, p, r) for k, p, r, _ in prior}

    raw_stock = read_rules_file(stock)
    raw_base = read_rules_file(tree / RULES)
    raw_old = read_rules_file(ROOT / 'original' / RULES)
    raw_donor = read_rules_file(ROOT / 'localization' / RULES)
    stock_rows, base_rows, old_rows, donor_rows = map(
        rule_rows, (raw_stock, raw_base, raw_old, raw_donor)
    )
    verify_rule_receipts(stock_rows, base_rows, indexed)
    check_controls(stock_rows, base_rows, old_rows, donor_rows, entries, witness)

    approvals = [e.approval for e in entries]
    patched, changes, already = apply_batch(
        raw_base, raw_stock, approvals, column='text'
    )
    require(
        not already and len(changes) == len(entries),
        f'并非全新写入：already={already}, changes={len(changes)}',
    )
    rerun, second, seen = apply_batch(patched, raw_stock, approvals, column='text')
    require(
        rerun == patched and not second and len(seen) == len(entries),
        '补丁不可幂等重放',
    )

    added = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    verify_rule_receipts(
        stock_rows,
        rule_rows(patched),
        indexed | {('csv', RULES, c.key) for c in changes},
    )

    with TemporaryDirectory(prefix='imoinu-stage-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'layer'
        overlay = stage / 'overlay'
        shutil.copytree(tree, overlay)
        (overlay / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
        after = files_in(overlay)
        require(
            files.keys() == after.keys()
            and {k for k in files if files[k].read_bytes() != after[k].read_bytes()}
            == {RULES},
            '隔离层仅允许 rules.csv 变化',
        )
        fields = stage / 'approved-fields.tsv'
        fields.write_text(
            ''.join(f'{e.approval.rule_id}\ttext\n' for e in entries),
            encoding='utf-8',
            newline='\n',
        )
        readback_log = verify_readback(
            core, tree / RULES, overlay / RULES, fields, jars
        )
        dispatch_log = verify_greeting_dispatch(
            core, tree / RULES, overlay / RULES, jars, WITNESS
        )
        (stage / 'native-readback.log').write_text(
            readback_log, encoding='utf-8', newline='\n'
        )
        (stage / 'native-dispatch.log').write_text(
            dispatch_log, encoding='utf-8', newline='\n'
        )
        write_json(stage / 'result.json', added)
        write_json(stage / 'verified-mapped.json', [*prior, *added])
        write_json(
            stage / 'changes.json',
            {
                'baseline': str(baseline),
                'stock': str(stock),
                'structured_jars': str(jars),
                'writes': [asdict(c) for c in changes],
            },
        )
        stage.rename(output)
    return len(prior), len(added)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument(f'--{flag}', required=True, type=Path)
    args = parser.parse_args()
    try:
        before, count = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        ValueError,
        IndexError,
        KeyError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f'PASS {before} + {count} = {before + count}; Imoinu pure-display greetings')


if __name__ == '__main__':
    main()

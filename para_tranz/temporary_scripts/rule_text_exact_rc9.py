"""Replay a verified RC9 text migration in an isolated TEMP directory."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .rule_data_guards import check_rule_text, rule_rows
from .rule_firstpass_rc9 import FIELDS, anchors
from .rule_options_first_batch import RULES, Approval, apply_batch, read_rules_file

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.json')
RID = 'ZGRpreFirstVisitGreeting'
KEY = f'rules.csv#{RID}$text'
NUMBER = 10036
CONTROL = {
    'id': RID,
    'trigger': 'PickGreeting',
    'conditions': (
        '$id == glamor_rotanev score:1000\n'
        '$player.receivedGlamorRotanevInvite\n!$player.didZGRfirstMeeting'
    ),
    'script': 'SetShortcut cutCommLink "ESCAPE"',
    'options': (
        'preVisitZGR_resp1:"Yes, I\'d like to hear her proposal."\n'
        'cutCommLinkPolite:Cut the comm link'
    ),
    'notes': '',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )


def validate(canonical, mapped, old, donor, stock, physical):
    expected = read(MANIFEST)[str(NUMBER)]
    require(
        canonical == expected and [mapped.get(k) for k in FIELDS] == expected,
        'canonical 漂移',
    )
    kind, path, key, status, source, translation, target = expected
    require(
        (kind, path, key, status) == ('csv', RULES, KEY, 'changed_source'), '身份漂移'
    )
    require(
        mapped['resolution']
        == {'status': 'pending', 'target': None, 'additional_targets': []},
        '状态漂移',
    )
    require(
        source.replace(
            'Eochu Bres. Their smile is uncannily bright. May',
            'Eochu Bres." Their smile is uncannily bright. "May',
        )
        == target,
        '原文差异漂移',
    )
    require(
        not re.search(r'\$[A-Za-z0-9_]+', source + target + translation), '变量漂移'
    )
    require(check_rule_text(target, translation) is None, '显示标记漂移')
    for row, text in (
        (old, source),
        (donor, translation),
        (stock, target),
        (physical, target),
    ):
        require(
            all(
                row[k] == CONTROL[k]
                for k in ('id', 'trigger', 'conditions', 'script', 'notes')
            )
            and row['text'] == text,
            '物理行或控制字段漂移',
        )
    return Approval(KEY, RID, target, translation)


def files(path):
    return {p.relative_to(path).as_posix(): p for p in path.rglob('*') if p.is_file()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    temp = Path(os.environ['TEMP']).resolve()
    require(
        out != temp and out.is_relative_to(temp) and not out.exists(),
        '输出必须是 TEMP 中的新目录',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_pointer = temp / 'starsector-rc9-current-use-audit.txt'
    start = anchors(ptr, use_pointer)
    layer, audit, use, jars = start
    inventory = use / 'data-inventory-checked/data-audit.json'
    canonical, mapped = read(inventory), read(audit / 'mapped-dispositions.json')
    require(
        len(canonical) == len(mapped) == 17847
        and all(
            [r.get(k) for k in FIELDS] == c
            for r, c in zip(mapped, canonical, strict=True)
        ),
        '完整台账漂移',
    )
    changes_path = layer / 'changes.json'
    changes = read(changes_path)
    stock = Path(changes['stock'])
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    physical = layer / 'overlay' / RULES
    old = ROOT / 'original' / RULES
    donor = ROOT / 'localization' / RULES
    game = ROOT / 'game data' / RULES
    overlay_files = files(layer / 'overlay')
    reviewed_names = (
        'starfarer_obf.jar',
        'starfarer.api.jar',
        'fs.common_obf.jar',
        'fs.sound_obf.jar',
    )
    reviewed = [jars / n for n in reviewed_names]
    pointer_files = [
        ptr / 'checked-data-layer-pointer.txt',
        ptr / 'checked-data-audit-pointer.txt',
        use_pointer,
        use / 'latest-formal-v3-replay.txt',
    ]
    guarded = [
        *pointer_files,
        inventory,
        audit / 'mapped-dispositions.json',
        layer / 'verified-mapped.json',
        changes_path,
        stock,
        old,
        donor,
        game,
        MANIFEST,
        Path(__file__),
        java,
        *reviewed,
        *core.glob('*.jar'),
        *overlay_files.values(),
        ROOT / 'para_tranz/temporary_scripts/VerifyAddTextSmall.java',
        ROOT / 'para_tranz/temporary_scripts/VerifyRc9DisplayBodyReadback.java',
        *[
            p
            for module in tuple(sys.modules.values())
            if (name := getattr(module, '__file__', None)) is not None
            and (p := Path(name)).is_relative_to(ROOT)
            and p.is_file()
        ],
    ]
    fingerprints = {p: hashlib.sha256(p.read_bytes()).digest() for p in guarded}
    core_jars = set(core.glob('*.jar'))
    require(
        anchors(ptr, use_pointer) == start
        and read(inventory) == canonical
        and read(audit / 'mapped-dispositions.json') == mapped
        and read(changes_path) == changes,
        '输入在读取期间漂移',
    )
    contents = [read_rules_file(p) for p in (old, donor, stock, physical, game)]
    tables = [rule_rows(c) for c in contents]
    # Independently bind every reviewed input to its old and live physical rows.
    for number, record in read(MANIFEST).items():
        kind, path, key, status, source, translation, target = record
        match = re.fullmatch(r'rules\.csv#([^$]+)\$text', key)
        require(
            match is not None
            and (kind, path, status) == ('csv', RULES, 'changed_source'),
            f'{number}: 身份漂移',
        )
        assert match is not None
        rid = match[1]
        old_row, donor_row, stock_row, physical_row, game_row = (t[rid] for t in tables)
        require(
            [
                old_row['text'],
                donor_row['text'],
                stock_row['text'],
                physical_row['text'],
                game_row['text'],
            ]
            == [source, translation, target, target, source],
            f'{number}: 文本漂移',
        )
        require(
            all(
                old_row[f]
                == donor_row[f]
                == stock_row[f]
                == physical_row[f]
                == game_row[f]
                for f in ('id', 'trigger', 'conditions', 'script', 'notes')
            ),
            f'{number}: 控制字段漂移',
        )
        require(
            old_row['options'] == stock_row['options'] == game_row['options']
            and donor_row['options'] == physical_row['options'],
            f'{number}: 选项漂移',
        )
        require(
            check_rule_text(target, translation) is None,
            f'{number}: 变量或文本结构漂移',
        )
    approval = validate(
        canonical[NUMBER], mapped[NUMBER], *(t[RID] for t in tables[:4])
    )
    require(tables[4][RID] == tables[0][RID], 'RC8 游戏原始行漂移')
    require(
        tables[0][RID]['options'] == tables[2][RID]['options'] == CONTROL['options'],
        '原始选项漂移',
    )
    require(tables[1][RID]['options'] == tables[3][RID]['options'], '已迁移选项漂移')
    for n, expected in read(MANIFEST).items():
        i = int(n)
        require(
            canonical[i] == expected and [mapped[i].get(k) for k in FIELDS] == expected,
            f'{i}: 清单漂移',
        )
        require(
            mapped[i]['resolution']
            == {'status': 'pending', 'target': None, 'additional_targets': []},
            f'{i}: 状态漂移',
        )
    result, edits, already = apply_batch(
        contents[3], contents[2], [approval], column='text'
    )
    require(len(edits) == 1 and not already, '写入数量异常')
    prior = read(layer / 'verified-mapped.json')
    added = ['csv', RULES, KEY, 'verified_write']
    require(
        len({tuple(r[:3]) for r in prior}) == len(prior)
        and tuple(added[:3]) not in {tuple(r[:3]) for r in prior},
        '收据冲突',
    )
    writes = changes['writes']
    require(
        len(writes) == 2039
        and len({w['key'] for w in writes}) == 2039
        and KEY not in {w['key'] for w in writes},
        '首遍记录冲突',
    )
    after_table = rule_rows(result)
    for witness in writes:
        value = next(csv.reader(io.StringIO(witness['after'], newline=''), strict=True))
        require(len(value) == 1, '首遍记录格式异常')
        expected = value[0].replace('\r\n', '\n').replace('\r', '\n')
        require(
            all(
                t[witness['id']][witness['field']] == expected
                for t in (tables[3], after_table)
            ),
            '首遍写入未保留',
        )
    out.mkdir()
    candidate = out / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        result.encode('utf-8', 'surrogateescape')
    )
    copied = files(candidate / 'overlay')
    require(
        len(overlay_files) == len(copied) == 674
        and copied.keys() == overlay_files.keys(),
        '文件集合漂移',
    )
    require(
        [k for k in copied if copied[k].read_bytes() != overlay_files[k].read_bytes()]
        == [RULES],
        '文件差分异常',
    )
    write(candidate / 'verified-mapped.json', prior + [added])
    write(candidate / 'result.json', [added])
    shutil.copyfile(changes_path, candidate / 'changes.json')
    require(
        (candidate / 'changes.json').read_bytes() == changes_path.read_bytes(),
        '首遍历史变化',
    )
    (out / 'sites.tsv').write_text(f'{RID}\ttext\n', encoding='utf-8')
    cls = out / 'classes'
    cls.mkdir()
    cp = os.pathsep.join(
        map(
            str,
            [
                *reviewed,
                *(p for p in core.glob('*.jar') if p.name not in reviewed_names),
            ],
        )
    )
    src = ROOT / 'para_tranz/temporary_scripts'

    def run(command, name):
        with (out / name).open('w', encoding='utf-8') as log:
            subprocess.run(
                [str(x) for x in command],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )

    run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-cp',
            cp,
            '-d',
            cls,
            src / 'VerifyAddTextSmall.java',
            src / 'VerifyRc9DisplayBodyReadback.java',
        ],
        'compile.log',
    )
    (out / 'log4j.properties').write_text(
        'log4j.rootLogger=WARN, console\n'
        'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.console.layout.ConversionPattern=%p %m%n',
        encoding='utf-8',
    )
    run(
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            '-Dlog4j.configuration=' + (out / 'log4j.properties').as_uri(),
            '-cp',
            str(cls) + os.pathsep + cp,
            'VerifyRc9DisplayBodyReadback',
            physical,
            candidate / 'overlay' / RULES,
            out / 'sites.tsv',
            jars / 'starfarer_obf.jar',
            out / 'scratch',
        ],
        'native-readback.log',
    )
    log = (out / 'native-readback.log').read_text(encoding='utf-8')
    require(
        not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', log)
        and '10627 rule IDs; exactly 1 text changes.' in log,
        '原生回读日志异常',
    )
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    with (out / 'audit.log').open('w', encoding='utf-8') as log_file:
        subprocess.run(
            [
                sys.executable,
                '-X',
                'utf8',
                '-m',
                'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
                '--inventory',
                str(inventory),
                '--layer',
                str(candidate),
                '--stock',
                str(stock),
                '--output',
                str(out / 'audit-verified'),
            ],
            cwd=ROOT,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            check=True,
        )
    verified = read(out / 'audit-verified/mapped-dispositions.json')
    expected = json.loads(json.dumps(mapped))
    expected[NUMBER]['resolution'] = {
        'status': 'verified_write',
        'target': ['csv', RULES, KEY],
        'additional_targets': [],
    }
    require(verified == expected, '正式对账差分异常')
    require(
        anchors(ptr, use_pointer) == start
        and files(layer / 'overlay').keys() == overlay_files.keys()
        and set(core.glob('*.jar')) == core_jars
        and all(
            hashlib.sha256(p.read_bytes()).digest() == h
            for p, h in fingerprints.items()
        ),
        '输入或指针漂移',
    )
    write(
        out / 'evidence.json',
        {
            'anchors': [str(p) for p in start],
            'stock': str(stock),
            'row': NUMBER,
            'key': KEY,
            'files': len(copied),
            'firstpass_writes': len(writes),
            'canonical_rows': len(canonical),
            'changed_dispositions': 1,
        },
    )
    (out / 'SUCCESS').write_text('All gates passed.\n', encoding='utf-8')
    print(f'PASS 1 field, 674 files, 17847 rows, 2039 historical writes: {out}')


if __name__ == '__main__':
    main()

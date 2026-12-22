import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    check_options,
    check_rule_text,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    read_rules_file,
    rule_csv_token,
)
from para_tranz.utils.mapping import CsvMapItem

REPO = Path(__file__).resolve().parents[2]
TEMP = Path(os.environ['TEMP']).resolve()
COORD = Path(__file__).resolve().parent / 'rc9_firstpass'
FIELDS = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')
ITEM = CsvMapItem('csv', RULES, 'id', ['text', 'options'])
KEY = re.compile(r'rules\.csv#([^$\t\r\n]+)\$(text|options)\Z')


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def jread(path):
    return json.loads(path.read_text(encoding='utf-8'))


def jwrite(path, val):
    path.write_text(
        json.dumps(val, ensure_ascii=True, indent=2) + '\n', encoding='utf-8'
    )


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def pointer(path):
    return Path(path.read_text(encoding='utf-8-sig').strip()).resolve(strict=True)


def anchors(ptr, use_pointer):
    layer = pointer(ptr / 'checked-data-layer-pointer.txt')
    audit = pointer(ptr / 'checked-data-audit-pointer.txt')
    use = pointer(use_pointer)
    formal = pointer(use / 'latest-formal-v3-replay.txt')
    return layer, audit, use, formal / 'reviewed'


def table(path, names):
    with path.open(encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f, delimiter='\t', strict=True)
        require(r.fieldnames == names, f'{path}: 列名不符')
        rows = list(r)
        require(
            all(
                None not in row and all(v is not None for v in row.values())
                for row in rows
            ),
            f'{path}: 列数不符',
        )
        return rows


EXCEPTIONS = {
    710,
    817,
    2095,
    2783,
    11491,
    11494,
    11496,
    11599,
    11612,
    12656,
    13067,
    13076,
    13078,
}
TOKENS = re.compile(
    r'\$[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*|\\.|%[A-Za-z]|\[[^\]\r\n]*\]|[\[\]{}<>^()]'
)


def markers(a, b):
    return Counter(TOKENS.findall(a)) == Counter(TOKENS.findall(b)) and Counter(
        re.findall(r'\d+\s*(?:%|percent\b)', a, re.I)[i]
        .replace(' percent', '%')
        .replace(' ', '')
        for i in range(len(re.findall(r'\d+\s*(?:%|percent\b)', a, re.I)))
    ) == Counter(
        x.replace(' percent', '%').replace(' ', '')
        for x in re.findall(r'\d+\s*(?:%|percent\b)', b, re.I)
    )


def batch_guard(before, after, field):
    if field == 'options':
        a, b = before.split('\n'), after.split('\n')
        if len(a) != len(b):
            return '行数变化'
        for x, y in zip(a, b, strict=True):
            if x.lstrip().startswith('#') or not x.strip():
                if x != y:
                    return '注释变化'
                continue
            s, t = x.split(':'), y.split(':')
            if (
                len(s) not in (2, 3)
                or len(s) != len(t)
                or s[:-1] != t[:-1]
                or not s[-1].strip()
                or not t[-1].strip()
            ):
                return '字段结构变化'
            if not markers(s[-1], t[-1]):
                return '标记变化'
    else:
        a, b = rule_text_alternatives(before), rule_text_alternatives(after)
        if len(a) != len(b) or any(
            not z.strip() or 'OR' in z.split('\n') for z in (*a, *b)
        ):
            return 'OR 结构变化'
        if any(not markers(x, y) for x, y in zip(a, b, strict=True)):
            return '标记变化'
    return None


def validate_and_patch(base, stock, old, legacy, records, decisions):
    sites, stocksites, oldsites, locsites = [
        csv_sites(x, RULES, ITEM) for x in (base, stock, old, legacy)
    ]
    edits = []
    writes = []
    held = []
    for n, row in sorted(records.items()):
        dec = decisions[n]
        key = row['key']
        action = dec['action']
        require(
            dec['key'] == key
            and action in ('write', 'hold')
            and bool(dec['reason'].strip()),
            f'{n}: 决策无效',
        )
        if action == 'hold':
            require(dec['translation_json'] == '', f'{n}: hold 值非空')
            held.append((n, key, dec['reason']))
            continue
        m = KEY.fullmatch(key)
        if m is None:
            raise ValueError(f'{n}: 字段或来源不准入')
        require(
            m is not None and row['kind'] == 'csv' and row['path'] == RULES,
            f'{n}: 字段或来源不准入',
        )
        require(
            row['source'] == row['target'] and row['resolution']['status'] == 'pending',
            f'{n}: 原文或 pending 漂移',
        )
        value = json.loads(dec['translation_json'])
        require(
            isinstance(value, str)
            and value == row['translation']
            and value != row['source'],
            f'{n}: 旧译不符或无差异',
        )
        require(
            all(key in s for s in (sites, stocksites, oldsites, locsites)),
            f'{n}: 缺少字段',
        )
        current, fresh, previous, translated = (
            normalize(s[key].value) for s in (sites, stocksites, oldsites, locsites)
        )
        require(
            current == fresh == previous == row['source'] and translated == value,
            f'{n}: 文件原文、基底或旧译不符',
        )
        error = (
            batch_guard(fresh, value, m[2])
            if n in EXCEPTIONS
            else (
                check_options(fresh, value)
                if m[2] == 'options'
                else check_rule_text(fresh, value)
            )
        )
        require(not error, f'{n}: 显示结构不符: {error}')
        site = sites[key]
        before = base[site.start : site.end]
        after = rule_csv_token(before, site.value, value)
        edits.append((site, after))
        writes.append(
            dict(
                audit_row_zero_based=n,
                key=key,
                field=m[2],
                id=m[1],
                reason=dec['reason'],
                before=before,
                after=after,
            )
        )
    result = splice(base, edits)
    aftersites = csv_sites(result, RULES, ITEM)
    require(sites.keys() == aftersites.keys(), '字段键变化')
    changed = {
        k for k in sites if normalize(sites[k].value) != normalize(aftersites[k].value)
    }
    require(changed == {x['key'] for x in writes}, '字段差异不等于写入清单')
    require(
        splice(result, [(aftersites[x['key']], x['before']) for x in writes]) == base,
        '还原后字节不符',
    )
    return result, writes, held


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--decisions', nargs=3, required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--pointers', required=True, type=Path)
    p.add_argument('--use-pointer', required=True, type=Path)
    p.add_argument('--core', required=True, type=Path)
    p.add_argument('--java', required=True, type=Path)
    args = p.parse_args()
    output = args.output.resolve()
    require(
        output.is_relative_to(TEMP) and not output.exists(),
        '输出必须是 TEMP 下尚不存在的目录',
    )
    start = anchors(args.pointers, args.use_pointer)
    layer, audit, use, jars = start
    canonical = jread(use / 'data-inventory-checked/data-audit.json')
    mapped = jread(audit / 'mapped-dispositions.json')
    require(len(canonical) == len(mapped) == 17847, '账行数漂移')
    require(
        all(
            [row.get(f) for f in FIELDS] == src
            for row, src in zip(mapped, canonical, strict=True)
        ),
        '权威账七字段或顺序漂移',
    )
    input_names = ['body-2589.tsv', 'options-219.tsv', 'remainder-733.tsv']
    records = {}
    decisions = {}
    for filename, decision_path, count in zip(
        input_names, args.decisions, (2589, 219, 733), strict=True
    ):
        original = table(
            COORD / filename,
            [
                'audit_row_zero_based',
                'kind',
                'path',
                'key',
                'status',
                'committed_evidence_refs',
                'dispatch_group',
            ],
        )
        supplied = table(
            decision_path,
            ['audit_row_zero_based', 'key', 'action', 'reason', 'translation_json'],
        )
        require(len(original) == len(supplied) == count, f'{filename}: 数量不符')
        local = {}
        for r in original:
            n = int(r['audit_row_zero_based'])
            require(n not in records and 0 <= n < len(mapped), f'{n}: 重复或越界')
            row = mapped[n]
            require(
                all(r[f] == row[f] for f in ('kind', 'path', 'key', 'status'))
                and row['path'] == RULES
                and row['resolution']['status'] == 'pending',
                f'{n}: 清单锚点漂移',
            )
            records[n] = row
            local[n] = r
        for d in supplied:
            n = int(d['audit_row_zero_based'])
            require(n in local and n not in decisions, f'{n}: 决策重复或不属于该分组')
            decisions[n] = d
        require(set(local) <= set(decisions), f'{filename}: 决策不完整')
    pending = {
        i
        for i, r in enumerate(mapped)
        if r['path'] == RULES and r['resolution']['status'] == 'pending'
    }
    require(
        set(records) == pending and len(records) == 3541,
        f'pending 覆盖不符 {len(pending)}',
    )
    changes = jread(layer / 'changes.json')
    stock = Path(changes['stock'])
    basepath = layer / 'overlay' / RULES
    overlay_files = {x for x in (layer / 'overlay').rglob('*') if x.is_file()}
    jar_files = set(jars.glob('*.jar'))
    core_jars = set(args.core.glob('*.jar'))
    guarded = [
        args.use_pointer,
        args.pointers / 'checked-data-layer-pointer.txt',
        args.pointers / 'checked-data-audit-pointer.txt',
        use / 'latest-formal-v3-replay.txt',
        use / 'data-inventory-checked/data-audit.json',
        audit / 'mapped-dispositions.json',
        layer / 'verified-mapped.json',
        layer / 'changes.json',
        stock,
        REPO / 'original' / RULES,
        REPO / 'localization' / RULES,
        *args.decisions,
        *[COORD / n for n in input_names],
        *overlay_files,
        *jar_files,
        *core_jars,
        args.java,
        *[
            Path(filename)
            for module in tuple(sys.modules.values())
            if (filename := getattr(module, '__file__', None)) is not None
            and Path(filename).is_relative_to(REPO)
            and Path(filename).is_file()
        ],
        REPO / 'para_tranz/temporary_scripts/VerifyAddTextSmall.java',
        REPO / 'para_tranz/temporary_scripts/VerifyRc9DisplayBodyReadback.java',
    ]
    stock_jar = stock.resolve().parents[2] / 'starfarer.api.jar'
    if stock_jar.is_file():
        guarded.append(stock_jar)
    fingerprint = {p: digest(p) for p in guarded}
    require(
        jread(use / 'data-inventory-checked/data-audit.json') == canonical
        and jread(audit / 'mapped-dispositions.json') == mapped
        and Path(jread(layer / 'changes.json')['stock']) == stock,
        '读取期间账或原版路径漂移',
    )
    for path, name in zip(args.decisions, input_names, strict=True):
        rows = table(
            COORD / name,
            [
                'audit_row_zero_based',
                'kind',
                'path',
                'key',
                'status',
                'committed_evidence_refs',
                'dispatch_group',
            ],
        )
        indices = {int(r['audit_row_zero_based']) for r in rows}
        require(
            all(
                n in records
                and all(
                    r[f] == records[n][f] for f in ('kind', 'path', 'key', 'status')
                )
                for r in rows
                for n in [int(r['audit_row_zero_based'])]
            ),
            '读取期间清单漂移',
        )
        reread = table(
            path,
            ['audit_row_zero_based', 'key', 'action', 'reason', 'translation_json'],
        )
        require(
            {int(d['audit_row_zero_based']): d for d in reread}
            == {n: decisions[n] for n in indices}
            and len(reread) == len(indices),
            '读取期间决策漂移',
        )
    base, fresh, old, legacy = map(
        read_rules_file,
        (basepath, stock, REPO / 'original' / RULES, REPO / 'localization' / RULES),
    )
    result, writes, held = validate_and_patch(
        base, fresh, old, legacy, records, decisions
    )
    require(writes, '无写入：原生验证器不接受空清单')
    require(anchors(args.pointers, args.use_pointer) == start, '运行中指针漂移')
    output.mkdir()
    outoverlay = output / 'overlay'
    shutil.copytree(layer / 'overlay', outoverlay)
    paths = [x.relative_to(outoverlay) for x in outoverlay.rglob('*') if x.is_file()]
    require(
        len(paths) == 674 and Path(RULES) in paths,
        f'overlay 文件数量漂移: {len(paths)}',
    )
    (outoverlay / RULES).write_bytes(result.encode('utf-8', 'surrogateescape'))
    require(
        all(
            (outoverlay / x).read_bytes() == (layer / 'overlay' / x).read_bytes()
            for x in paths
            if x != Path(RULES)
        ),
        '非规则文件发生变化',
    )
    receipts = [['csv', RULES, x['key'], 'verified_write'] for x in writes]
    jwrite(output / 'result.json', receipts)
    jwrite(
        output / 'changes.json',
        {
            'anchors': [str(x) for x in start],
            'stock': str(stock),
            'writes': writes,
            'held': held,
        },
    )
    prior = jread(layer / 'verified-mapped.json')
    require(len({tuple(x[:3]) for x in prior}) == len(prior), '已有收据重复')
    require(
        not ({tuple(x[:3]) for x in prior} & {tuple(x[:3]) for x in receipts}),
        '覆盖已有收据',
    )
    jwrite(output / 'verified-mapped.json', prior + receipts)
    revised = json.loads(json.dumps(mapped))
    for x in writes:
        row = revised[x['audit_row_zero_based']]
        row['resolution'] = {
            'status': 'verified_write',
            'target': ['csv', RULES, x['key']],
            'additional_targets': [],
        }
    require(
        sum(a != b for a, b in zip(mapped, revised, strict=True)) == len(writes),
        '账差异数量不符',
    )
    jwrite(output / 'mapped-dispositions.json', revised)
    (output / 'readback-manifest.tsv').write_text(
        ''.join(f'{x["id"]}\t{x["field"]}\n' for x in writes),
        encoding='utf-8',
        newline='\n',
    )
    with (output / 'decisions-sorted.tsv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                'audit_row_zero_based',
                'key',
                'action',
                'reason',
                'translation_json',
            ],
            delimiter='\t',
            lineterminator='\n',
        )
        w.writeheader()
        w.writerows(decisions[n] for n in sorted(decisions))
    jwrite(
        output / 'summary.json',
        {
            'pending': len(records),
            'writes': len(writes),
            'holds': len(held),
            'hold_reasons': dict(Counter(x[2] for x in held)),
            'files': len(paths),
            'unchanged_files': len(paths) - 1,
        },
    )
    cp = os.pathsep.join(
        str(x)
        for x in [
            *sorted(jars.glob('*.jar')),
            *[
                p
                for p in sorted(args.core.glob('*.jar'))
                if not (jars / p.name).exists()
            ],
        ]
    )
    cls = output / 'classes'
    cls.mkdir()
    java = args.java

    def run(cmd, log):
        with (output / log).open('w', encoding='utf-8', newline='') as f:
            r = subprocess.run(
                [str(x) for x in cmd],
                cwd=output,
                stdout=f,
                stderr=subprocess.STDOUT,
                encoding='utf-8',
                errors='replace',
            )
        require(r.returncode == 0, f'{log}: 失败，退出码 {r.returncode}')

    src = REPO / 'para_tranz/temporary_scripts'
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
    (output / 'log4j.properties').write_text(
        'log4j.rootLogger=WARN, console\n'
        'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.console.layout.ConversionPattern=%p %m%n\n',
        encoding='utf-8',
    )
    run(
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            '-cp',
            str(cls) + os.pathsep + cp,
            'VerifyRc9DisplayBodyReadback',
            basepath,
            outoverlay / RULES,
            output / 'readback-manifest.tsv',
            jars / 'starfarer_obf.jar',
            output / 'scratch',
        ],
        'native-readback.log',
    )
    os.environ['PYTHONPATH'] = str(REPO) + os.pathsep + os.environ.get('PYTHONPATH', '')
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    run(
        [
            sys.executable,
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
            '--inventory',
            use / 'data-inventory-checked/data-audit.json',
            '--layer',
            output,
            '--stock',
            stock,
            '--output',
            output / 'audit-verified',
        ],
        'audit.log',
    )
    verified = jread(output / 'audit-verified/mapped-dispositions.json')
    require(verified == revised, '可信对账结果与按原序候选账不一致')
    require(
        anchors(args.pointers, args.use_pointer) == start
        and {x for x in (layer / 'overlay').rglob('*') if x.is_file()} == overlay_files
        and set(jars.glob('*.jar')) == jar_files
        and set(args.core.glob('*.jar')) == core_jars
        and all(digest(p) == v for p, v in fingerprint.items()),
        '完成前输入或指针漂移，结果不可使用',
    )
    (output / 'SUCCESS').write_text('All checks passed.\n', encoding='utf-8')
    print(f'PASS: {len(writes)} writes, {len(held)} holds; {output}')


if __name__ == '__main__':
    main()

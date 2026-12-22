"""Verify anchors, fingerprints, audit diff, and optional native traces."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_nonrule_followup import require
from para_tranz.temporary_scripts.rule_firstpass_rc9 import anchors

HERE = Path(__file__).resolve().parent
WARN_RE = re.compile(
    r'^WARNING: variable \[\$[^\]]+\] only used once; rule id: \[[^\]]+\]$'
)
ERROR_RE = re.compile(r'(?i)\b(error|exception)\b|^WARN\b')


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def _site_count(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding='utf-8').splitlines() if line)


def _check_gate_log(mode: str) -> Counter[str]:
    lines = (HERE / f'gate-{mode}.log').read_text(encoding='utf-8-sig').splitlines()
    require(
        bool(lines)
        and lines[-1].startswith(f'PASS VerifyLppVolturnShrineRc9 [{mode}]: '),
        f'gate-{mode}.log 未通过',
    )
    warns: list[str] = []
    for line in lines:
        if WARN_RE.match(line):
            warns.append(line)
            continue
        require(
            not ERROR_RE.search(line) and 'WARN' not in line,
            f'gate-{mode} 异常日志：{line}',
        )
    return Counter(warns)


def _check_readback_log(name: str, expected_count: int) -> None:
    text = (HERE / name).read_text(encoding='utf-8-sig')
    wanted = (
        'PASS RC9 patched merger readback: 10627 rule IDs; '
        f'exactly {expected_count} display field changes.'
    )
    require(text.count(wanted) == 1, f'{name} 缺少预期原生读回结果：{wanted}')
    for line in text.splitlines():
        require(
            not ERROR_RE.search(line) and 'WARN' not in line,
            f'{name} 异常日志：{line}',
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--skip-native',
        action='store_true',
        help='跳过 trace-baseline/trace-candidate 原生轨迹比对',
    )
    args = parser.parse_args()

    refs = _read_json(HERE / 'anchors.json')
    temp = Path(os.environ['TEMP'])
    ptr_layer, ptr_audit, ptr_use, ptr_reviewed = anchors(
        temp / 'starsector-rc9-remaining-data-f531f795',
        temp / 'starsector-rc9-current-use-audit.txt',
    )
    if refs.get('explicit_baseline'):
        require(
            (ptr_use, ptr_reviewed) == (Path(refs['use']), Path(refs['reviewed'])),
            '运行期间 use/reviewed 指针发生漂移',
        )
    else:
        expected_start = (
            Path(refs['layer']),
            Path(refs['audit']),
            Path(refs['use']),
            Path(refs['reviewed']),
        )
        require(
            (ptr_layer, ptr_audit, ptr_use, ptr_reviewed) == expected_start,
            '运行期间指针发生漂移',
        )
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    require(head == refs['head'], '运行期间仓库 HEAD 发生漂移')

    fingerprints = _read_json(HERE / 'fingerprints.json')
    changed = [
        p
        for p, digest in fingerprints.items()
        if not Path(p).is_file()
        or hashlib.sha256(Path(p).read_bytes()).hexdigest() != digest
    ]
    require(not changed, f'输入文件发生变化：{changed}')

    before = _read_json(Path(refs['audit']) / 'mapped-dispositions.json')
    after = _read_json(HERE / 'audit-simulated/mapped-dispositions.json')
    changed_rows = [
        i for i, (x, y) in enumerate(zip(before, after, strict=True)) if x != y
    ]
    require(changed_rows == [1736, 1737], f'审计差分超出 1736/1737：{changed_rows}')
    for row in changed_rows:
        require(
            after[row]['resolution']['status'] == 'verified_write',
            f'{row} 审计状态应为 verified_write',
        )
    require(
        after[1738]['resolution']['status'] == 'pending',
        '1738 必须保持 pending',
    )

    if not args.skip_native:
        stock_trace = _read_json(HERE / 'trace-stock.json')
        base_trace = _read_json(HERE / 'trace-baseline.json')
        cand_trace = _read_json(HERE / 'trace-candidate.json')
        require(stock_trace == base_trace, 'stock 与 baseline 原生控制轨迹不一致')
        en = 'Take a shuttle to visit the Luddic shrine'
        zh = '乘坐穿梭机前去拜访卢德圣地'
        deltas = [(x, y) for x, y in zip(base_trace, cand_trace, strict=True) if x != y]
        require(
            len(deltas) == 2 and all(x.replace(en, zh) == y for x, y in deltas),
            '原生控制轨迹出现预期外差异',
        )
        warn_sets = [_check_gate_log(m) for m in ('stock', 'baseline', 'candidate')]
        counts = [sum(w.values()) for w in warn_sets]
        require(
            warn_sets[0] == warn_sets[1] == warn_sets[2] and counts[0] == 502,
            f'三端加载期 WARN 多重集不一致或数量非 502：{counts}',
        )
        _check_readback_log('native-readback.log', 2)
        _check_readback_log(
            'native-stock-baseline.log', _site_count(HERE / 'stock-baseline-sites.tsv')
        )
        _check_readback_log(
            'native-stock-candidate.log',
            _site_count(HERE / 'stock-candidate-sites.tsv'),
        )
        print('trace changes', len(deltas), deltas)
        stock_disp = _read_json(HERE / 'trace-stock.json.displays.json')
        base_disp = _read_json(HERE / 'trace-baseline.json.displays.json')
        cand_disp = _read_json(HERE / 'trace-candidate.json.displays.json')
        require(
            stock_disp.keys() == base_disp.keys() == cand_disp.keys(),
            '三端捕获显示键集合不一致',
        )
        disp_deltas = [
            (k, base_disp.get(k), cand_disp.get(k))
            for k in sorted(base_disp.keys() | cand_disp.keys())
            if base_disp.get(k) != cand_disp.get(k)
        ]
        require(
            [k for k, _, _ in disp_deltas]
            == [
                'lppVolturnShrineOption$options',
                'lppVolturnShrineOptionAgain$options',
            ],
            f'捕获显示差分键异常：{disp_deltas}',
        )
        print('display deltas', disp_deltas)

    (HERE / 'anchors-end.json').write_text(
        json.dumps(refs, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print(
        f'PASS end anchors {len(fingerprints)} inputs; audit differences {changed_rows}'
    )


if __name__ == '__main__':
    main()

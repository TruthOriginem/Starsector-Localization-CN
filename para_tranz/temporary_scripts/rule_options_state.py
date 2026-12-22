"""Replay seven reviewed RC9 stateful option cells after the 31 contextual ones."""

import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import (
    OPTION_ID,
    check_options,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_context31 import read_context_manifest
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_option_manifest,
    read_rules_file,
    rules_file,
    write_batch,
)

MANIFEST = Path(__file__).with_name('rule_options_state_rc9.tsv')
WITNESSES = Path(__file__).with_name('rule_options_state_rc9.json')
TARGETS = frozenset(
    {
        'GS_ADVENTURERS_cont2Sel',
        'GS_ACADEMY_cont7Sel',
        'StrandedInDeepSpace2',
        'gateHaulerStart4',
        'greetingDiktatHostileStronger',
        'defaultJaspisGreeting',
        'anhDiktatPatrolGreeting',
    }
)
REQUIRED_TAILS = {
    'GHCheckCanDeploy',
    'gh_deployGateSel',
    'gh_deployConfirmSel',
    'StrandedInDeepSpace3c',
    'sal_defenders',
    'sal_showRatingAndCost',
    'sal_optionLeave',
    'convEnd',
    'convEndPolite',
    'anhDiktatPatrolStall2',
    'anhDiktatPatrolBluffEnd',
    'anhDiktatPatrolHostileEnd',
}
DIRECT = re.compile(r'^\s*\$option\s*==\s*([A-Za-z0-9_]+)(?:\s|$)')
LABEL_MARKS = re.compile(r'["()]')


@dataclass(frozen=True)
class Witness:
    trigger: str
    conditions: str
    script: str
    selectors: list[str]
    localized_script: str | None = None


@dataclass(frozen=True)
class Proof:
    direct: dict[str, list[str]]
    witnesses: dict[str, Witness]


def option_selectors(cell: str) -> list[str]:
    # Keep exact priority (including explicit zero), action ID and line order.
    return [line.rsplit(':', 1)[0] for line in cell.split('\n') if line]


def read_proof(path: Path = WITNESSES) -> Proof:
    payload = json.loads(path.read_text(encoding='utf-8'))
    # Compact rows: trigger, condition block, script block, ordered selectors,
    # and optionally an already-approved localized script variant.
    witnesses = {rid: Witness(*row) for rid, row in payload['witnesses'].items()}
    if missing := (TARGETS | REQUIRED_TAILS) - witnesses.keys():
        raise ReviewRequired(f'状态选项证据缺少规则：{", ".join(sorted(missing))}')
    return Proof(payload['direct'], witnesses)


def read_state_manifest(path: Path = MANIFEST, *, proof: Proof) -> list[Approval]:
    approvals = read_option_manifest(path)
    if {a.rule_id for a in approvals} != TARGETS:
        raise ReviewRequired('状态选项清单须恰好包含批准的 7 个规则 ID')
    actions = []
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        witness = proof.witnesses.get(a.rule_id)
        if witness is None or option_selectors(a.source) != witness.selectors:
            raise ReviewRequired(f'{a.key}：选项动作 ID、优先级或顺序偏离已核查路径')
        for old, new in zip(
            a.source.split('\n'), a.translation.split('\n'), strict=True
        ):
            prefix, _, src = old.rpartition(':')
            _, _, dst = new.rpartition(':')
            action = prefix.rsplit(':', 1)[-1]
            if (
                not OPTION_ID.fullmatch(action)
                or src == dst
                or any(label != label.strip(' \t') for label in (src, dst))
                or LABEL_MARKS.findall(src) != LABEL_MARKS.findall(dst)
            ):
                raise ReviewRequired(
                    f'{a.key}：标签未改变，或动作 ID、首尾空白、标记异常'
                )
            actions.append(action)
    if len(actions) != 17 or set(actions) != proof.direct.keys():
        raise ReviewRequired('状态选项与 17 个标签的后继清单不符')
    return approvals


def direct_routes(
    rows: dict[str, dict[str, str]], actions: set[str]
) -> dict[str, list[str]]:
    result: dict[str, set[str]] = {action: set() for action in actions}
    for rid, row in rows.items():
        if row['trigger'] != 'DialogOptionSelected':
            continue
        for line in row['conditions'].split('\n'):
            if (m := DIRECT.match(line)) and m[1] in result:
                result[m[1]].add(rid)
    return {action: sorted(targets) for action, targets in result.items()}


def verify_state_routes(stock: str, baseline: str, proof: Proof) -> None:
    stock_rows, base_rows = rule_rows(stock), rule_rows(baseline)
    for kind, rows in (('RC9 原版', stock_rows), ('基底', base_rows)):
        for rid, w in proof.witnesses.items():
            row = rows.get(rid)
            allowed_scripts = {w.script}
            if kind == '基底' and w.localized_script is not None:
                allowed_scripts.add(w.localized_script)
            if (
                row is None
                or (row['trigger'], row['conditions']) != (w.trigger, w.conditions)
                or row['script'] not in allowed_scripts
                or option_selectors(row['options']) != w.selectors
            ):
                raise ReviewRequired(f'{kind} {rid}：关键条件、脚本或后继选项偏离证据')
        for action, targets in direct_routes(rows, set(proof.direct)).items():
            if not targets or targets != proof.direct[action]:
                raise ReviewRequired(f'{kind} {action}：直接后继规则集合发生变化')
        if rows['sal_optionLeave']['options'] != '100:defaultLeave:$salvageLeaveText':
            raise ReviewRequired(f'{kind} sal_optionLeave：打捞离开选项的动态词条改变')
    # Compare control fields of the extra direct salvage routes without storing
    # a second full snapshot of their rules or narrative text.
    for rid in {
        r for targets in proof.direct.values() for r in targets
    } - proof.witnesses.keys():
        a, b = stock_rows[rid], base_rows[rid]
        if any(
            a[field] != b[field] for field in ('trigger', 'conditions', 'script')
        ) or (option_selectors(a['options']) != option_selectors(b['options'])):
            raise ReviewRequired(f'基底 {rid}：直接后继的控制字段发生变化')


def write_state_batch(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    proof = read_proof()
    approvals = read_state_manifest(proof=proof)
    baseline = rules_file(baseline).resolve()
    raw_base = read_rules_file(baseline)
    context = read_context_manifest()
    base_rows = rule_rows(raw_base)
    for a in context:
        if base_rows.get(a.rule_id, {}).get('options') != a.translation:
            raise ReviewRequired(f'{a.key}：请先回放完整的 31 条剧情选项层')
    verify_state_routes(read_rules_file(stock), raw_base, proof)
    return write_batch(baseline, stock, output, approvals=approvals)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='含剧情层的基底或 rules.csv'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = cli.parse_args()
    try:
        written, already = write_state_batch(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条')
    print(args.output.resolve() / 'overlay' / RULES)


if __name__ == '__main__':
    main()

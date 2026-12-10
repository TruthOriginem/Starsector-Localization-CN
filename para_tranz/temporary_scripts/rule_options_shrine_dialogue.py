"""Replay the reviewed RC9 shrine entrances and dialogue labels over layer 13,454."""

import argparse
import csv
import json
from dataclasses import dataclass, replace
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import check_options, rule_rows
from para_tranz.temporary_scripts.rule_options_changed_source import published_actions
from para_tranz.temporary_scripts.rule_options_first_batch import (
    read_option_manifest,
    read_rules_file,
)
from para_tranz.temporary_scripts.rule_options_same_source import (
    Batch,
    verify_controls,
    write_layer,
)
from para_tranz.temporary_scripts.rule_options_transaction import (
    Witness,
    option_selectors,
)

BASE_SIZE = 13_454
BASE_RULES = {'options': 5154, 'text': 3062, 'script': 150}
MANIFEST = Path(__file__).with_name('rule_options_shrine_dialogue_rc9.tsv')
WITNESS = Path(__file__).with_name('rule_options_shrine_dialogue_rc9.json')
BAIRD_RECEIVER = 'bairdIntroArchive1'
ZGR_OTHER = 'ZGRtalkPostGADHOimplyOpt'
ZGR_ACTION = 'ZGR_postGADHOimply1'
OTHER_PUBLISHERS = {
    ZGR_ACTION: ZGR_OTHER,
    'bairdIntro_archive': 'bairdIntro_archiveCheckOutro2',
    'bairdIntro_scylla': 'bairdIntro_archiveCheckOutro1',
}
TARGETS = {
    'lppGileadShrineVisitOption': ['21:lpp_gileadShrineVisitStart'],
    'lppGileadPilgrimageEndOption': ['21:lpp_gileadShrineVisitStart'],
    'lppJangalaVisitOptionCheckMission': ['21:lpp_jangalaVisitStart'],
    'lppJangalaVisitOptionCheckRevisit': ['21:lpp_jangalaVisitStart'],
    'lppJangalaVisitOptionCheckProtest': ['21:lpp_jangalaVisitStart'],
    'BFFIapRaidOutro7': ['bffi_mpRaidOutro8'],
    'gaATGcontactYaribay1': ['gaATG_contactYaribay2a', 'gaATG_contactYaribay2b'],
    'ZGRpostGADHOconfrontStart': [ZGR_ACTION],
    'bairdIntro7': ['bairdIntro_archive', 'bairdIntro_scylla'],
}


@dataclass(frozen=True)
class ShrineDialogueBatch:
    batch: Batch
    gilead_buckets: dict[str, list[str]]
    anchors: dict[str, str]
    baird: Witness
    baird_layer_script: str
    # The other ZGR publisher reuses the ID for a different line and keeps its own text.
    zgr_stock_options: str
    zgr_layer_options: str


def read_batch(
    manifest: Path = MANIFEST, witness: Path = WITNESS
) -> ShrineDialogueBatch:
    approvals = read_option_manifest(manifest)
    data = json.loads(witness.read_text(encoding='utf-8'))
    controls = {rid: Witness(*row) for rid, row in data['controls'].items()}
    routes, buckets = data['routes'], data['gilead_buckets']
    actions = {s.rsplit(':', 1)[-1] for sels in TARGETS.values() for s in sels}
    if (
        {a.rule_id for a in approvals} != TARGETS.keys()
        or routes.keys() != actions
        or buckets.keys() != {'LPPGileadDescriptionOrbit', 'LPPGileadDescriptionOrbit2'}
        or set(controls)
        != TARGETS.keys()
        | set(OTHER_PUBLISHERS.values())
        | {rid for group in (*routes.values(), *buckets.values()) for rid in group}
        or BAIRD_RECEIVER not in controls
        or any(
            not ids or len(ids) != len(set(ids))
            for ids in (*routes.values(), *buckets.values())
        )
    ):
        raise ReviewRequired('圣地与对话批次的白名单或派发证据不符')
    for a in approvals:
        if error := check_options(a.source, a.translation):
            raise ReviewRequired(f'{a.key}：{error}')
        src, dst = a.source.split('\n'), a.translation.split('\n')
        if (
            src != a.source.splitlines()
            or dst != a.translation.splitlines()
            or len(src) != len(TARGETS[a.rule_id])
            or option_selectors(a.source) != TARGETS[a.rule_id]
            or controls[a.rule_id].selectors != TARGETS[a.rule_id]
            or any(old == new for old, new in zip(src, dst, strict=True))
        ):
            raise ReviewRequired(f'{a.key}：动作、优先级、顺序或标签边界变化')
        for old_line, new_line in zip(src, dst, strict=True):
            old, new = (line.rsplit(':', 1)[1] for line in (old_line, new_line))
            if (
                old != old.strip()
                or new != new.strip()
                or old.startswith('"') != new.startswith('"')
                or old.endswith('"') != new.endswith('"')
                or old.count('"') != new.count('"')
                or set('‘’“”') & set(new)
            ):
                raise ReviewRequired(f'{a.key}：标签边缘空白或引号变化')
    baird = controls.pop(BAIRD_RECEIVER)
    return ShrineDialogueBatch(
        Batch(
            approvals, controls, routes, {'lptOfferTextBarRich': data['tartessus_held']}
        ),
        buckets,
        data['stock_text_anchors'],
        baird,
        data['existing_baird_script'],
        *data['zgr_other_publisher_options'],
    )


def verify_routes(
    rows: dict[str, dict[str, str]], plan: ShrineDialogueBatch, *, stock: bool
) -> None:
    verify_controls(rows, plan.batch, stock=stock)
    # This pre-existing translation changes only the AddTextSmall literal.
    baird = plan.baird if stock else replace(plan.baird, script=plan.baird_layer_script)
    verify_controls(rows, Batch([], {BAIRD_RECEIVER: baird}, {}, {}), stock=stock)
    for trigger, expected in plan.gilead_buckets.items():
        if [rid for rid, row in rows.items() if row['trigger'] == trigger] != expected:
            raise ReviewRequired(f'{trigger}：Gilead 后继触发桶成员或顺序变化')
    if stock:
        for rid, anchor in plan.anchors.items():
            if anchor not in rows[rid]['text']:
                raise ReviewRequired(f'{rid}：用于复核标签语义的 RC9 正文变化')
    zgr_expected = plan.zgr_stock_options if stock else plan.zgr_layer_options
    if rows[ZGR_OTHER]['options'] != zgr_expected:
        raise ReviewRequired(f'{ZGR_OTHER}：共用 ID 的另一条台词变化')
    expected_publishers: dict[str, set[str]] = {
        action: set() for action in plan.batch.routes
    }
    for a in plan.batch.approvals:
        for action in published_actions(a.source):
            expected_publishers[action].add(a.rule_id)
    for action, rid in OTHER_PUBLISHERS.items():
        expected_publishers[action].add(rid)
    actual_publishers: dict[str, set[str]] = {
        action: set() for action in plan.batch.routes
    }
    for rid, row in rows.items():
        for action in published_actions(row['options']):
            if action in actual_publishers:
                if rid in actual_publishers[action]:
                    raise ReviewRequired(f'{action}：{rid} 重复发布动作')
                actual_publishers[action].add(rid)
    for action, expected in expected_publishers.items():
        if actual_publishers[action] != expected:
            raise ReviewRequired(f'{action}：发布规则集合变化')


def replay_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    plan = read_batch()
    verify_routes(rule_rows(read_rules_file(stock)), plan, stock=True)
    verify_routes(
        rule_rows(read_rules_file(baseline / 'overlay' / RULES)), plan, stock=False
    )
    return write_layer(
        baseline, stock, output, plan.batch, base_size=BASE_SIZE, base_rules=BASE_RULES
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', required=True, type=Path, help='完整 13,454 层或本批产物'
    )
    cli.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    cli.add_argument(
        '--output', required=True, type=Path, help='新的独立 TEMP 输出目录'
    )
    args = cli.parse_args()
    try:
        written, already, total = replay_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )
    print(args.output.resolve())


if __name__ == '__main__':
    main()

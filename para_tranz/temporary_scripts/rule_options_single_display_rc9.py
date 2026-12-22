"""Replay four single-action RC9 option labels into an isolated data layer."""

import argparse
import csv
import json
from pathlib import Path

from .rule_data_guards import check_options, rule_rows
from .rule_options_changed_source import published_actions
from .rule_options_display_rc9 import RouteProof, check_routes
from .rule_options_first_batch import (
    RULES,
    Approval,
    ReviewRequired,
    read_option_manifest,
    read_rules_file,
)
from .rule_options_same_source import Batch, write_layer
from .rule_options_transaction import Witness, option_selectors

MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS_PATH = Path(__file__).with_suffix('.json')
BASE_SIZE = 13_745
BASE_RULES = {'options': 5_186, 'text': 3_291, 'script': 180}

# Each clicked ID has one receiver. The SD and Rao IDs have multiple publishers;
# the witness freezes all of them, while only the named publisher is writable.
ROUTES = {
    'BFFIarrestOption': ('bffi_arrestCurate1', 'BFFIarrestCurate1'),
    'lkeDevMazMenuOption': ('lkeDev_optionsMenu', 'lkeDevOptionsMenu'),
    'sdOpenDevOptions': ('sd_openDevOptions1', 'sdOpenDevOptions1'),
    'RaoPitchTestSDTU': ('rao_pitchOffer', 'RaoPitchOffer'),
}
MENUS = {'DEVlkeMazTestMenuOptions', 'SDdevOptionHub', 'RaoPitchHubOpts'}


def check_approval(approval: Approval, witness: Witness) -> None:
    action, _ = ROUTES[approval.rule_id]
    source, zh = approval.source, approval.translation
    if (
        source.splitlines() != [source]
        or zh.splitlines() != [zh]
        or source == zh
        or check_options(source, zh)
        or list(published_actions(source)) != [action]
        or option_selectors(source) != witness.selectors
        or source.count('"') != zh.count('"')
        or zh != zh.rstrip()
    ):
        raise ReviewRequired(f'{approval.key}：标签边界、动作、优先级或占位符变化')


def read_batch(manifest: Path = MANIFEST) -> tuple[Batch, RouteProof]:
    approvals = read_option_manifest(manifest)
    proof: RouteProof = json.loads(WITNESS_PATH.read_text(encoding='utf-8'))
    expected = {action: [receiver] for action, receiver in ROUTES.values()}
    controls = {rid: Witness(*value) for rid, value in proof['rows'].items()}
    guarded = {
        rid
        for field in (proof['routes'], proof['publishers'], proof['buckets'])
        for members in field.values()
        for rid in members
    }
    if (
        {a.rule_id for a in approvals} != ROUTES.keys()
        or proof['routes'] != expected
        or proof['prefix_routes'] != expected
        or proof['publishers'].keys() != expected.keys()
        or proof['buckets'].keys() != MENUS
        or proof['held'].keys() != {'lptOfferTextBarRich'}
        or proof['layer_scripts']
        or controls.keys() != guarded
        or any(
            rid not in proof['publishers'][action]
            for rid, (action, _) in ROUTES.items()
        )
    ):
        raise ReviewRequired('白名单或双版核准后的 RC9 派发见证不完整')
    for a in approvals:
        check_approval(a, controls[a.rule_id])
    return Batch(approvals, controls, expected, proof['held']), proof


def replay_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    batch, proof = read_batch()
    for path, is_stock in ((stock, True), (baseline / 'overlay' / RULES, False)):
        check_routes(rule_rows(read_rules_file(path)), batch, proof, stock=is_stock)
    result = write_layer(
        baseline, stock, output, batch, base_size=BASE_SIZE, base_rules=BASE_RULES
    )
    check_routes(
        rule_rows(read_rules_file(output / 'overlay' / RULES)),
        batch,
        proof,
        stock=False,
    )
    return result


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        '--baseline', type=Path, required=True, help='完整输入层或本批产物'
    )
    cli.add_argument('--stock', type=Path, required=True, help='RC9 原版 rules.csv')
    cli.add_argument(
        '--output', type=Path, required=True, help='新的隔离 TEMP 输出目录'
    )
    args = cli.parse_args()
    try:
        written, already, total = replay_layer(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error, KeyError) as exc:
        cli.error(str(exc))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )
    print(args.output.resolve())


if __name__ == '__main__':
    main()

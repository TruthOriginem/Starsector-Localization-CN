"""Replay three same-source greetings with independently probed state effects."""

import json
from pathlib import Path

from para_tranz.temporary_scripts.rule_body_greeting_followup_rc9 import (
    Rows,
    _write_approved_layer,
    read_entries,
    require,
    run_cli,
)

MANIFEST = Path(__file__).with_suffix('.tsv')
CONTROLS = Path(__file__).with_name(Path(__file__).stem + '_controls.json')
IDS = (
    'greetingDefaultInfamousFriendly',
    'greetingPirateHostileStronger',
    'dcall_openCommsInhospitable',
)
CONTROL_IDS = {
    'greetingDefaultFriendly',
    'greetingPirateHostileWeaker',
    'greetingNoComms',
    'dcall_openComms',
}


def check_controls(stock: Rows, path: Path = CONTROLS) -> None:
    controls: Rows = json.loads(path.read_text(encoding='utf-8'))
    require(controls.keys() == CONTROL_IDS, '状态近邻对照集合漂移')
    for rid, expected in controls.items():
        require(
            stock.get(rid) == expected and expected['trigger'] == 'OpenCommLink',
            f'{rid}：状态近邻对照的原版控制漂移',
        )


def write_layer(
    baseline: Path, stock: Path, output: Path, probe_fixture: bool = False
) -> tuple[int, int]:
    entries = read_entries(MANIFEST, IDS)
    for entry in entries:
        require(
            entry.stock['trigger'] == 'OpenCommLink'
            and entry.old_source == entry.approval.source
            and entry.old_translation == entry.approval.translation,
            f'{entry.approval.key}：状态正文只允许完全同源且原样迁移',
        )
    return _write_approved_layer(
        baseline,
        stock,
        output,
        entries,
        probe_fixture=probe_fixture,
        check_stock_controls=check_controls,
    )


if __name__ == '__main__':
    run_cli(__doc__, write_layer)

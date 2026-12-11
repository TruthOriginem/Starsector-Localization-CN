"""Export the confirmed RC9-only rule text, without writing translations."""

import argparse
import json
import re
import tempfile
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.utils.util import String

REPO = Path(__file__).resolve().parents[2]
LEVELS = (
    'Cooperative',
    'Friendly',
    'Welcoming',
    'Favorable',
    'Neutral',
    'Suspicious',
    'Inhospitable',
    'Hostile',
    'Vengeful',
)
RELATIONSHIP = tuple(f'relLevel{level}DiktatAchilles' for level in LEVELS)
SUPPORT = ('relLevelSDAchillesMoreInfo', 'relLevelSDAchillesMoreInfoCol')
TURN_IN = {
    'aiCores_turnInOptionSelPath': 'DialogOptionSelected',
    'aiCores_turnInResponsePath': 'AICoresTurnedIn',
}
OPENINGS = {
    'ngcRandomStartExtLoneShip': 'ngcRandomExt1',
    'ngcRandomStartExtSmallFleet': 'ngcRandomExt2',
    'ngcRandomStartExtHyperion': 'ngcRandomExt3',
    'ngcSpacerStartExt': 'ngcSpacer',
}
FIELDS: dict[str, tuple[str, ...]] = {
    rid: ('text',) for rid in (*RELATIONSHIP, *SUPPORT, *TURN_IN)
}
FIELDS.update(dict.fromkeys(OPENINGS, ('script', 'options')))


class ExportRejected(ValueError):
    """The selected batch no longer matches the audited RC9-only scope."""


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ExportRejected(message)


def _check_opening(rid: str, row: dict[str, str]) -> None:
    option = re.escape(OPENINGS[rid])
    _require(
        row['trigger'] == 'AddNewGameChoices'
        and row['conditions'] == '$extendedMode'
        and re.fullmatch(rf'SetTooltip {option} "[^"\r\n]+"', row['script']) is not None
        and re.fullmatch(rf'\d+:{option}:[^:\r\n]+', row['options']) is not None,
        f'{rid}: 新开局选项门槛、ID 或显示脚本不匹配',
    )


def _check_rule(rid: str, row: dict[str, str]) -> None:
    conditions = row['conditions'].splitlines()
    if rid in RELATIONSHIP:
        _require(
            row['trigger'] == 'RelationshipLevelDesc'
            and '$faction.id == diktat_achilles' in conditions,
            f'{rid}: 势力关系显示入口不匹配',
        )
    elif rid in SUPPORT:
        _require(
            row['trigger'] == 'RelLevelMoreDescription'
            and '$global.sdse_achillesWon' in conditions,
            f'{rid}: 支持阿喀琉斯的关系显示入口不匹配',
        )
    elif rid in TURN_IN:
        _require(
            row['trigger'] == TURN_IN[rid]
            and '$faction.id == luddic_path' in conditions,
            f'{rid}: AI 核心交付显示入口不匹配',
        )
    else:
        _check_opening(rid, row)


def verify_keys(
    old: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    existing: set[str],
) -> set[str]:
    """Admit only new, reachable display fields still identical to RC9 stock."""
    keys = set()
    for rid, fields in FIELDS.items():
        _require(rid not in old, f'{rid}: RC8 已存在，应按旧译台账处置')
        _require(rid in stock and rid in current, f'{rid}: RC9 规则缺失')
        row = stock[rid]
        _check_rule(rid, row)
        _require(
            all(row[c] == current[rid][c] for c in ('trigger', 'conditions', *fields)),
            f'{rid}: 现行隔离层与 RC9 原版的入口或目标格不同',
        )
        for field in fields:
            key = f'rules.csv#{rid}${field}'
            _require(bool(row[field].strip()), f'{key}: 空显示字段')
            _require(key not in existing, f'{key}: 已在项目词条中')
            keys.add(key)
    return keys


def export(stock: Path, layer: Path, output: Path) -> tuple[Path, int]:
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    output = output.resolve()
    _require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须指向 TEMP 下尚不存在的目录',
    )
    old = rule_rows(read_rules_file(REPO / 'original' / RULES))
    current = rule_rows(read_rules_file(layer / 'overlay' / RULES))
    stock_rows = rule_rows(read_rules_file(stock))
    _require(len(stock_rows) == len(current) == 10627, 'RC9 规则总数不匹配')
    previous = REPO / 'para_tranz/output' / Path(RULES).with_suffix('.json')
    existing = {row['key'] for row in json.loads(previous.read_text(encoding='utf-8'))}
    keys = verify_keys(old, stock_rows, current, existing)
    loader = CsvFile(
        Path(RULES),
        'id',
        {'text', 'script', 'options'},
        original_path=stock.resolve(strict=True),
        translation_path=output / 'no-translation.csv',
    )
    loader.original_id_data = {
        key: row for key, row in loader.original_id_data.items() if key[0] in FIELDS
    }
    entries: list[String] = [
        entry for entry in loader.get_strings() if entry.key in keys
    ]
    _require(
        len(entries) == len(keys) and {entry.key for entry in entries} == keys,
        '项目导出器生成的键集与核对范围不符',
    )
    for entry in entries:
        _require(
            bool(entry.original) and not entry.translation and entry.stage == 0,
            f'{entry.key}: 只接受有原文的未译词条',
        )
        entry.context, substitutions = re.subn(
            r'^版本：\S+', '版本：0.98.5a-RC9', entry.context, count=1
        )
        _require(substitutions == 1, f'{entry.key}: 导出版本上下文缺失')
    output.mkdir(parents=True, exist_ok=False)
    draft = output / Path(RULES).with_suffix('.json')
    loader.write_json_strings(draft, entries)
    _require(
        loader.read_json_strings(draft) == sorted(entries, key=lambda e: e.key),
        '词条导出回读不一致',
    )
    return draft, len(entries)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True, help='RC9 原版 rules.csv')
    parser.add_argument(
        '--layer', type=Path, required=True, help='已核验的 RC9 DATA 层'
    )
    parser.add_argument('--output', type=Path, required=True, help='新的 TEMP 目录')
    args = parser.parse_args()
    draft, count = export(args.stock, args.layer, args.output)
    print(f'已导出 {count} 条 RC9 新增待译词条：{draft}')


if __name__ == '__main__':
    main()

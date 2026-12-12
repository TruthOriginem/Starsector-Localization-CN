"""RC8 #13033: one display literal shared by three RC9 array results."""

from collections.abc import Mapping

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Rows = Mapping[str, Mapping[str, str]]
Key = tuple[str, str, str]
SOURCE_ID = 'gaDHOjustFoundArray5'
ALT = SOURCE_ID + 'alt'
ALT2 = ALT + '2'
CHOICE = 'gaDHO_justFoundArray5'
CONDITION = '$option == ' + CHOICE
ROUTES = {
    SOURCE_ID: CONDITION,
    ALT: CONDITION + '\n$global.gaDHO_rejectedOffer',
    ALT2: CONDITION + '\n$global.gaDHO_declinedTwice2 score:100',
}
TAIL = ' highlight\n$global.gaDHO_foundArrayFirst = true\nBeginMission gaDHO'
SOURCE = 'AddTextSmall "Acquired coordinates for rogue planet in the Abyss"' + TAIL
TRANSLATION = 'AddTextSmall "获得深渊中某颗流浪行星的坐标"' + TAIL
KEYS: tuple[Key, ...] = tuple(
    ('csv', RULES, f'rules.csv#{rid}$script') for rid in ROUTES
)


def approvals() -> list[Approval]:
    return [
        Approval(key[2], rid, SOURCE, TRANSLATION)
        for rid, key in zip(ROUTES, KEYS, strict=True)
    ]


def verify_routes(rows: Rows, script: str) -> None:
    selected = tuple(
        rid
        for rid, row in rows.items()
        if CONDITION in row.get('conditions', '').splitlines()
    )
    if selected != tuple(ROUTES):
        raise ReviewRequired('gaDHO 坐标选项派发集合或顺序变化')
    for rid, conditions in ROUTES.items():
        row = rows[rid]
        if (row.get('trigger'), row.get('conditions'), row.get('script')) != (
            'DialogOptionSelected',
            conditions,
            script,
        ):
            raise ReviewRequired(f'{rid}：派发条件或坐标脚本变化')


def verify_legacy(original: Rows, translated: Rows, stock: Rows) -> None:
    verify_routes(stock, SOURCE)
    for rows, expected in ((original, SOURCE), (translated, TRANSLATION)):
        row = rows.get(SOURCE_ID, {})
        if (
            row.get('script') != '\n' + expected
            or ALT in rows
            or ALT2 in rows
            or any(
                row.get(field) != stock[SOURCE_ID][field]
                for field in ('id', 'trigger', 'conditions', 'notes')
            )
        ):
            raise ReviewRequired('gaDHO 坐标旧源、旧译或控制字段变化')


def verify_overlay(stock: Rows, overlay: Rows, receipts: set[Key]) -> None:
    present = receipts.intersection(KEYS)
    if present and len(present) != len(KEYS):
        raise ReviewRequired('gaDHO 坐标三个脚本回执必须齐全')
    verify_routes(stock, SOURCE)
    verify_routes(overlay, TRANSLATION if present else SOURCE)


def verify_inventory(inventory: Mapping[Key, Candidate]) -> None:
    row = inventory.get(KEYS[0])
    if (
        not row
        or row.status != 'changed_source'
        or normalize(row.source) != '\n' + SOURCE
        or normalize(row.translation) != '\n' + TRANSLATION
        or normalize(row.target or '') != SOURCE
    ):
        raise ReviewRequired('gaDHO 坐标旧键盘点与批准来源不符')

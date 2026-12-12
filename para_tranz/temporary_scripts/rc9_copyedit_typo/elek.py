"""三处 Elek 拼写勘误。独立重放，不改变原 52 格批次的边界。"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    read_inventory,
    rule_key,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)

from .guards import Key, require
from .replay import REPO, _apply_text_batch

Rows = Mapping[str, Mapping[str, str]]
INTERRUPT = 'gaDHO_mk1explore8interrupt3d'
PAYMENT = 'gaDHOvisitElekAltNoPayment'
SPECS = {
    12916: (INTERRUPT, "elses'", "else's"),
    13141: (PAYMENT, 'marvellous', 'marvelous'),
    13142: (PAYMENT + 'Lie', 'marvellous', 'marvelous'),
}
KEYS = tuple(rule_key(rid, 'text') for rid, _, _ in SPECS.values())


def approvals(stock: Rows) -> list[Approval]:
    original = rule_rows(read_rules_file(REPO / 'original' / RULES))
    localized = rule_rows(read_rules_file(REPO / 'localization' / RULES))
    batch = []
    for rid, before, after in SPECS.values():
        require(
            rid in stock and rid in original and rid in localized, f'{rid}: 缺少规则'
        )
        old = original[rid]
        source = old['text']
        target = source.replace(before, after)
        translation = localized[rid]['text']
        require(
            source.count(before) == 1
            and after not in source
            and any('\u4e00' <= char <= '\u9fff' for char in translation)
            and stock[rid] == {**old, 'text': target}
            and localized[rid] == {**old, 'text': translation},
            f'{rid}: 差异不限于已核定的拼写或译文',
        )
        require(
            len(target.split('\n\n')) == len(translation.split('\n\n')) == 2
            and '$' not in target + translation
            and check_rule_text(target, translation) is None,
            f'{rid}: 变量、标记或分段不符',
        )
        batch.append(Approval(rule_key(rid, 'text')[2], rid, target, translation))
    _, honest, lie = batch
    require(
        honest.source == lie.source and honest.translation == lie.translation,
        '拒付两路对白不一致',
    )
    return batch


def verify_overlay(
    inventory: Mapping[Key, Candidate], stock: Rows, overlay: Rows, receipts: set[Key]
) -> bool:
    active = bool(receipts.intersection(KEYS))
    order = list(inventory)
    for (index, (_, before, after)), key, item in zip(
        SPECS.items(), KEYS, approvals(stock), strict=True
    ):
        require(index < len(order) and order[index] == key, f'#{index}: 盘点位置不符')
        entry = inventory[key]
        require(
            entry.status == 'changed_source'
            and normalize(entry.source) == item.source.replace(after, before)
            and normalize(entry.target or '') == item.source
            and normalize(entry.translation) == item.translation,
            f'{item.key}: 盘点与两版原文或旧译不符',
        )
        expected = item.translation if active else item.source
        require(
            (key in receipts) == active
            and overlay.get(item.rule_id) == {**stock[item.rule_id], 'text': expected},
            f'{item.key}: 回执不全、正文或分支控制漂移',
        )
    return active


def replay(base: Path, stock_path: Path, inventory_path: Path, output: Path) -> Path:
    output = output.resolve()
    require(
        output.is_relative_to(Path(tempfile.gettempdir()).resolve())
        and not output.exists()
        and not output.is_relative_to(REPO)
        and not output.is_relative_to(base.resolve()),
        '必须使用基底与仓库之外的全新 TEMP 目录',
    )
    inventory = read_inventory(inventory_path)
    ledger, _ = read_base(base, expected_counts=None)
    receipts = {(row[0], row[1], row[2]) for row in ledger}
    raw = read_rules_file(base / 'overlay' / RULES)
    stock_raw = read_rules_file(stock_path)
    stock, current = rule_rows(stock_raw), rule_rows(raw)
    verify_rule_receipts(stock, current, receipts)
    require(
        not verify_overlay(inventory, stock, current, receipts), '基底已含 Elek 三格'
    )
    batch = approvals(stock)
    patched, changes, _ = _apply_text_batch(raw, stock_raw, batch)
    again, extra, existing = _apply_text_batch(
        patched, stock_raw, batch, allow_already_applied=True
    )
    require(
        len(changes) == 3
        and again == patched
        and not extra
        and existing == [i.key for i in batch],
        '三格重放不幂等',
    )
    rows = rule_rows(patched)
    receipts.update(KEYS)
    verify_rule_receipts(stock, rows, receipts)
    verify_overlay(inventory, stock, rows, receipts)
    added = [[*key, 'verified_write'] for key in KEYS]
    output.mkdir(parents=True)
    candidate = output / 'candidate'
    shutil.copytree(base / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patched.encode('utf-8', 'surrogateescape')
    )
    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    for name, data in [('verified-mapped', ledger + added), ('result', added)]:
        (candidate / f'{name}.json').write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
    return candidate


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('base', 'stock', 'inventory', 'output'):
        parser.add_argument('--' + arg, type=Path, required=True)
    args = parser.parse_args()
    print(replay(args.base, args.stock, args.inventory, args.output))

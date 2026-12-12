"""Elek 三处拼写勘误与独立的阵列出口复用。独立重放，不改变原 52 格批次的边界。"""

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


ARRAY_END = 'gaDHOjustFoundArrayEndAbyss'
ARRAY_TEXT = rule_key(ARRAY_END, 'text')
ARRAY_OPTION = rule_key(ARRAY_END, 'options')


def array_approval(stock: Rows) -> Approval:
    old = rule_rows(read_rules_file(REPO / 'original' / RULES))[ARRAY_END]
    loc = rule_rows(read_rules_file(REPO / 'localization' / RULES))[ARRAY_END]
    target = (
        old['text']
        .replace('their ivory torus', 'that ivory torus')
        .replace('You can simply', 'You may simply')
    )
    translated = loc['text']
    require(
        old['text'].count('their ivory torus')
        == old['text'].count('You can simply')
        == 1
        and old['options'] == 'defaultLeave:Leave'
        and stock.get(ARRAY_END) == {**old, 'text': target}
        and loc == {**old, 'text': translated, 'options': 'defaultLeave:离开'}
        and '那座象牙塔里。\n\n你大可直捣' in translated
        and len(target.split('\n\n')) == len(translated.split('\n\n')) == 2
        and check_rule_text(target, translated) is None,
        '阵列出口：指代、语气、分段或控制偏离已核定差异',
    )
    return Approval(ARRAY_TEXT[2], ARRAY_END, target, translated)


def verify_array_end(
    inventory: Mapping[Key, Candidate], stock: Rows, overlay: Rows, receipts: set[Key]
) -> bool:
    item = array_approval(stock)
    active = ARRAY_TEXT in receipts
    order = list(inventory)
    require(order[13038:13040] == [ARRAY_TEXT, ARRAY_OPTION], '阵列出口盘点位置变化')
    entry = inventory[ARRAY_TEXT]
    original = item.source.replace('that ivory torus', 'their ivory torus').replace(
        'You may simply', 'You can simply'
    )
    expected = dict(stock[ARRAY_END])
    if ARRAY_OPTION in receipts:
        expected['options'] = 'defaultLeave:离开'
    if active:
        expected['text'] = item.translation
    require(
        entry.status == 'changed_source'
        and normalize(entry.source) == original
        and normalize(entry.target or '') == item.source
        and normalize(entry.translation) == item.translation
        and (not active or ARRAY_OPTION in receipts)
        and overlay.get(ARRAY_END) == expected,
        '阵列出口：原译、回执、退出选项或任务控制漂移',
    )
    return active


def replay(
    base: Path,
    stock_path: Path,
    inventory_path: Path,
    output: Path,
    *,
    array_end: bool = False,
) -> Path:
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
    spelling_done = verify_overlay(inventory, stock, current, receipts)
    if array_end:
        require(
            spelling_done and ARRAY_OPTION in receipts, '缺少前置拼写或退出选项回执'
        )
        require(
            not verify_array_end(inventory, stock, current, receipts), '阵列出口已写'
        )
        batch = [array_approval(stock)]
    else:
        require(not spelling_done, '基底已含 Elek 三格')
        batch = approvals(stock)
    patched, changes, _ = _apply_text_batch(raw, stock_raw, batch)
    again, extra, existing = _apply_text_batch(
        patched, stock_raw, batch, allow_already_applied=True
    )
    require(
        len(changes) == len(batch)
        and again == patched
        and not extra
        and existing == [i.key for i in batch],
        'Elek 重放不幂等',
    )
    rows = rule_rows(patched)
    keys = (ARRAY_TEXT,) if array_end else KEYS
    receipts.update(keys)
    verify_rule_receipts(stock, rows, receipts)
    verify_overlay(inventory, stock, rows, receipts)
    if array_end:
        require(verify_array_end(inventory, stock, rows, receipts), '阵列出口未写入')
    added = [[*key, 'verified_write'] for key in keys]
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
    parser.add_argument(
        '--array-end', action='store_true', help='在三处勘误后仅重放 #13038'
    )
    args = parser.parse_args()
    print(
        replay(
            args.base, args.stock, args.inventory, args.output, array_end=args.array_end
        )
    )

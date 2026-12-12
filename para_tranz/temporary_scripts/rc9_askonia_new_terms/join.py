"""对照两个专项核查与主表回执，输出独立表的完整隔离候选和空译。"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from para_tranz.config import MAX_STRING_KEY_LENGTH
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String

from ..rc9_askonia_exact.audit import audit_askonia_exact
from ..rc9_askonia_exact.native import run_native
from ..rc9_askonia_exact.replay import replay_entries
from ..rc9_askonia_navigation.audit import audit_tier2_navigation
from .classifier import ASKONIA_REL, RULES_REL, SETTINGS_REL, parse_csv_rules, require
from .export import (
    ASKONIA_JSON_REL,
    DEFAULT_RC8_JSON,
    ensure_safe_temp_output,
    export_askonia_new_terms,
)

# 仅限这四组经主表回执与原文复核的例外，不普遍接纳未审核译文。
EXCEPTIONS = {
    'GAPZArroyoKelise3$options': (
        'SD7SraoDiscussPericlesDrink5b SD7SraoDiscussPericlesDrink5c '
        'SD7SleoToOrcusAccept5d '
        'SDRMorozStratOpt3 MorozSDRStratOptSelB FortunaPostSDRwrapDoneA '
        'FortunaPostSDRwrapDoneB PostSDRarroyoCommentOut2 '
        'PostSDRachillesTalkDisappointing '
        'PpostSDRachillesBadOut'
    ),
    'imoinuUmbraGoBackB$text': 'SD7SfortunaSiyavong3 SD7SfortunaAndradaSelf2a',
    'RHannanGreetingRealGAFCnope$text': (
        'SDRReynardGreetingRealOverride SDSEReynardGreetingRealOverride'
    ),
    'gaDHOhookStart$options': (
        'SDRraoMessage SDRfortunaMessageEarly '
        'SDRfortunaMessageEarlyMerc SDRfortunaMessage '
        'SDRreynardMessage SDSWjoveContact1Start '
        'SDSWjoveContact2Start SDSWjoveContact3Start'
    ),
}


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))


def _dump(path: Path, data: object) -> None:
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def _index(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed = {r['target_key']: r for r in rows}
    require(len(indexed) == len(rows), '重复的专项核查键')
    return indexed


def _transfer(source: String, row: dict[str, str], handlers: set[str]) -> str:
    rid, field = source.key.split('#')[1].split('$')
    if rid == 'gaDHOhookStart':
        action, label = row[field].split(':', 1)
        require(
            row['trigger'] == 'MarketPostDock'
            and action in handlers
            and 'message for you' in row['text']
            and label == '"Patch it through to my TriPad."'
            and source.original == 'gaDHO_hook0:' + label
            and source.translation == 'gaDHO_hook0:"帮我转到我的 TriPad 上。"',
            'TriPad 选项或处理器漂移',
        )
        return action + ':' + source.translation.split(':', 1)[1]
    require(row['trigger'] == 'DialogOptionSelected', '对话触发器漂移')
    if rid == 'GAPZArroyoKelise3':
        pairs = dict(
            zip(
                source.original.splitlines(),
                source.translation.splitlines(),
                strict=True,
            )
        )
        require(
            row[field] == 'cutCommLink:Cut the comms'
            and pairs.get(row[field]) == 'cutCommLink:切断通讯',
            '断联选项漂移',
        )
        return pairs[row[field]]
    require(row[field] == source.original, '正文原文漂移')
    if rid == 'imoinuUmbraGoBackB':
        require(
            row['script'] == 'FireAll SD7SfortunaHubOpts'
            and source.original == 'She nods.'
            and source.translation == '她点了点头。',
            'Fortuna 点头语境漂移',
        )
    else:
        require(
            rid == 'RHannanGreetingRealGAFCnope'
            and row['conditions'].startswith(
                '$option == RHannan_startReal\n$global.sdr_deniedReynard\n'
            )
            and row['script']
            == 'FireAll RHannanMessageHubOptions\nSetShortcut cutCommLink "ESCAPE"'
            and 'the Prime Demarchon is unavailable' in source.original,
            '秘书拒见语境漂移',
        )
    return source.translation


SIYAVONG_DONORS = (
    'gaFCFikenhildBioneB2',
    'gaFCFikenhildCavinLeave3End',
    'gaFCFikenhildSiyavongInterruptEnd',
)
SIYAVONG_TARGETS = (
    'SD7SPLdecryptionSel2a',
    'SD7SdecryptionPLreynard2',
    'SD7SdecryptionPLhorus3',
)
NOTICE_EN = 'AddTextSmall "Received comms ID for Finlay Siyavong" highlight'
NOTICE_ZH = 'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight'


def _notice(script: str) -> str:
    lines = script.split('\n')
    require(lines.count(NOTICE_EN) == 1 and NOTICE_ZH not in lines, '通讯 ID 提示漂移')
    lines[lines.index(NOTICE_EN)] = NOTICE_ZH
    return '\n'.join(lines)


def _promote_notices(rc8, receipts, main, main_stock, loader, writes, holds) -> int:
    keys = [f'rules.csv#{rid}$script' for rid in SIYAVONG_DONORS]
    counts = [receipts.count(['csv', RULES_REL, key, 'verified_write']) for key in keys]
    if counts == [0, 0, 0]:
        require(
            all(
                main[(rid,)]['script'] == main_stock[(rid,)]['script']
                for rid in SIYAVONG_DONORS
            ),
            '无回执的通讯 ID 译文',
        )
        return 0
    require(counts == [1, 1, 1], '通讯 ID 旧译回执不全或重复')
    for rid, key in zip(SIYAVONG_DONORS, keys, strict=True):
        source = rc8[key]
        require(
            source.stage == 1
            and source.translation == _notice(source.original)
            and main[(rid,)]['script'] == _notice(main_stock[(rid,)]['script']),
            f'通讯 ID 旧译或主表控制变化：{key}',
        )
    for rid in SIYAVONG_TARGETS:
        key = f'askoniaCrisis2.csv#{rid}$script'
        row = loader.original_id_data[(rid,)]
        item = holds[key]
        require(
            key not in writes
            and item['original'] == row['script']
            and set(item['source_keys']) == set(keys)
            and row['trigger'] == 'DialogOptionSelected',
            f'通讯 ID 派发或来源变化：{key}',
        )
        writes[key] = dict(
            target_key=key,
            rule_id=rid,
            field='script',
            original=row['script'],
            source_keys=keys,
            candidate_translation=_notice(row['script']),
            source_key=', '.join(keys),
            source_stage=1,
            category='confirmed_main_rule_receipt',
        )
        del holds[key]
    return len(SIYAVONG_TARGETS)


def _promote(
    layer: Path,
    main_stock: CsvFile,
    loader: CsvFile,
    writes: dict[str, dict[str, Any]],
    holds: dict[str, dict[str, Any]],
) -> int:
    rc8 = {s.key: s for s in CsvFile.read_json_strings(DEFAULT_RC8_JSON)}
    receipts = _read(layer / 'verified-mapped.json')
    main = parse_csv_rules(layer / 'overlay' / RULES_REL, RULES_REL).original_id_data
    handlers = {
        line.removeprefix('$option == ').strip()
        for row in loader.original_id_data.values()
        if row['trigger'] == 'DialogOptionSelected'
        for line in row['conditions'].splitlines()
        if line.startswith('$option == ')
    }
    for key, targets in EXCEPTIONS.items():
        rid, field = key.split('$')
        source = rc8['rules.csv#' + key]
        require(
            source.stage == 1
            and receipts.count(['csv', RULES_REL, source.key, 'verified_write']) == 1
            and main[(rid,)][field] == source.translation,
            f'主表缺少对应旧译或唯一回执：{key}',
        )
        for target in targets.split():
            target_key = f'askoniaCrisis2.csv#{target}${field}'
            item = holds.pop(target_key)
            row = loader.original_id_data[(target,)]
            require(
                item['original'] == row[field] and target_key not in writes,
                f'复核目标异常：{target_key}',
            )
            writes[target_key] = dict(
                target_key=target_key,
                rule_id=target,
                field=field,
                original=row[field],
                candidate_translation=_transfer(source, row, handlers),
                source_key=source.key,
                source_stage=1,
                category='confirmed_main_rule_receipt',
            )
    return _promote_notices(
        rc8, receipts, main, main_stock.original_id_data, loader, writes, holds
    )


def check_partition(
    expected: dict[str, str],
    drafts: list[String],
    writes: list[String],
    holds: list[String],
) -> None:
    combined = drafts + writes + holds
    require(
        len(combined) == len(expected)
        and {e.key: e.original for e in combined} == expected,
        '可见字段重复、缺失或原文漂移',
    )
    require(
        all(e.stage == 0 and not e.translation for e in drafts + holds)
        and all(e.stage == 1 and e.translation for e in writes),
        '译文或状态不符',
    )
    require(
        all(
            e.original
            and len(e.key) <= MAX_STRING_KEY_LENGTH
            and e.context.startswith('版本：0.98.5a-RC9 词条格式：v2\n')
            for e in combined
        ),
        '原文、键长或版本不符',
    )


def build(core: Path, layer: Path, formal: Path, output: Path) -> dict[str, Any]:
    core, layer, formal = (p.resolve(strict=True) for p in (core, layer, formal))
    output = ensure_safe_temp_output(output, core, layer, formal)
    stock = core / ASKONIA_REL
    args = dict(stock=stock, main_rules=core / RULES_REL, settings=core / SETTINGS_REL)
    output.mkdir(parents=True)
    _, scan, draft = export_askonia_new_terms(**args, output=output / 'draft')
    checklist = output / 'draft/checklists/reusable_items.json'
    exact = audit_askonia_exact(**args, reusable_json=checklist)
    nav, loader = audit_tier2_navigation(**args, reusable_checklist=checklist)
    writes = _index([asdict(i) for i in (*exact.mergeable_items, *nav.reusable_items)])
    holds = _index([asdict(i) for i in (*exact.hold_items, *nav.review_items)])
    require(
        (len(exact.mergeable_items), len(nav.reusable_items), len(holds))
        == (89, 624, 37)
        and not writes.keys() & holds.keys(),
        '专项核查分区漂移',
    )
    require(
        all(
            item.get('source_stage', item.get('donor_stage')) == 5
            for item in writes.values()
        ),
        '专项复用必须有已审旧译',
    )
    notices = _promote(
        layer, parse_csv_rules(core / RULES_REL, RULES_REL), loader, writes, holds
    )
    expected = {
        f'askoniaCrisis2.csv#{rid}${field}': loader.original_id_data[(rid,)][field]
        for (rid, field), disp in scan.dispositions.items()
        if disp == 'export_stage0' or disp.startswith('exclude_reusable_')
    }
    partial = {
        item.key
        for item in scan.reusable_items
        if item.disposition == 'partial_in_exported_mixed'
    }
    require(
        len(partial) == 29
        and sum(
            i.disposition == 'partial_in_exported_mixed' for i in scan.reusable_items
        )
        == 33
        and partial <= scan.export_keys,
        '局部复用必须整格留在空译',
    )
    lists = output / 'checklists'
    lists.mkdir()
    for name, items in [('mergeable', writes), ('hold', holds)]:
        _dump(lists / f'{name}_manifest.json', list(items.values()))

    def entries(items: dict[str, dict[str, Any]], stage: int) -> list[String]:
        result = []
        for key, item in items.items():
            row = loader.original_id_data[(item['rule_id'],)]
            context = loader.generate_row_context(row).split('\n', 1)[1]
            note = (
                '复用来源：' + item.get('source_key', item.get('donor_key', ''))
                if stage
                else '复审：' + item.get('details', item.get('reason', ''))
            )
            result.append(
                String(
                    key,
                    item['original'],
                    item.get('candidate_translation', ''),
                    stage,
                    f'版本：0.98.5a-RC9 词条格式：v2\n{context}\n{note}',
                )
            )
        return result

    reused, review = entries(writes, 1), entries(holds, 0)
    check_partition(expected, draft, reused, review)
    require(
        (len(draft), len(reused), len(review)) == (6410, 735 + notices, 15 - notices),
        '独立表总数漂移',
    )
    for folder, group in [
        ('recheck', review),
        ('reuse', reused),
        ('combined', draft + review + reused),
    ]:
        path = output / folder / ASKONIA_JSON_REL
        CsvFile.write_json_strings(path, group)
        require(
            CsvFile.read_json_strings(path) == sorted(group, key=lambda e: e.key),
            f'{folder} 往返不一致',
        )
    report = replay_entries(stock, output, output / 'reuse' / ASKONIA_JSON_REL)
    run_native(
        core,
        output,
        len(writes),
        len(holds),
        main_root=layer / 'overlay',
        formal=formal,
    )
    report.update(
        visible=len(expected),
        new=len(draft),
        review=len(review),
        reused=len(reused),
        reviewed_sources=713,
        receipt_sources=22 + notices,
        comm_notices=notices,
        main_layer=str(layer),
        formal=str(formal),
        fields=Counter(item['field'] for item in writes.values()),
    )
    _dump(output / 'summary.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('core', 'layer', 'formal', 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    print(build(**vars(parser.parse_args())))

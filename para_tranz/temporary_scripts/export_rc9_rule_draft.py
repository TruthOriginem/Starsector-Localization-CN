"""Combine RC9 drafts and separate the review of unchanged originals."""

import argparse
import json
import tempfile
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    REPO,
    RULES,
    _require,
    export,
    read_rules_file,
    rule_rows,
)
from para_tranz.temporary_scripts.rc9_imoinu_new_terms.export import export_imoinu_terms
from para_tranz.utils.util import String

# Canonical index, target, required wording in RC9 and translator context.
REVISIONS = {
    11252: (
        'ImoinuKatoUmbraSupported$options',
        'imoinuUmbra_offerHelp:"I\'d like to help your cause."',
        '支援选项改为直接提出协助。',
    ),
    11317: (
        'ImoinuUmbraGoVolturn$text',
        'a cell network on Volturn',
        '卢德派反应与 ARC 在 Volturn 的组织描述有改动。',
    ),
    11362: (
        'imoinuUmbraOfferHelpTooSoon$text',
        'about a month',
        '支援分发与囤积问题有改写，时间词须与同规则 Highlight 参数一致。',
    ),
    11370: (
        'imoinuUmbraOfferHelpSupplies$text',
        'underground resistance fighters',
        '补给接收方有新增，保留 $playerName。',
    ),
    11371: (
        'imoinuUmbraOfferHelpWeapons$text',
        'from the start',
        '物资短缺的时间及分段有变化，留意原文第一段引号未闭合。',
    ),
}
RECHECK = {
    10166: (
        'ZGRstartPitch7$text',
        'Early Domain.',
        '核对 Early Domain 的时间关系；RC8 旧译把它理解成早于该时期。',
    ),
}


def verify_review(
    row: dict,
    previous: dict,
    source: str,
    translated: str,
    target: str,
    current: str,
    *,
    index: int,
) -> tuple[str, str]:
    """Fail closed when the canonical record, its proof or the live cell moves."""
    revised = index in REVISIONS
    suffix, phrase, note = (REVISIONS if revised else RECHECK)[index]
    key = 'rules.csv#' + suffix
    _require(
        row['key'] == previous['key'] == key
        and row['kind'] == 'csv'
        and row['path'] == RULES
        and row['status']
        == ('changed_source' if revised else 'same_key_same_source_candidate')
        and row['resolution']['status'] == 'pending'
        and row['source'] == previous['original'] == source
        and row['translation'] == previous['translation'] == translated
        and previous['stage'] == 1
        and bool(translated)
        and row['target'] == current == target
        and phrase in target
        and (target != source) == revised,
        f'{key}: 复核来源、回执状态或原文变化',
    )
    return key, note


def review_entries(
    core: Path, layer: Path, audit: Path, work: Path
) -> tuple[list[String], list[String]]:
    ledger = json.loads(
        (audit / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    old, loc, stock, current = [
        rule_rows(read_rules_file(root / RULES))
        for root in (REPO / 'original', REPO / 'localization', core, layer / 'overlay')
    ]
    previous = CsvFile.read_json_strings(
        REPO / 'para_tranz/output' / Path(RULES).with_suffix('.json')
    )
    prior = {entry.key: entry.as_dict() for entry in previous}
    _require(
        len(ledger) == 17847 and len(prior) == len(previous), '旧盘点或旧项目键异常'
    )
    notes = {}
    selected = set()
    for index, (suffix, _, _) in (REVISIONS | RECHECK).items():
        rid, field = suffix.split('$')
        selected.add(rid)
        key, note = verify_review(
            ledger[index],
            prior['rules.csv#' + suffix],
            old[rid][field],
            loc[rid][field],
            stock[rid][field],
            current[rid][field],
            index=index,
        )
        if index in REVISIONS:
            _require(
                not any(entry.original == stock[rid][field] for entry in previous),
                f'{rid}: 改源格找到旧词条',
            )
        notes[key] = note
    for table in (stock, current):
        volturn = table['ImoinuUmbraGoVolturn']
        zgr = table['ZGRstartPitch7']
        _require(
            volturn['trigger'] == zgr['trigger'] == 'DialogOptionSelected'
            and volturn['conditions'] == '$option == imoinu_goVolturn'
            and volturn['script'] == 'FireAll ImoinuUmbraGoOpts'
            and 'imoinu_goVolturn:' in table['ImoinuKatoUmbraSalute2a']['options']
            and zgr['conditions'] == '$option == zgr_makePitch7'
            and zgr['script'] == '$global.gaDHO_zgrHintedButDidNotNameThreat = true'
            and '早于 人之领 时期' in loc['ZGRstartPitch7']['text'],
            '改源或复审入口漂移',
        )
    loader = CsvFile(
        Path(RULES),
        'id',
        {'text', 'options'},
        original_path=core / RULES,
        translation_path=work / 'no-translation.csv',
    )
    loader.original_id_data = {
        k: row for k, row in loader.original_id_data.items() if k[0] in selected
    }
    revised, held = [], []
    for entry in loader.get_strings():
        if entry.key not in notes:
            continue
        rid, field = entry.key.removeprefix('rules.csv#').split('$')
        _require(entry.original == stock[rid][field], f'{rid}: 复核原文回读变化')
        entry.context = (
            '版本：0.98.5a-RC9 '
            + entry.context.split(' ', 1)[1]
            + '\n'
            + notes[entry.key]
        )
        (held if entry.original == old[rid][field] else revised).append(entry)
    _require(
        len(revised) == len(REVISIONS) and len(held) == len(RECHECK),
        '改源或复审词条缺失',
    )
    return revised, held


def check_disjoint(entries: list[String], receipts: set[str]) -> None:
    keys = {entry.key for entry in entries}
    _require(
        len(entries) == len(keys) and keys.isdisjoint(receipts), '草稿重复或已写入'
    )
    _require(
        all(
            entry.original
            and not entry.translation
            and entry.stage == 0
            and entry.context.startswith('版本：0.98.5a-RC9 ')
            for entry in entries
        ),
        '草稿版本、原文或翻译状态异常',
    )


def build(core: Path, layer: Path, audit: Path, output: Path) -> None:
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    output = output.resolve()
    _require(
        output.is_relative_to(temp)
        and not output.exists()
        and output.parent.is_dir()
        and not any(
            output.is_relative_to(p.resolve()) for p in (core, layer, audit, REPO)
        ),
        '仅允许新 TEMP 目录',
    )
    rel = Path(RULES).with_suffix('.json')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        base, _ = export(core / RULES, layer, work / 'base')
        extra = export_imoinu_terms(core, layer, audit, work / 'extra')
        revised, held = review_entries(core, layer, audit, work)
        entries = (
            CsvFile.read_json_strings(base)
            + CsvFile.read_json_strings(Path(str(extra['draft'])))
            + revised
        )
        receipts = json.loads(
            (layer / 'verified-mapped.json').read_text(encoding='utf-8')
        )
        summary = json.loads((audit / 'summary.json').read_text(encoding='utf-8'))
        _require(summary['write_receipts'] == len(receipts), '候选回执与审计基线不匹配')
        check_disjoint(
            entries + held,
            {k for kind, path, k, _ in receipts if kind == 'csv' and path == RULES},
        )
        for name, batch in [('draft', entries), ('recheck', held)]:
            dest = work / 'result' / name / rel
            CsvFile.write_json_strings(dest, batch)
            _require(
                CsvFile.read_json_strings(dest) == sorted(batch, key=lambda e: e.key),
                f'{name}: 合并回读失败',
            )
        (work / 'result').rename(output)
    print(f'新增或改源 {len(entries)}，同源旧译复审 {len(held)}：{output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('core', 'layer', 'audit', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    build(**vars(parser.parse_args()))

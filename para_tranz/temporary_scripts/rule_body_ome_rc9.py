"""Migrate the 7 active RC9 officer-manager (ome_*) rule bodies in isolation."""

import argparse
import csv
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from typing import TypedDict

from .audit_rc9_data_dispositions import (
    rule_key,
    verify_officer_retired_publishers,
    verify_rule_receipts,
)
from .rule_body_display_overlay_rc9 import write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS, options_shape
from .rule_data_guards import (
    MARKUP,
    VARIABLE,
    check_rule_text,
    rule_text_alternatives,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
    rule_rows,
)

MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS = Path(__file__).with_name(f'{Path(__file__).stem}_witness.json')
CONTROL_FIELDS = ('trigger', 'conditions', 'script', 'options')
TARGET_IDS = (
    'ome_greeting',
    'ome_greetingMerc',
    'ome_greetingMercPlayerWasJerk',
    'ome_greetingAdmin',
    'ome_hireNoSel',
    'ome_hireNoSelJerk',
    'ome_hireNoSel2',
)
MANIFEST_COLUMNS = [
    'scope',
    'id',
    'stock_json',
    'rc8_original_json',
    'rc8_translation_json',
    'approved_zh_json',
    'base_options_json',
]
BUCKETS = {
    'PickGreeting': 231,
    'PopulateOptionsHire': 5,
    'HireOptionSet': 3,
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
}
CLOSURE_REF = re.compile(
    r'\b(?:ome_\w+|PopulateOptionsHire|HireOptionSet)\b|\$wasJerkToMerc\b'
)
MIN_BASELINE_RECEIPTS = 14059


class VariantInfo(TypedDict):
    index: int
    paragraphs: int
    double_newlines: int
    newlines: int
    variables: list[str]
    en: str
    zh: str


class VariantCensus(TypedDict):
    key: str
    trigger: str
    conditions: str
    script: str
    alt_count: int
    alternatives: list[VariantInfo]


class Witness(TypedDict):
    bucket_counts: dict[str, int]
    closure_buckets: dict[str, list[str]]
    external_refs: dict[str, dict[str, str]]
    retired_publishers: list[str]
    legacy_deny_texts: list[str]
    preexisting_ome_writes: dict[str, dict[str, str]]
    variants: dict[str, VariantCensus]


@dataclass(frozen=True)
class ManifestData:
    routes: Rows
    approvals: list[Approval]
    old_texts: dict[str, str]
    base_options: dict[str, str]


def read_witness(path: Path = WITNESS) -> Witness:
    witness: Witness = json.loads(path.read_text(encoding='utf-8'))
    require(
        witness['bucket_counts'] == BUCKETS
        and witness['closure_buckets'].keys() == BUCKETS.keys(),
        'Ome 基准桶计数或闭包键集漂移',
    )
    require(
        set(witness['retired_publishers']) == {'ome_cantHire', 'ome_wontHireMerc'}
        and set(witness['variants']) == set(TARGET_IDS)
        and set(witness['external_refs']) == {'PersonnelOfficerLookForOfficersSel'},
        '已停用发布器、外部引用或 7 条目标键集合漂移',
    )
    return witness


def _validate_variants(rid: str, en: str, zh: str, expected: VariantCensus) -> None:
    reason = check_rule_text(en, zh)
    require(
        bool(zh.strip()) and en != zh and reason is None,
        f'{rid}: 非有效纯显示正文（{reason}）',
    )
    en_alts = rule_text_alternatives(en)
    zh_alts = rule_text_alternatives(zh)
    require(
        len(en_alts) == len(zh_alts) == expected['alt_count'],
        f'{rid}: OR 备选数量不匹配',
    )
    for idx, (ea, za, alt_spec) in enumerate(
        zip(en_alts, zh_alts, expected['alternatives'], strict=True), start=1
    ):
        require(
            ea.count('\n\n') == za.count('\n\n') == alt_spec['double_newlines']
            and ea.count('\n') == za.count('\n') == alt_spec['newlines']
            and len(ea.split('\n\n'))
            == len(za.split('\n\n'))
            == alt_spec['paragraphs'],
            f'{rid}: 备选 {idx} 段落或换行数量变化',
        )
        evars = VARIABLE.findall(ea)
        zvars = VARIABLE.findall(za)
        require(
            Counter(evars) == Counter(zvars) == Counter(alt_spec['variables'])
            and evars == alt_spec['variables'],
            f'{rid}: 备选 {idx} 动态变量变化',
        )
        require(
            not MARKUP.search(VARIABLE.sub('', ea) + VARIABLE.sub('', za)),
            f'{rid}: 备选 {idx} 含未授权控制标记或特殊引号',
        )
        require(
            ea == alt_spec['en'] and za == alt_spec['zh'],
            f'{rid}: 备选 {idx} 文本与冻结清单不一致',
        )


def read_manifest(
    path: Path = MANIFEST, witness: Witness | None = None
) -> ManifestData:
    if witness is None:
        witness = read_witness()
    routes: Rows = {}
    approvals: list[Approval] = []
    old_texts: dict[str, str] = {}
    base_options: dict[str, str] = {}
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        require(next(rows, []) == MANIFEST_COLUMNS, 'ome_* 清单表头不符')
        for scope, rid, raw_stock, raw_old, raw_donor, raw_zh, raw_opts in rows:
            row = json.loads(raw_stock)
            old_en = json.loads(raw_old)
            donor_zh = json.loads(raw_donor)
            approved_zh = json.loads(raw_zh)
            expected_base_opts = json.loads(raw_opts)
            require(
                rid not in routes
                and rid.startswith('ome_')
                and scope in ('target', 'route')
                and isinstance(row, dict)
                and isinstance(expected_base_opts, str),
                f'{rid}: 清单行格式错误',
            )
            routes[rid] = row
            base_options[rid] = expected_base_opts
            if scope == 'route':
                require(
                    rid not in TARGET_IDS
                    and old_en is None
                    and donor_zh is None
                    and approved_zh is None
                    and set(row) == {'id', *CONTROL_FIELDS},
                    f'{rid}: 非目标路由行含正文载荷',
                )
                continue
            require(
                rid in TARGET_IDS
                and set(row) == {'id', *CONTROL_FIELDS, 'text', 'notes'}
                and isinstance(old_en, str)
                and isinstance(donor_zh, str)
                and isinstance(approved_zh, str)
                and old_en == row['text']
                and donor_zh == approved_zh,
                f'{rid}: 目标正文与 RC8/RC9 同源要求不符',
            )
            _validate_variants(rid, row['text'], approved_zh, witness['variants'][rid])
            old_texts[rid] = old_en
            approvals.append(
                Approval(rule_key(rid, 'text')[2], rid, row['text'], approved_zh)
            )
    require(
        tuple(a.rule_id for a in approvals) == TARGET_IDS and len(routes) == 22,
        '清单须覆盖全部 22 条在役 ome_* 规则及精确 7 条目标正文',
    )
    return ManifestData(routes, approvals, old_texts, base_options)


def check_retired_publishers(rows: Rows, witness: Witness) -> None:
    retired_ids = witness['retired_publishers']
    for rid in retired_ids:
        require(rid not in rows, f'已停用旧军官招募发布器仍被加载：{rid}')
    retired_pattern = re.compile(
        r'(?<![A-Za-z0-9_])(?:'
        + '|'.join(re.escape(rid) for rid in retired_ids)
        + r')(?![A-Za-z0-9_])',
        re.IGNORECASE,
    )
    legacy_texts = [t.casefold() for t in witness['legacy_deny_texts']]
    for rid, row in rows.items():
        for field in ('trigger', 'conditions', 'script', 'text', 'options'):
            active_lines = [
                line
                for line in row[field].splitlines()
                if line.strip() and not line.lstrip().startswith('#')
            ]
            require(
                not any(retired_pattern.search(line) for line in active_lines),
                f'{rid}.{field}: 活跃规则引用已停用发布器',
            )
            blob = '\n'.join(active_lines).casefold()
            for legacy in legacy_texts:
                require(
                    legacy not in blob,
                    f'{rid}.{field}: 活跃规则保留旧满编拒聘文案',
                )


def _check_closure_and_buckets(
    stock: Rows,
    base: Rows,
    routes: Rows,
    witness: Witness,
) -> dict[str, list[str]]:
    ext_refs = witness['external_refs']
    closure_ids = routes.keys() | ext_refs.keys()
    for rid, expected_row in ext_refs.items():
        require(
            stock.get(rid) == expected_row and base.get(rid) == expected_row,
            f'{rid}: 外部关联规则与冻结见证不符',
        )
    for label, rows in (('RC9 原版', stock), ('参与基底', base)):
        for rid, row in rows.items():
            if rid in closure_ids:
                continue
            for field in ('id', *CONTROL_FIELDS):
                active = '\n'.join(
                    line
                    for line in row[field].splitlines()
                    if line.strip() and not line.lstrip().startswith('#')
                )
                require(
                    not CLOSURE_REF.search(active),
                    f'{label} {rid}.{field}: 出现未建模的 ome_* 闭包引用',
                )
    runtime_buckets: dict[str, list[str]] = {}
    for trigger, expected_count in witness['bucket_counts'].items():
        stock_ids = [rid for rid, r in stock.items() if r['trigger'] == trigger]
        base_ids = [rid for rid, r in base.items() if r['trigger'] == trigger]
        require(
            len(stock_ids) == expected_count and stock_ids == base_ids,
            f'{trigger}: 规则桶大小或顺序漂移',
        )
        require(
            [
                (rid, stock[rid]['conditions'], options_shape(stock[rid]['options']))
                for rid in stock_ids
            ]
            == [
                (rid, base[rid]['conditions'], options_shape(base[rid]['options']))
                for rid in base_ids
            ],
            f'{trigger}: 全桶条件或选项结构漂移',
        )
        expected_closure = witness['closure_buckets'][trigger]
        if trigger in ('PopulateOptionsHire', 'HireOptionSet', 'FireAllIntercept'):
            require(
                stock_ids == expected_closure,
                f'{trigger}: 规则桶闭包成员或顺序漂移',
            )
        else:
            actual_closure = [
                rid for rid in stock_ids if rid.startswith('ome_') or rid in ext_refs
            ]
            require(
                actual_closure == expected_closure,
                f'{trigger}: 相关闭包成员或顺序漂移',
            )
        runtime_buckets[trigger] = stock_ids
    return runtime_buckets


def guard(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    keys: set[str],
    manifest: ManifestData,
    witness: Witness,
) -> dict[str, object]:
    require(len(stock) == 10627 and list(stock) == list(base), '全表规则 ID 或顺序漂移')
    runtime_buckets = _check_closure_and_buckets(stock, base, manifest.routes, witness)
    check_retired_publishers(stock, witness)
    check_retired_publishers(base, witness)
    verify_officer_retired_publishers(stock)
    verify_officer_retired_publishers(base)

    active_ome_stock = {rid for rid in stock if rid.startswith('ome_')}
    require(active_ome_stock == manifest.routes.keys(), '在役 ome_* 规则集漂移')

    for rid, expected in manifest.routes.items():
        s_row, b_row = stock[rid], base[rid]
        for field in ('id', 'trigger', 'conditions', 'script'):
            require(
                s_row[field] == expected[field] and b_row[field] == expected[field],
                f'{rid}.{field}: 原版或基底控制字段漂移',
            )
        require(
            s_row['options'] == expected['options']
            and options_shape(s_row['options']) == options_shape(b_row['options'])
            and b_row['options'] == manifest.base_options[rid],
            f'{rid}.options: 选项结构或基底译文漂移',
        )

    for rid, pre in witness['preexisting_ome_writes'].items():
        for field, val in pre.items():
            require(
                rule_key(rid, field)[2] in keys and base[rid][field] == val,
                f'{rid}.{field}: 既有 ome_* 写入或台账漂移',
            )

    for approval in manifest.approvals:
        rid, key, en, zh = (
            approval.rule_id,
            approval.key,
            approval.source,
            approval.translation,
        )
        require(
            key not in keys
            and stock[rid] == old.get(rid)
            and base[rid] == stock[rid]
            and base[rid]['text'] == en
            and donor.get(rid) == (stock[rid] | {'text': zh}),
            f'{rid}: RC8、RC9、基底或旧译不满足同源与未写入门槛',
        )
        _validate_variants(rid, en, zh, witness['variants'][rid])

    return {
        'native-witness.json': {
            'buckets': runtime_buckets,
            'retired_publishers': witness['retired_publishers'],
            'legacy_deny_texts': witness['legacy_deny_texts'],
            'variants': witness['variants'],
            'expected_options': {
                'stock': {rid: stock[rid]['options'] for rid in manifest.routes},
                'baseline': {rid: base[rid]['options'] for rid in manifest.routes},
                'overlay': {rid: base[rid]['options'] for rid in manifest.routes},
            },
            'preexisting_texts': {
                'stock': {
                    'ome_greetingMercPlayerWasJerkReject': stock[
                        'ome_greetingMercPlayerWasJerkReject'
                    ]['text']
                },
                'baseline': {
                    'ome_greetingMercPlayerWasJerkReject': base[
                        'ome_greetingMercPlayerWasJerkReject'
                    ]['text']
                },
                'overlay': {
                    'ome_greetingMercPlayerWasJerkReject': base[
                        'ome_greetingMercPlayerWasJerkReject'
                    ]['text']
                },
            },
        }
    }


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, structured)),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES
        and stock.is_file()
        and all((structured / jar).is_file() for jar in JARS),
        '缺少 RC9 原版 rules.csv 或四个权威 Jar',
    )
    witness = read_witness()
    manifest = read_manifest(witness=witness)
    before = baseline / 'overlay' / RULES
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )

    def check(s: str, b: str, keys: set[str]) -> dict[str, object]:
        require((s, b) == (raw_stock, raw_base), '读取时原版或基底改变')
        evidence = guard(stock_rows, base_rows, old, donor, keys, manifest, witness)
        verify_rule_receipts(
            stock_rows, base_rows, {('csv', RULES, key) for key in keys}
        )
        return evidence

    with TemporaryDirectory(prefix='ome-bodies-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        count, total = write_layer(
            baseline,
            stock,
            stage,
            manifest.approvals,
            check,
            structured_jars=structured,
        )
        require(
            count == 7 and total - count >= MIN_BASELINE_RECEIPTS,
            f'基底须包含 {MIN_BASELINE_RECEIPTS} 或兼容后续层',
        )
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        again, changes, already = apply_batch(
            raw_after, raw_stock, manifest.approvals, column='text'
        )
        require(
            again == raw_after and not changes and len(already) == count,
            '二次拼接漂移',
        )
        after = rule_rows(raw_after)
        approved = {a.rule_id: a.translation for a in manifest.approvals}
        require(
            list(after) == list(base_rows)
            and all(
                after[rid]
                == (row | {'text': approved[rid]} if rid in approved else row)
                for rid, row in base_rows.items()
            ),
            '试写改变了非批准单元格',
        )
        stage.rename(out)
    return count, total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (OSError, ValueError, KeyError, IndexError, csv.Error) as exc:
        parser.error(str(exc))
    print(f'PASS {total - count} + {count} = {total}; 673 unchanged data files')


if __name__ == '__main__':
    main()

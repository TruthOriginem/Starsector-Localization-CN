"""Materialize audited RC9 data candidates on an isolated upstream tree."""

import argparse
import base64
import csv
import io
import json
import re
import warnings
from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TypeAlias

from para_tranz.java_loader.java_file import JavaSourceFile
from para_tranz.json_loader.alexson.lexer import Lexer
from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.json_loader.alexson.syntax_tree import Array, BlockNode, Object
from para_tranz.json_loader.alexson.syntax_tree import String as AlexString
from para_tranz.json_loader.json_file import (
    _ALEXSON_CONFIG,
    _parse_exact_path,
    _parse_path_segments,
    _traverse_path,
)
from para_tranz.temporary_scripts.design_type_aliases import (
    PALETTE,
    SETTINGS,
    add_design_type_aliases,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    BEGIN_CONVERSATION_LITERAL,
    BORNANEW_BODY_ROUTES,
    BORNANEW_OPTION_GATE,
    BORNANEW_TRIGGER,
    CARGO_BODY_RULES,
    CARGO_SHUTTLE_TRIGGER,
    FIRE_ALL_BODY_ROUTES,
    FIRE_ALL_INTERCEPT,
    RuleDispatchAudit,
    cargo_special_items_match,
    check_options,
    fire_all_option_layout,
    guard_rule,
    repair_person_token_case,
    rule_rows,
    rule_text_alternatives,
    script_witnesses,
)
from para_tranz.utils.mapping import (
    PARA_TRANZ_MAP,
    CsvMapItem,
    JavaMapItem,
    JsonMapItem,
    TxtMapItem,
)
from para_tranz.utils.util import replace_weird_chars

RULES = 'data/campaign/rules.csv'
MANTICORE = 'data/hulls/skins/manticore_pather.skin'
CANDIDATES = {'unchanged_file_candidate', 'same_key_same_source_candidate'}
CSV_FIELD = re.compile(r'"(?:[^"]|"")*"|[^,\r\n]*')
NEWLINE = re.compile(r'\r\n?|\n')
DataMap: TypeAlias = CsvMapItem | JsonMapItem | JavaMapItem | TxtMapItem


class ReviewRequired(ValueError):
    """The file/key cannot be established by the current automatic checks."""


@dataclass(frozen=True)
class Site:
    start: int
    end: int
    value: str


@dataclass(frozen=True)
class Candidate:
    kind: str
    path: str
    key: str
    status: str
    source: str
    translation: str
    target: str | None


def normalize(text: str) -> str:
    return NEWLINE.sub('\n', text)


def splice(text: str, edits: list[tuple[Site, str]]) -> str:
    parts = []
    end = 0
    for site, replacement in sorted(edits, key=lambda edit: edit[0].start):
        if not end <= site.start <= site.end <= len(text):
            raise ReviewRequired('重叠或无效的写入区间')
        parts.extend((text[end : site.start], replacement))
        end = site.end
    return ''.join([*parts, text[end:]])


def csv_fields(raw: str, offset: int, row: list[str]) -> list[Site]:
    fields = []
    start = 0
    for value in row:
        match = CSV_FIELD.match(raw, start)
        if not match:
            raise ReviewRequired('无法定位 CSV 字段')
        token = match[0]
        end = match.end()
        decoded = token[1:-1].replace('""', '"') if token.startswith('"') else token
        if decoded != value or (end < len(raw) and raw[end] != ','):
            raise ReviewRequired('CSV 字段边界或原值不一致')
        fields.append(Site(offset + start, offset + end, value))
        start = end + 1
    if start != len(raw) + 1:
        raise ReviewRequired('CSV 记录未完整分列')
    return fields


def csv_sites(text: str, path: str, item: CsvMapItem) -> dict[str, Site]:
    lines = io.StringIO(text, newline='').readlines()
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    rows = csv.reader(lines)
    header = next(rows)
    id_cols = item.id_column_name
    names = [id_cols] if isinstance(id_cols, str) else id_cols
    columns = {name: header.index(name) for name in (*names, *item.text_column_names)}
    sites = {}
    prev = rows.line_num
    for row in rows:
        start, end = offsets[prev], offsets[rows.line_num]
        prev = rows.line_num
        if not row or row[0].startswith('#'):
            continue
        ids = tuple(
            row[columns[name]] if columns[name] < len(row) else '' for name in names
        )
        if not any(ids):
            continue
        row_id = ids[0] if len(ids) == 1 else str(ids)
        fields = csv_fields(
            text[start:end].removesuffix('\n').removesuffix('\r'), start, row
        )
        for name in item.text_column_names:
            index = columns[name]
            if index >= len(fields):
                continue
            key = f'{Path(path).name}#{row_id}${name}'
            if key in sites:
                raise ReviewRequired(f'重复 CSV 定位键：{key}')
            sites[key] = fields[index]
    return sites


class SpannedLexer(Lexer):
    def __init__(self, text: str):
        super().__init__(text)
        self.strings: list[Site] = []

    def string(self):
        start = self.pos
        token = super().string()
        self.strings.append(Site(start, self.pos, token.value))
        return token


def json_sites(text: str, path: str, item: JsonMapItem) -> dict[str, Site]:
    # Alexson 通过通用换行读取。这里把归一化后的词法位置投回原始文件。
    normalized = normalize(text)
    lexer = SpannedLexer(normalized)
    lexer.tokenize()
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        root = AlexsonParser(normalized, _ALEXSON_CONFIG).parse()

    def strings(node):
        if isinstance(node, BlockNode):
            for child in node.children:
                yield from strings(child)
        elif isinstance(node, AlexString) and node.quoted:
            yield node

    crlf = [match.start() for match in re.finditer(r'\r\n', text)]
    # 每个 CRLF 在归一化坐标中少占一个字符。
    positions = [pos - i for i, pos in enumerate(crlf)]
    by_node = {}
    for node, site in zip(strings(root), lexer.strings, strict=True):
        if node.value != site.value:
            raise ReviewRequired('Alexson 字符串节点和词法位置不一致')
        start = site.start + bisect_left(positions, site.start)
        end = site.end + bisect_left(positions, site.end)
        by_node[id(node)] = Site(start, end, site.value)

    sites = {}
    for expr in item.text_paths:
        for json_path, parent, accessor, rename in _traverse_path(
            root, _parse_path_segments(expr), '$'
        ):
            if rename:
                continue
            if isinstance(parent, Object) and isinstance(accessor, str):
                node = parent[accessor]
            elif isinstance(parent, Array) and isinstance(accessor, int):
                node = parent[accessor]
            else:
                raise ReviewRequired('Alexson 访问路径类型不符')
            if (site := by_node.get(id(node))) is not None:
                key = f'{path}{json_path}'
                if key in sites and sites[key] != site:
                    raise ReviewRequired(f'重复 Alexson 定位键：{key}')
                sites[key] = site
    return sites


def java_sites(text: str, path: str, item: JavaMapItem) -> dict[str, Site]:
    literals = JavaSourceFile._parse_string_literals(text)
    # 复用现有工具的白名单和键生成逻辑，不读取默认工作区文件。
    source = JavaSourceFile.__new__(JavaSourceFile)
    source.path = Path(path)
    source.map_item = item
    source.original_literals = source.translation_literals = literals
    sites = {}
    for occurrence in source._get_included_string_occurrences():
        literal = occurrence.original_literal
        ordinal = (
            occurrence.occurrence_index if occurrence.include_occurrence_index else None
        )
        key = source.generate_string_key(literal, ordinal)
        if key in sites:
            raise ReviewRequired(f'重复 Java 定位键：{key}')
        sites[key] = Site(literal.start, literal.end, literal.value)
    return sites


def index(text: str, path: str, item: DataMap) -> dict[str, Site]:
    if isinstance(item, CsvMapItem):
        return csv_sites(text, path, item)
    if isinstance(item, JsonMapItem):
        return json_sites(text, path, item)
    if isinstance(item, JavaMapItem):
        return java_sites(text, path, item)
    if isinstance(item, TxtMapItem):
        return {path: Site(0, len(text), normalize(text))}
    raise ReviewRequired('未映射的文件类型')


def audit_value(value: str, item: DataMap) -> str:
    value = normalize(value)
    if isinstance(item, CsvMapItem):
        return replace_weird_chars(value).replace('\\n', '^n')
    return value.replace('\\n', '\n')


def java_layout_equivalent(before: str, after: str, *, allow_edge_space: bool) -> bool:
    if normalize(before) == normalize(after):
        return True
    if not allow_edge_space:
        return False
    return [line.strip(' \t') for line in normalize(before).split('\n')] == [
        line.strip(' \t') for line in normalize(after).split('\n')
    ]


def check_manticore_history(old: str, translated: str, target: str) -> str:
    # RC8 ends with a valid `},` followed by one stray line containing `}`.
    # Strip that line only for old-source inspection, never write the edit to RC8.
    fixed, count = re.subn(r'(?<=\n)[ \t]*}[ \t]*(?:\r?\n)?\Z', '', old)
    if count != 1 or not re.search(r'},\s*\Z', fixed):
        raise ReviewRequired('旧战舰皮肤文件末尾不符合已核对的形态')
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        for doc in (fixed, translated, target):
            obj = (
                AlexsonParser(normalize(doc), _ALEXSON_CONFIG).parse().get_primary_obj()
            )
            if not isinstance(obj, Object) or any(
                name not in obj.dict
                or not isinstance(node := obj[name], AlexString)
                or node.value != value
                for name, value in (
                    ('baseHullId', 'manticore'),
                    ('skinHullId', 'manticore_luddic_path'),
                )
            ):
                raise ReviewRequired('战舰皮肤的基础型号或皮肤 ID 不一致')
    return fixed


def materialize(
    old: str,
    translated: str,
    new: str,
    path: str,
    item,
    rows: list[Candidate],
    *,
    cargo: bool = False,
    bornanew: bool = False,
) -> tuple[str, list[str], dict[str, str]]:
    if path == MANTICORE and any(row.status == 'review_parse_warning' for row in rows):
        old = check_manticore_history(old, translated, new)
    rule_inputs = (
        tuple(rule_rows(text) for text in (old, translated, new))
        if path == RULES
        else ()
    )
    dispatch = RuleDispatchAudit(rule_inputs[2]) if rule_inputs else None
    if bornanew and (dispatch is None or not dispatch.bornanew_stock_routes):
        raise ValueError('Bornanew 前置校验失败：需要完整且未改动的 RC9 原版派发布局')
    sites = index(new, path, item)
    old_sites = sites if old == new else index(old, path, item)
    if isinstance(item, JavaMapItem):
        if old != new:
            raise ReviewRequired('Java 原文文件发生变化')
        en = JavaSourceFile._parse_string_literals(old)
        zh = JavaSourceFile._parse_string_literals(translated)

        def mask(text, literals):
            # Keep a marker to prevent accidental merging with neighboring tokens.
            return splice(
                text, [(Site(v.start, v.end, v.value), '""') for v in literals]
            )

        # Inspect original bytes before masking, including inside ordinary literals.
        has_special_lexing = any(
            mark in text for text in (old, translated) for mark in ('"""', '\\u')
        )
        if len(en) != len(zh) or not java_layout_equivalent(
            mask(old, en), mask(translated, zh), allow_edge_space=not has_special_lexing
        ):
            raise ReviewRequired('RC8 原译 Java 字符串外的源码不一致')
        translated_sites = {
            v.start: Site(w.start, w.end, w.value) for v, w in zip(en, zh, strict=True)
        }
        old_zh = {key: translated_sites[site.start] for key, site in old_sites.items()}
    else:
        old_zh = index(translated, path, item)

    def structure(text: str, fields: dict[str, Site]):
        masked = splice(text, [(site, '""') for site in set(fields.values())])
        return (
            AlexsonParser(normalize(masked), _ALEXSON_CONFIG).parse().to_dict_or_array()
        )

    have_positional_json = isinstance(item, JsonMapItem) and any(
        not row.key.endswith('#key')
        and any(isinstance(seg, int) for seg in _parse_exact_path(row.key[len(path) :]))
        for row in rows
    )
    old_structure_matches = not have_positional_json or structure(
        old, old_sites
    ) == structure(translated, old_zh)
    palette_rows = []
    edits = []
    expected = {key: site.value for key, site in sites.items()}
    written = []
    held = {}
    for row in rows:
        if row.status == 'unchanged_file_candidate' and old != new:
            raise ValueError(f'台账中的同文件前提不成立：{path}')
        if row.key.endswith('#key'):
            if (
                isinstance(item, JsonMapItem)
                and path == SETTINGS
                and row.key.startswith(f'{path}$.{PALETTE}')
            ):
                segments = _parse_exact_path(row.key[len(path) : -len('#key')])
                if segments == [PALETTE, row.source] and row.source == row.target:
                    palette_rows.append(row)
                    continue
            held[row.key] = 'JSON 键重命名须核对用法和旁路引用'
            continue
        if (
            isinstance(item, JsonMapItem)
            and any(
                isinstance(seg, int) for seg in _parse_exact_path(row.key[len(path) :])
            )
            and (old != new or not old_structure_matches)
        ):
            held[row.key] = 'JSON 位置键的原文文件或旧译结构不一致'
            continue
        if row.key not in sites or row.key not in old_sites or row.key not in old_zh:
            held[row.key] = '实际定位未命中'
            continue
        site = sites[row.key]
        en_site, zh_site = old_sites[row.key], old_zh[row.key]
        if (
            normalize(site.value) != normalize(en_site.value)
            or audit_value(site.value, item) != row.target
            or audit_value(en_site.value, item) != row.source
            or audit_value(zh_site.value, item) != row.translation
            or normalize(site.value) == normalize(zh_site.value)
        ):
            held[row.key] = '复读原文或译文与台账不一致'
            continue
        lexeme = translated[zh_site.start : zh_site.end]
        value = zh_site.value
        if rule_inputs:
            rule, column = row.key.removeprefix('rules.csv#').rsplit('$', 1)
            orig_rule, loc_rule, target_rule = (table[rule] for table in rule_inputs)
            if error := guard_rule(
                orig_rule,
                loc_rule,
                target_rule,
                column,
                dispatch,
                cargo=cargo,
                bornanew=bornanew,
            ):
                fixed = (
                    repair_person_token_case(
                        orig_rule[column], value, target_rule['script']
                    )
                    if column == 'text'
                    and error.endswith('变量拼写或次数不同')
                    and target_rule['script'] == loc_rule['script']
                    else None
                )
                if fixed is None or guard_rule(
                    orig_rule,
                    dict(loc_rule, text=normalize(fixed)),
                    target_rule,
                    column,
                    dispatch,
                ):
                    held[row.key] = error
                    continue
                value = fixed
                lexeme = (
                    '"' + value.replace('"', '""') + '"'
                    if lexeme.startswith('"')
                    else value
                )
        edits.append((site, lexeme))
        expected[row.key] = value
        written.append(row.key)

    result = splice(new, edits)
    if isinstance(item, JavaMapItem):
        values = {site.start: expected[key] for key, site in sites.items()}
        expected_literals = [values.get(v.start, v.value) for v in en]
        if [
            v.value for v in JavaSourceFile._parse_string_literals(result)
        ] != expected_literals:
            raise ValueError(f'写入后 Java 字面量回读不符：{path}')
    else:
        after = index(result, path, item) if edits else sites
        if {key: site.value for key, site in after.items()} != expected:
            raise ValueError(f'写入后完整词条回读不符：{path}')
    if isinstance(item, CsvMapItem) and edits:
        # 用独立 CSV reader 复验行列边界，避免首尾空字段、引号改变行结构。
        before_records = list(csv.reader(io.StringIO(new, newline='')))
        after_records = list(csv.reader(io.StringIO(result, newline='')))
        if [len(r) for r in before_records] != [len(r) for r in after_records]:
            raise ValueError(f'写入改变 CSV 行列结构：{path}')
        if sum(
            a != b
            for u, v in zip(before_records, after_records, strict=True)
            for a, b in zip(u, v, strict=True)
        ) != len(written):
            raise ValueError(f'实际变化的 CSV 字段数与清单不符：{path}')
    if palette_rows:
        pairs = {row.source: row.translation for row in palette_rows}
        if len(pairs) != len(palette_rows):
            raise ValueError('重复设计色映射')
        try:
            result = add_design_type_aliases(old, translated, result, pairs)
        except (ValueError, UserWarning) as error:
            held.update({row.key: str(error) for row in palette_rows})
        else:
            written.extend(row.key for row in palette_rows)
    return result, written, held


def b64_tsv(parts: tuple[str, ...]) -> str:
    return (
        '\t'.join(
            base64.b64encode(part.encode('utf-8')).decode('ascii') for part in parts
        )
        + '\n'
    )


def verify_rule_batch_delta(
    baseline: Path,
    result: str,
    item: CsvMapItem,
    report: list[list[str]],
    *,
    batch: str,
    version: str,
    writes: int,
    rule_ids: Collection[str],
) -> None:
    """Require an exact ledger delta and byte-identical CSV outside approved text."""
    prior = json.loads((baseline / 'result.json').read_text(encoding='utf-8'))
    expected = {f'rules.csv#{ident}$text' for ident in rule_ids}
    changed = set()
    if len(prior) != len(report) or len({row[2] for row in prior}) != len(prior):
        raise ValueError(f'{version} 台账行数或唯一键不符')
    for old, new in zip(prior, report, strict=True):
        if old[:3] != new[:3] or old[:2] != ['csv', RULES]:
            raise ValueError(f'{version} 台账条目或顺序不符')
        if old != new:
            if not (old[3].startswith('正文关联脚本') and new[3] == 'verified_write'):
                raise ValueError(f'{version} 台账状态不应变化：{old[2]}')
            changed.add(old[2])
    if (
        changed != expected
        or sum(row[3] == 'verified_write' for row in prior) != writes
    ):
        raise ValueError(
            f'相对 {version} 应恰好写入 {len(expected)} 条指定正文（{batch}）'
        )
    prior_csv = (
        (baseline / 'overlay' / RULES)
        .read_bytes()
        .decode('utf-8', errors='surrogateescape')
    )
    before, after = (csv_sites(text, RULES, item) for text in (prior_csv, result))
    if (
        not expected <= before.keys() & after.keys()
        or any(before[key].value == after[key].value for key in expected)
        or splice(prior_csv, [(before[key], '') for key in expected]).encode(
            'utf-8', errors='surrogateescape'
        )
        != splice(result, [(after[key], '') for key in expected]).encode(
            'utf-8', errors='surrogateescape'
        )
    ):
        raise ValueError(f'相对 {version} 的 CSV 字节差异不限于 {len(expected)} 条正文')


def fire_all_route_witnesses(
    audit: RuleDispatchAudit,
    patched: dict[str, dict[str, str]],
    written_roots: set[str],
) -> list[dict[str, str | bool]]:
    if not written_roots:
        return []
    triggers = {FIRE_ALL_BODY_ROUTES[ident] for ident in written_roots}
    rows = []
    for ident, stock in audit.rows.items():
        root = ident in written_roots
        if not root and stock['trigger'] not in triggers | {FIRE_ALL_INTERCEPT}:
            continue
        overlay = patched[ident]
        layout = fire_all_option_layout(stock['options'])
        if (
            any(
                stock[field] != overlay[field]
                for field in ('id', 'trigger', 'conditions', 'script')
            )
            or layout is None
            or layout != fire_all_option_layout(overlay['options'])
            or (not root and stock['text'] != overlay['text'])
        ):
            raise ValueError(f'FireAll 回归夹具的派发或选项布局不一致：{ident}')
        rows.append(
            dict(
                stock,
                candidate=root,
                localized=overlay['text'],
                overlay_options=overlay['options'],
            )
        )
    return rows


def cargo_body_witnesses(
    audit: RuleDispatchAudit,
    patched: dict[str, dict[str, str]],
    written: list[str],
) -> list[tuple[str, ...]]:
    roots = {
        key.removeprefix('rules.csv#').removesuffix('$text')
        for key in written
        if key.endswith('$text')
    } & CARGO_BODY_RULES.keys()
    witnesses = []
    if 'kdKPAudienceAcceptSel' in roots:
        overlay_audit = RuleDispatchAudit(patched)
        if not overlay_audit.cargo_shuttle_bucket_matches or any(
            check_options(stock['options'], patched[stock['id']]['options'])
            for stock in audit.by_trigger[CARGO_SHUTTLE_TRIGGER]
        ):
            raise ValueError('交易回归夹具的穿梭机派发不一致')
    for ident in sorted(roots):
        stock, overlay = audit.rows[ident], patched[ident]
        commands = audit.cargo_body_commands(stock)
        if (
            not commands
            or stock['text'] == overlay['text']
            or any(
                stock[field] != overlay[field]
                for field in ('trigger', 'conditions', 'script')
            )
            or (
                stock['options'] != overlay['options']
                and check_options(stock['options'], overlay['options'])
            )
        ):
            raise ValueError(f'交易回归夹具的条件、脚本或选项布局不一致：{ident}')
        witness = '\n'.join(commands)
        witnesses.append(
            (
                'amount_scope' if '$' in witness else 'literal',
                ident,
                witness,
                stock['text'],
                overlay['text'],
            )
        )
    return witnesses


def bornanew_body_witness(
    stock: RuleDispatchAudit, patched: dict[str, dict[str, str]], written: list[str]
) -> dict:
    """Link the approved text pairs and the entire bucket to the native RC9 replay."""
    overlay = RuleDispatchAudit(patched)
    before = stock.by_trigger[BORNANEW_TRIGGER]
    after = overlay.by_trigger[BORNANEW_TRIGGER]
    expected = {f'rules.csv#{ident}$text' for ident in BORNANEW_BODY_ROUTES}
    if not (
        stock.bornanew_stock_routes
        and overlay.bornanew_route_shapes()
        and expected <= set(written)
        and [(row['id'], row['conditions']) for row in before]
        == [(row['id'], row['conditions']) for row in after]
    ):
        raise ValueError('Bornanew 回归夹具的完整规则桶或正文批次不一致')
    # The stock signature fixes the executable layout. Do not send a reduced
    # bucket to the replay: even a foreign row may run a predicate before its gate.
    index = []
    routes: dict[str, list[str]] = {
        o: [] for route in BORNANEW_BODY_ROUTES.values() for o in route
    }
    for row in before:
        conditions = [
            line.strip()
            for line in row['conditions'].split('\n')
            if line.strip() and not line.strip().startswith('#')
        ]
        gate, option = next(
            (
                (i, match[1])
                for i, condition in enumerate(conditions)
                if (match := BORNANEW_OPTION_GATE.fullmatch(condition))
            ),
            (-1, None),
        )
        index.append([row['id'], conditions, gate, option])
        if option is not None and option in routes:
            routes[option].append(row['id'])
    bodies = {
        ident: [stock.rows[ident]['text'], patched[ident]['text']]
        for ident in BORNANEW_BODY_ROUTES
    }
    if any(english == chinese for english, chinese in bodies.values()):
        raise ValueError('Bornanew 回归夹具缺少译文')
    return {
        'idx': index,
        'routes': routes,
        'roots': bodies,
    }


def write_rule_witnesses(
    output: Path,
    base: str,
    result: str,
    legacy: str,
    written: list[str],
    *,
    cargo: bool = False,
    bornanew: bool = False,
):
    original, patched, archived = map(rule_rows, (base, result, legacy))
    token_repairs = []
    conversations: set[str] = set()
    body_audit = RuleDispatchAudit(original)
    body_witnesses: set[tuple[str, ...]] = set()
    fire_all_roots: set[str] = set()
    with (
        (output / 'add-text-small.tsv').open(
            'w', encoding='utf-8', newline='\n'
        ) as scripts,
        (output / 'text-alternatives.tsv').open(
            'w', encoding='utf-8', newline='\n'
        ) as alternatives,
    ):
        for key in written:
            rule, field = key.removeprefix('rules.csv#').rsplit('$', 1)
            before, after = original[rule][field], patched[rule][field]
            if field in ('script', 'text'):
                conversations.update(
                    command
                    for line in original[rule]['script'].splitlines()
                    if BEGIN_CONVERSATION_LITERAL.fullmatch(command := line.strip())
                )
            if field == 'script':
                for witness in script_witnesses(rule, before, after):
                    scripts.write(b64_tsv(witness))
            elif field == 'text':
                if body_audit.allows_fire_all_body(original[rule]):
                    fire_all_roots.add(rule)
                previous = archived[rule][field]
                if after != previous:
                    if after != repair_person_token_case(
                        before, previous, original[rule]['script']
                    ):
                        raise ValueError(f'正文与旧译的差异不符合变量修复规则：{rule}')
                    token_repairs.append(b64_tsv((rule, before, previous, after)))
                if len(rule_text_alternatives(before)) > 1:
                    alternatives.write(b64_tsv((rule, before, after)))
                body_witnesses.update(
                    (rule, owner, family, line)
                    for owner, family, line in body_audit.body_witnesses(original[rule])
                )
    if fire_all_rows := fire_all_route_witnesses(body_audit, patched, fire_all_roots):
        (output / 'fire-all-routes.json').write_text(
            json.dumps(fire_all_rows, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    if cargo:
        (output / 'cargo-bodies.tsv').write_text(
            ''.join(
                b64_tsv(witness)
                for witness in cargo_body_witnesses(body_audit, patched, written)
            ),
            encoding='utf-8',
            newline='\n',
        )
    if bornanew:
        (output / 'bornanew-bodies.json').write_text(
            json.dumps(
                bornanew_body_witness(body_audit, patched, written), ensure_ascii=False
            )
            + '\n',
            encoding='utf-8',
            newline='\n',
        )
    (output / 'rule-body-command-families.tsv').write_text(
        ''.join(b64_tsv(witness) for witness in sorted(body_witnesses)),
        encoding='utf-8',
        newline='\n',
    )
    (output / 'person-token-case.tsv').write_text(
        ''.join(token_repairs), encoding='utf-8', newline='\n'
    )
    (output / 'begin-conversation.txt').write_text(
        ''.join(f'{command}\n' for command in sorted(conversations)),
        encoding='utf-8',
        newline='\n',
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('old', 'translation', 'target', 'inventory', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        '--rules', action='store_true', help='只处理经规则结构检查的显示文本'
    )
    baselines = parser.add_mutually_exclusive_group()
    baselines.add_argument(
        '--fire-all-baseline',
        type=Path,
        help='只与 --rules 联用：核对指定 v11 批次的 7,873 条及 18 处正文差分',
    )
    baselines.add_argument(
        '--cargo-baseline',
        type=Path,
        help='只与 --rules 联用：启用 18 条交易正文，并与 7,891 条 v12 批次核对',
    )
    baselines.add_argument(
        '--bornanew-baseline',
        type=Path,
        help='只与 --rules 联用：启用 14 条 Bornanew 正文，并与 7,909 条 v13 批次核对',
    )
    args = parser.parse_args()
    baseline = args.bornanew_baseline or args.cargo_baseline or args.fire_all_baseline
    bornanew = args.bornanew_baseline is not None
    cargo = bornanew or args.cargo_baseline is not None
    if baseline and not args.rules:
        parser.error('批次基线需要 --rules')
    output = args.output.resolve()
    if any(
        output.is_relative_to(root.resolve())
        for root in (args.old, args.translation, args.target, baseline)
        if root is not None
    ):
        parser.error('输出必须在所有源树之外')
    items = defaultdict(list)
    for item in PARA_TRANZ_MAP:
        if isinstance(item, (CsvMapItem, JsonMapItem, JavaMapItem, TxtMapItem)):
            for path in args.target.glob(item.path):
                items[path.relative_to(args.target).as_posix()].append(item)
    candidates = defaultdict(list)
    seen = set()
    for raw in json.loads(args.inventory.read_text(encoding='utf-8')):
        row = Candidate(*raw)
        rule_candidate = (
            row.path == RULES
            and row.status in CANDIDATES | {'review_rule_action_or_markup'}
            and row.key.endswith(('$options', '$text', '$script'))
        )
        plain_candidate = (row.status in CANDIDATES and row.path != RULES) or (
            row.path == MANTICORE and row.status == 'review_parse_warning'
        )
        if rule_candidate if args.rules else plain_candidate:
            path = PurePosixPath(row.path)
            identity = (row.path, row.key)
            if (
                path.is_absolute()
                or '..' in path.parts
                or row.path not in items
                or identity in seen
            ):
                parser.error(f'无效或重复的候选：{identity}')
            candidates[row.path].append(row)
            seen.add(identity)
    if baseline and set(candidates) != {RULES}:
        parser.error('批次基线需要 rules.csv 的迁移台账')
    if cargo:
        specs = args.target / 'data/campaign/special_items.csv'
        if not specs.is_file() or not cargo_special_items_match(
            specs.read_text(encoding='utf-8-sig', errors='surrogateescape')
        ):
            parser.error('交易批次需要 RC9 原版特殊物品的名称和插件')
    output.mkdir(exist_ok=False)
    report = []
    for path, rows in sorted(candidates.items()):
        if len(items[path]) != 1:
            raise ValueError(f'文件存在多个映射：{path}')

        def read(root: Path) -> str:
            return (root / path).read_bytes().decode('utf-8', errors='surrogateescape')

        try:
            result, written, held = materialize(
                read(args.old),
                read(args.translation),
                read(args.target),
                path,
                items[path][0],
                rows,
                cargo=cargo,
                bornanew=bornanew,
            )
        except (ReviewRequired, UserWarning, csv.Error, StopIteration) as exc:
            result, written, held = '', [], {row.key: str(exc) for row in rows}
        for row in rows:
            report.append(
                [row.kind, path, row.key, held.get(row.key, 'verified_write')]
            )
        if baseline:
            item = items[path][0]
            if path != RULES or not isinstance(item, CsvMapItem):
                raise ValueError('批次差分必须使用 rules.csv 映射')
            if bornanew:
                label, version, writes, ids = (
                    'Bornanew',
                    'v13',
                    7909,
                    BORNANEW_BODY_ROUTES,
                )
            elif cargo:
                label, version, writes, ids = '交易', 'v12', 7891, CARGO_BODY_RULES
            else:
                label, version, writes, ids = (
                    'FireAll',
                    'v11',
                    7873,
                    FIRE_ALL_BODY_ROUTES,
                )
            verify_rule_batch_delta(
                baseline,
                result,
                item,
                report,
                batch=label,
                version=version,
                writes=writes,
                rule_ids=ids,
            )
        if path == RULES and written:
            write_rule_witnesses(
                output,
                read(args.target),
                result,
                read(args.translation),
                written,
                cargo=cargo,
                bornanew=bornanew,
            )
        if written:
            dest = output / 'overlay' / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(result.encode('utf-8', errors='surrogateescape'))
    (output / 'result.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print(Counter((kind, status) for kind, _, _, status in report))


if __name__ == '__main__':
    main()

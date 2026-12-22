"""只读 0.98 v2 基线对账：验证旧词条并列出解耦前的位置候选，不分配 v3 key。"""

import argparse
import html
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast
from zipfile import ZipFile

from para_tranz.config import (
    ORIGINAL_TEXT_MATCH_IGNORE_WHITESPACE_CHARS,
)
from para_tranz.jar_loader.class_file import (
    EXPORTED_STRING_CONTEXT_PREFIX,
    JavaClassFile,
)
from para_tranz.jar_loader.constant_table import ConstantTable, Utf8Constant
from para_tranz.utils.mapping import IncludeStringRule, JarMapItem


class LegacyWord(TypedDict):
    key: str
    original: str
    translation: str
    stage: int
    context: str


class Load(TypedDict):
    utf8Index: int
    method: str
    descriptor: str
    instruction: int
    legacyOffset: int
    equivalentMethod: bool


class ClassEvidence(TypedDict):
    hasPatchedClass: bool
    nonLdcUtf8: list[int]
    loads: list[Load]


class Evidence(TypedDict):
    schema: int
    legacyJar: str
    classes: dict[str, ClassEvidence]


@dataclass
class LegacyClass:
    by_value: dict[str, list[Utf8Constant]]
    extra_refs: set[int]
    evidence: ClassEvidence
    loads: dict[int, list[Load]]


def _normalize(value: str) -> str:
    return value.strip(' \t') if ORIGINAL_TEXT_MATCH_IGNORE_WHITESPACE_CHARS else value


def _load_class(data: bytes, evidence: ClassEvidence) -> LegacyClass:
    table = ConstantTable(data)
    by_value: dict[str, list[Utf8Constant]] = defaultdict(list)
    for constant in sorted(
        table.get_utf8_constants_with_string_ref(), key=lambda c: c.constant_index
    ):
        by_value[_normalize(constant.string)].append(constant)
    loads: dict[int, list[Load]] = defaultdict(list)
    for load in evidence['loads']:
        loads[load['utf8Index']].append(load)
    return LegacyClass(
        by_value,
        {c.constant_index for c in table.get_utf8_constants_with_extra_ref()},
        evidence,
        loads,
    )


def _audit_word(
    word: LegacyWord,
    jar: ZipFile,
    jar_name: str,
    evidence: Evidence,
    whitelist: dict[str, dict[str, IncludeStringRule]],
    cache: dict[str, LegacyClass],
) -> dict[str, object]:
    key, value, context = word['key'], word['original'], word['context']
    result: dict[str, object] = {
        'oldKey': key,
        'original': value,
        'translation': word['translation'],
        'stage': word['stage'],
        'class': None,
        'legacyUtf8Index': None,
        'occurrence': None,
        'loads': [],
    }

    def outcome(status: str, reason: str) -> dict[str, object]:
        return result | {'status': status, 'reason': reason}

    if not context.startswith(EXPORTED_STRING_CONTEXT_PREFIX):
        return outcome('inconsistent', 'wrong_context_version')
    match = JavaClassFile.re_context.match(context, len(EXPORTED_STRING_CONTEXT_PREFIX))
    if match is None:
        return outcome('inconsistent', 'invalid_context')
    owner = match['class']
    raw_index = int(match['constant'])
    occurrence = int(match['occurrence']) if match['occurrence'] is not None else None
    result.update(
        {'class': owner, 'legacyUtf8Index': raw_index, 'occurrence': occurrence}
    )
    if match['jar'] != jar_name or not key.startswith(f'{jar_name}:'):
        return outcome('inconsistent', 'wrong_jar')
    if match['original'] != value and html.unescape(match['original']) != value:
        return outcome('inconsistent', 'context_original_differs')
    if owner not in whitelist:
        return outcome('inconsistent', 'class_not_in_whitelist')
    rules = whitelist[owner]
    rule = rules.get(_normalize(value))
    if rules and (
        rule is None
        or (rule.occurs is not None and (occurrence or 0) not in rule.occurs)
    ):
        return outcome('inconsistent', 'outside_whitelist')
    if owner not in evidence['classes']:
        return outcome('missing', 'no_legacy_class_evidence')
    if owner not in cache:
        try:
            raw = jar.read(owner)
        except KeyError:
            return outcome('missing', 'no_legacy_class')
        cache[owner] = _load_class(raw, evidence['classes'][owner])
    reference = cache[owner]
    constants = reference.by_value.get(_normalize(value), [])
    if not constants:
        return outcome('missing', 'no_legacy_original')
    if (occurrence is None and len(constants) != 1) or (
        occurrence is not None and (len(constants) <= 1 or occurrence >= len(constants))
    ):
        return outcome('inconsistent', 'legacy_occurrence_differs')
    constant = constants[occurrence or 0]
    if constant.constant_index != raw_index or constant.string != value:
        return outcome('inconsistent', 'legacy_utf8_differs')
    if key != JavaClassFile.make_legacy_key(jar_name, owner, value, occurrence):
        return outcome('inconsistent', 'legacy_key_differs')
    loads = reference.loads.get(raw_index, [])
    result['loads'] = loads
    if raw_index in reference.extra_refs:
        return outcome('needs_special', 'legacy_utf8_has_non_string_reference')
    if raw_index in reference.evidence['nonLdcUtf8']:
        return outcome(
            'needs_special', 'legacy_string_used_as_field_or_bootstrap_constant'
        )
    if not reference.evidence['hasPatchedClass']:
        return outcome('missing', 'no_pre_decoupling_class')
    if not loads:
        return outcome('missing', 'no_legacy_ldc_for_exact_utf8')
    if len(loads) != 1:
        return outcome('ambiguous', 'legacy_utf8_used_by_multiple_ldcs')
    if not loads[0]['equivalentMethod']:
        return outcome('needs_special', 'method_not_equivalent_before_decoupling')
    return outcome('candidate', 'one_legacy_ldc_and_equivalent_method')


def _json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def audit(
    legacy: Path, snapshot: Path, inventory: Path, mapping: Path
) -> dict[str, object]:
    evidence = cast(Evidence, _json(inventory))
    if (
        evidence['schema'] != 1
        or Path(evidence['legacyJar']).resolve() != legacy.resolve()
    ):
        raise ValueError('证据格式或旧基线 Jar 路径不一致')
    all_items = cast(list[dict], _json(mapping))
    jar_name = legacy.name
    matching = [i for i in all_items if i['type'] == 'jar' and i['path'] == jar_name]
    if len(matching) != 1:
        raise ValueError(f'映射必须正好包含一项 {jar_name}')
    items = JarMapItem.from_dict(matching[0]).class_files
    whitelist = {
        i.path: {_normalize(r.val): r for r in i.get_include_rules()} for i in items
    }
    if len(whitelist) != len(items):
        raise ValueError(f'{jar_name} 的白名单含重复类')
    words = cast(list[LegacyWord], _json(snapshot))
    if not isinstance(words, list) or not words:
        raise ValueError('需要非空的 v2 词条 JSON 数组')
    for word in words:
        if (
            not isinstance(word, dict)
            or any(
                not isinstance(word.get(k), str)
                for k in ('key', 'original', 'translation', 'context')
            )
            or type(word.get('stage')) is not int
        ):
            raise ValueError('词条缺少 key、original、translation、stage 或 context')
    counts = Counter(w['key'] for w in words)
    duplicate_keys = sorted(k for k, count in counts.items() if count != 1)
    if duplicate_keys:
        raise ValueError(f'快照含重复 key，不能建立可靠的旧基线：{duplicate_keys[0]}')
    with ZipFile(legacy) as jar:
        cache: dict[str, LegacyClass] = {}
        rows = [
            _audit_word(w, jar, jar_name, evidence, whitelist, cache) for w in words
        ]
    return {
        'schema': 1,
        'jar': jar_name,
        'snapshot': snapshot.name,
        'total': len(rows),
        'counts': dict(sorted(Counter(str(row['status']) for row in rows).items())),
        'reasons': dict(sorted(Counter(str(row['reason']) for row in rows).items())),
        'entries': rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--legacy', type=Path, required=True, help='解耦后的旧 original Jar'
    )
    parser.add_argument(
        '--snapshot', type=Path, required=True, help='对应 Jar 的 v2 词条 JSON'
    )
    parser.add_argument(
        '--evidence', type=Path, required=True, help='Java 工具的证据 JSON'
    )
    parser.add_argument(
        '--mapping', type=Path, required=True, help='旧 para_tranz_map.json'
    )
    parser.add_argument(
        '--output', type=Path, required=True, help='新对账报告路径，不覆盖'
    )
    args = parser.parse_args()
    report = audit(args.legacy, args.snapshot, args.evidence, args.mapping)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    with args.output.open('x', encoding='utf-8', newline='\n') as out:
        out.write(text + '\n')
    print(f'{report["jar"]}: {report["total"]} 条，{report["counts"]}')


if __name__ == '__main__':
    main()

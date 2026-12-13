"""严格对照 legacy_audit 报告读取离线 v2 快照。"""

import html
import json
from collections import Counter
from pathlib import Path

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.jar_loader.class_file import JavaClassFile
from para_tranz.jar_loader.v3_snapshot import _STAGES, _unique_members


def read_legacy(path: Path, jar: str, report: dict) -> dict[str, dict]:
    """返回原样保留的词条，以报告确认其旧身份、内容与常量位置。

    context 的译文数据是导出时的历史值，报告没有保存完整 context，
    因此译文以词条字段和报告中的 translation 对照。
    """
    rows = json.loads(
        path.read_text(encoding='utf-8-sig'), object_pairs_hook=_unique_members
    )
    if not isinstance(rows, list) or not rows:
        raise ValueError('需要非空的 v2 词条数组')
    if (
        not isinstance(report, dict)
        or type(report.get('schema')) is not int
        or report['schema'] != 1
        or report.get('jar') != jar
        or report.get('snapshot') != path.name
        or type(report.get('total')) is not int
        or not isinstance(report.get('entries'), list)
        or report['total'] != len(report['entries'])
    ):
        raise ValueError('legacy_audit 报告元数据不一致')
    evidence: dict[str, dict] = {}
    for item in report['entries']:
        if not isinstance(item, dict) or not isinstance(item.get('oldKey'), str):
            raise ValueError('报告词条缺少旧 key')
        if not isinstance(item.get('status'), str) or not isinstance(
            item.get('reason'), str
        ):
            raise ValueError('报告缺少 status 或 reason')
        key = item['oldKey']
        if key in evidence:
            raise ValueError(f'报告含重复 key: {key!r}')
        evidence[key] = item
    if report.get('counts') != dict(
        Counter(item.get('status') for item in evidence.values())
    ):
        raise ValueError('报告 status 统计不一致')
    if report.get('reasons') != dict(
        Counter(item.get('reason') for item in evidence.values())
    ):
        raise ValueError('报告 reason 统计不一致')

    result: dict[str, dict] = {}
    positions: set[tuple[str, int]] = set()
    for row in rows:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(field), str)
            for field in ('key', 'original', 'translation', 'context')
        ):
            raise ValueError('词条缺少字符串字段')
        key = row['key']
        if key in result:
            raise ValueError(f'快照含重复 key: {key!r}')
        if type(row.get('stage')) is not int or row['stage'] not in _STAGES:
            raise ValueError(f'无效 stage: {key!r}')
        item = evidence.get(key)
        if item is None:
            raise ValueError(f'报告缺少 key: {key!r}')
        for field in ('original', 'translation', 'stage'):
            if (
                type(item.get(field)) is not type(row[field])
                or item[field] != row[field]
            ):
                raise ValueError(f'{key!r}: {field} 与报告不一致')
        context = row['context']
        match = (
            JavaClassFile.re_context.match(context, len(EXPORTED_STRING_CONTEXT_PREFIX))
            if context.startswith(EXPORTED_STRING_CONTEXT_PREFIX)
            else None
        )
        if match is None:
            raise ValueError(f'{key!r}: 无效 v2 context')
        owner = match['class']
        index = int(match['constant'])
        occurrence = (
            int(match['occurrence']) if match['occurrence'] is not None else None
        )
        if (
            match['jar'] != jar
            or key
            != JavaClassFile.make_legacy_key(jar, owner, row['original'], occurrence)
            or (
                match['original'] != row['original']
                and html.unescape(match['original']) != row['original']
            )
            or not context[match.end() :].startswith('"')
            or not context.endswith('"')
        ):
            raise ValueError(f'{key!r}: context 或旧身份不一致')
        if (
            'occurrence' not in item
            or item.get('class') != owner
            or type(item.get('legacyUtf8Index')) is not int
            or item['legacyUtf8Index'] != index
            or type(item.get('occurrence')) is not type(occurrence)
            or item.get('occurrence') != occurrence
        ):
            raise ValueError(f'{key!r}: 报告中的常量位置不一致')
        position = (owner, index)
        if index < 1 or position in positions:
            raise ValueError(f'{key!r}: 无效或重复的常量位置')
        positions.add(position)
        loads = item.get('loads')
        if not isinstance(loads, list) or any(
            not isinstance(load, dict)
            or type(load.get('utf8Index')) is not int
            or load['utf8Index'] != index
            for load in loads
        ):
            raise ValueError(f'{key!r}: 报告中的加载证据不一致')
        result[key] = row
    if result.keys() != evidence.keys():
        raise ValueError('快照缺少报告中的 key')
    return result

"""从写入规则生成扁平的译者导航。导航不参与选择译文或决定回退范围。"""

import json
import re
from collections.abc import Iterable, Mapping
from functools import cache
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from para_tranz.config import DEFAULT_PROJECT, PROJECTS, text_context
from para_tranz.jar_loader import v3_snapshot
from ss_tool import text_rules

_JARS = {'starfarer.api.jar': 'api', 'starfarer_obf.jar': 'obf'}
_REGISTER = Path(__file__).resolve().parents[1] / 'para_tranz/review_groups.tsv'
_DESCRIPTION = r'[A-Za-z0-9][A-Za-z0-9_:-]*'
# 整行替换，兼容演练项目中按描述检索的旧链接。人工附注原样保留。
_LINK = r'<a href="/projects/[0-9]+/strings\?context='
_LINE = re.compile(
    rf'\r?\n(?:关联词条组：{_LINK}%3E([0-9]{{5}})%3C%2Fa%3E" target="_blank">\1'
    rf'|联审组：\[RG:{_DESCRIPTION}\] {_LINK}%5BRG%3A[A-Za-z0-9_%:-]+%5D" '
    r'target="_blank">查看本组词条)</a>(?=\r?\n|\Z)'
)


@cache
def registry(path: Path = _REGISTER) -> dict[str, str]:
    """只读登记表。已分配的编号不会随成员、描述或输出顺序变化。"""
    result = {}
    with path.open(encoding='utf-8-sig') as stream:
        if stream.readline().rstrip('\n') != 'id\tdescription':
            raise ValueError(f'{path}: 关联词条组表头错误')
        for n, line in enumerate(stream, 1):
            number, _, description = line.rstrip('\n').partition('\t')
            if number != f'{n:05d}' or n > 99999:
                raise ValueError(f'{path}:{n + 1}: 关联词条组编号应为 {n:05d}')
            if not re.fullmatch(_DESCRIPTION, description) or description in result:
                raise ValueError(f'{path}:{n + 1}: 描述无效或重复：{description!r}')
            result[description] = number
    return result


def group_id(description: str) -> str:
    try:
        return registry()[description]
    except KeyError:
        raise ValueError(f'请在 {_REGISTER} 登记关联词条组：{description}') from None


def render(text: str, group: str | None, project: int = DEFAULT_PROJECT) -> str:
    """旧快照是纯文本，新快照已转义。只保留本工具产生的三种实体。"""
    plain = _LINE.sub('', text)
    plain = plain.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
    result = escape(plain, quote=False)
    if group is None:
        return result
    if project not in PROJECTS:
        raise ValueError(f'无效的目标项目：{project}')
    number = group_id(group)
    # 平台按 HTML 源码搜索；用标签边界避开 CSV 行号、Jar 编号和普通数字。
    query = urlencode({'context': f'>{number}</a>'})
    href = f'/projects/{project}/strings?{query}'
    return f'{result}\n关联词条组：<a href="{href}" target="_blank">{number}</a>'


def _index(groups: Mapping[str, Iterable[str]]) -> dict[str, str]:
    index = {}
    for name, keys in groups.items():
        for key in keys:
            if index.setdefault(key, name) != name:
                raise ValueError(f'{key} 有多个关联词条组：{index[key]} 和 {name}')
    return index


TEXT_INDEX = {file: _index(groups) for file, groups in text_rules.REVIEW_GROUPS.items()}


def render_text(file: str, key: str, text: str, project: int) -> str:
    return render(text_context(text), TEXT_INDEX.get(file, {}).get(key), project)


def jar_index(repo: Path, jar: str, keys: set[str]) -> dict[str, str]:
    """一条词条只显示一个组。共享依赖贯穿多个写入组时，取所有成员的并集。"""
    path = repo / 'para_tranz/jar_v3/review_groups' / f'{jar}.tsv'
    table = v3_snapshot.review_table(path, keys)
    assigned = _index(table)
    # 某些同译检查本就位于同一写入组内，不用给它们另起名字。
    links = {}
    for name, members in v3_snapshot.related_keys().items():
        if keys.isdisjoint(members):
            continue
        owners = {assigned.get(k) for k in members}
        if None in owners or len(owners) > 1:
            links[name] = members
    linked = _index(links)
    index = {key: linked[key] for key in keys & linked.keys()}
    for name, members in table.items():
        ids = {linked[k] for k in members if k in linked}
        if v3_snapshot.shares_story(name):
            ids.add('story-points')
        if len(ids) > 1:
            raise ValueError(
                f'{path}: {name} 连接多个关联词条组，请合并：{sorted(ids)}'
            )
        group = ids.pop() if ids else f'{_JARS[jar]}:{name}'
        index.update(dict.fromkeys(members, group))
    return index


def file_index(repo: Path, file: str, keys: set[str]) -> dict[str, str]:
    jar = file.removesuffix('.json') + '.jar'
    if jar in _JARS:
        return jar_index(repo, jar, keys)
    return TEXT_INDEX.get(file, {})


def catalog(repo: Path) -> list[tuple[str, str, str, str]]:
    """按组列出所有成员，无需原版、平台或已生成的 context。"""
    files = [*TEXT_INDEX, *(jar.removesuffix('.jar') + '.json' for jar in _JARS)]
    rows = []
    for file in files:
        path = repo / 'para_tranz/output' / file
        keys = {row['key'] for row in json.loads(path.read_bytes())}
        groups = file_index(repo, file, keys)
        if missing := groups.keys() - keys:
            raise ValueError(f'{file}: 缺少关联词条组成员：{sorted(missing)}')
        rows.extend(
            (group_id(group), group, file, key) for key, group in groups.items()
        )
    return sorted(rows)

"""从写入规则生成扁平的译者导航。导航不参与选择译文或决定回退范围。"""

import json
import re
from collections.abc import Iterable, Mapping
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from para_tranz.config import DEFAULT_PROJECT, PROJECTS, text_context
from para_tranz.jar_loader import v3_snapshot
from ss_tool import text_rules

_JARS = {'starfarer.api.jar': 'api', 'starfarer_obf.jar': 'obf'}
_ID = r'[A-Za-z0-9][A-Za-z0-9_:-]*'
# 只接管工具写入的完整行；附注可能在它之后，也可能包含类似的文字。
_LINE = re.compile(
    rf'\r?\n联审组：\[RG:({_ID})\] '
    r'<a href="/projects/[0-9]+/strings\?context=[A-Za-z0-9_%:-]+" '
    r'target="_blank">查看本组词条</a>(?=\r?\n|\Z)'
)


def render(text: str, group: str | None, project: int = DEFAULT_PROJECT) -> str:
    """旧快照是纯文本，新快照已转义。只保留本工具产生的三种实体。"""
    plain = _LINE.sub('', text)
    if re.search(r'\[RG:', plain, re.IGNORECASE):
        raise ValueError('上下文包含保留的 [RG: 标记，请核对联审行或人工附注')
    plain = plain.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
    result = escape(plain, quote=False)
    if group is None:
        return result
    if project not in PROJECTS or not re.fullmatch(_ID, group):
        raise ValueError(f'无效的联审项目或组名：{project} / {group}')
    marker = f'[RG:{group}]'
    href = f'/projects/{project}/strings?' + urlencode({'context': marker})
    return (
        f'{result}\n联审组：{marker} <a href="{href}" target="_blank">查看本组词条</a>'
    )


def _index(groups: Mapping[str, Iterable[str]]) -> dict[str, str]:
    index = {}
    for name, keys in groups.items():
        for key in keys:
            if index.setdefault(key, name) != name:
                raise ValueError(f'{key} 有多个联审组：{index[key]} 和 {name}')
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
            raise ValueError(f'{path}: {name} 连接多个联审组，请合并：{sorted(ids)}')
        group = ids.pop() if ids else f'{_JARS[jar]}:{name}'
        index.update(dict.fromkeys(members, group))
    return index


def file_index(repo: Path, file: str, keys: set[str]) -> dict[str, str]:
    jar = file.removesuffix('.json') + '.jar'
    if jar in _JARS:
        return jar_index(repo, jar, keys)
    return TEXT_INDEX.get(file, {})


def catalog(repo: Path) -> list[tuple[str, str, str]]:
    """按组列出所有成员，无需原版、平台或已生成的 context。"""
    files = [*TEXT_INDEX, *(jar.removesuffix('.jar') + '.json' for jar in _JARS)]
    rows = []
    for file in files:
        path = repo / 'para_tranz/output' / file
        keys = {row['key'] for row in json.loads(path.read_bytes())}
        groups = file_index(repo, file, keys)
        if missing := groups.keys() - keys:
            raise ValueError(f'{file}: 缺少联审成员：{sorted(missing)}')
        rows.extend((group, file, key) for key, group in groups.items())
    return sorted(rows)

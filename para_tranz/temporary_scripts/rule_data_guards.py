"""Conservative display-only rules.csv migration guards for the RC9 shadow tree."""

import csv
import io
import re
from collections import Counter

OPTION_ID = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
PRIORITY = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)\Z')
VARIABLE = re.compile(r'\$[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*')
MARKUP = re.compile(r'[\[\]{}%\^\\$“”]')


def rule_rows(text: str) -> dict[str, dict[str, str]]:
    rows = csv.DictReader(io.StringIO(text, newline=None))
    result = {}
    for row in rows:
        name = row['id']
        if not name or name.startswith('#'):
            continue
        if name in result:
            raise ValueError(f'rules.csv 中的规则 ID 重复：{name}')
        result[name] = row
    return result


def check_display_markup(before: str, after: str) -> str | None:
    if Counter(VARIABLE.findall(before)) != Counter(VARIABLE.findall(after)):
        return '变量拼写或次数不同'
    if MARKUP.search(VARIABLE.sub('', before) + VARIABLE.sub('', after)):
        return '显示文本含控制标记、特殊引号或转义'
    return None


def check_options(before: str, after: str) -> str | None:
    old_lines, new_lines = before.split('\n'), after.split('\n')
    if len(old_lines) != len(new_lines):
        return '选项行数不同'
    for old, new in zip(old_lines, new_lines, strict=True):
        if not old.strip() or old.lstrip().startswith('#'):
            if old != new:
                return '选项内的注释或空行变化'
            continue
        original, localized = old.split(':'), new.split(':')
        # RC9 Rules 以冒号切分：ID:标签，或浮点优先级:ID:标签。额外字段挂起。
        parts = len(original)
        if (
            parts not in (2, 3)
            or len(localized) != parts
            or original[:-1] != localized[:-1]
            or not OPTION_ID.fullmatch(original[-2])
            or (parts == 3 and not PRIORITY.fullmatch(original[0]))
            or not original[-1].strip()
            or not localized[-1].strip()
        ):
            return '选项优先级、动作 ID 或字段结构不一致'
        if error := check_display_markup(original[-1], localized[-1]):
            return error
    return None


def guard_rule(
    source: dict[str, str],
    localized: dict[str, str],
    target: dict[str, str],
    column: str,
) -> str | None:
    for field in ('trigger', 'conditions', 'script', 'text', 'options'):
        if source[field] != target[field]:
            return f'RC9 同规则的 {field} 变化'
    for field in ('trigger', 'conditions'):
        if source[field] != localized[field]:
            return f'旧译 {field} 与原规则不同'
    if column == 'options':
        return check_options(source[column], localized[column])
    if column == 'text':
        if target['script'].strip() or localized['script'].strip():
            return '正文关联脚本，需联合验证高亮和行为'
        original, translation = source[column], localized[column]
        if any(re.search(r'(?:^|\n)OR(?:\n|$)', v) for v in (original, translation)):
            return '正文含 OR 分支，需逐段核对'
        return check_display_markup(original, translation)
    return '不通用写入规则脚本'

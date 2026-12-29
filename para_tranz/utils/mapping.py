import dataclasses
from dataclasses import dataclass
from typing import List, Optional, Set, Union


@dataclass(frozen=True)
class IncludeStringRule:
    val: str
    occurs: Optional[Set[int]] = None

    def to_json_value(self) -> Union[str, dict]:
        if self.occurs is None:
            return self.val
        return {'val': self.val, 'occurs': sorted(self.occurs)}


@dataclass
class JavaMapItem:
    path: str
    include_strings: List[Union[str, dict]] = dataclasses.field(default_factory=list)

    def __post_init__(self):
        self.include_strings = self._normalize_include_strings(self.include_strings)

    def _normalize_include_strings(
        self, include_strings: Optional[Union[Set[str], List[Union[str, dict]]]]
    ) -> List[Union[str, dict]]:
        if not include_strings:
            return []

        rules_by_val = {}
        normalized = []

        for item in include_strings:
            rule = self._parse_include_string_rule(item)
            if rule.val in rules_by_val:
                raise ValueError(
                    f'类 {self.path} 的 include_strings 中重复声明了原文 "{rule.val}"，'
                    f'请合并或删除重复规则'
                )
            rules_by_val[rule.val] = rule
            normalized.append(rule.to_json_value())

        return sorted(
            normalized,
            key=lambda item: item if isinstance(item, str) else item['val'],
        )

    def _parse_include_string_rule(self, item: Union[str, dict]) -> IncludeStringRule:
        if isinstance(item, str):
            return IncludeStringRule(item, None)

        if not isinstance(item, dict):
            raise ValueError(
                f'类 {self.path} 的 include_strings 只能包含字符串或对象，发现：'
                f'{item!r}'
            )

        if set(item.keys()) != {'val', 'occurs'}:
            raise ValueError(
                f'类 {self.path} 的 include_strings 对象必须只包含 val 和 occurs 字段'
                f'，发现：{item!r}'
            )

        val = item['val']
        occurs = item['occurs']
        if not isinstance(val, str):
            raise ValueError(
                f'类 {self.path} 的 include_strings 对象 val 必须是字符串，发现：'
                f'{item!r}'
            )

        if not isinstance(occurs, list) or len(occurs) == 0:
            raise ValueError(
                f'类 {self.path} 中原文 "{val}" 的 occurs 必须是非空整数数组'
            )

        occurs_set = set()
        for occurrence_index in occurs:
            if (
                not isinstance(occurrence_index, int)
                or isinstance(occurrence_index, bool)
                or occurrence_index < 0
            ):
                raise ValueError(
                    f'类 {self.path} 中原文 "{val}" 的 occurs 只能包含非负整数，发现：'
                    f'{occurrence_index!r}'
                )
            if occurrence_index in occurs_set:
                raise ValueError(
                    f'类 {self.path} 中原文 "{val}" 的 occurs 包含重复序号 '
                    f'{occurrence_index}'
                )
            occurs_set.add(occurrence_index)

        return IncludeStringRule(val, occurs_set)

    def get_include_rules(self) -> List[IncludeStringRule]:
        return [self._parse_include_string_rule(item) for item in self.include_strings]

    def get_include_rule(self, val: str) -> Optional[IncludeStringRule]:
        for rule in self.get_include_rules():
            if rule.val == val:
                return rule
        return None

    def get_include_values(self) -> Set[str]:
        return {rule.val for rule in self.get_include_rules()}

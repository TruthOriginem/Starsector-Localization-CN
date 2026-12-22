"""Replay the fixed 31 contextual RC9 options over the merged first-batch layer."""

import re
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import OPTION_ID, check_options
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_manifest,
    read_option_manifest,
    run_cli,
)

MANIFEST = Path(__file__).with_name('rule_options_context31_rc9.tsv')
LABEL_MARKS = re.compile(r'["()#]')


def label_spacing(label: str) -> tuple[str, str]:
    leading = len(label) - len(label.lstrip(' \t'))
    return label[:leading], label[len(label.rstrip(' \t')) :]


def read_context_manifest(path: Path = MANIFEST) -> list[Approval]:
    approvals = read_option_manifest(path)
    if len(approvals) != 31:
        raise ReviewRequired('语境选项清单应恰含 31 条')
    if {a.key for a in approvals} & {a.key for a in read_manifest()}:
        raise ReviewRequired('语境选项与首批 63 条有交叠')

    all_actions: list[str] = []
    for approval in approvals:
        key, source, translation = approval.key, approval.source, approval.translation
        if error := check_options(source, translation):
            raise ReviewRequired(f'{key}：{error}')
        if any(s.splitlines() != s.split('\n') for s in (source, translation)):
            raise ReviewRequired(f'{key}：清单仅接受 LF 选项分隔符')
        actions: set[str] = set()
        for old, new in zip(source.split('\n'), translation.split('\n'), strict=True):
            action, _, old_label = old.partition(':')
            _, _, new_label = new.partition(':')
            # Only the reviewed ID:label grammar (implicit priority 0) is in scope.
            if not OPTION_ID.fullmatch(action) or action in actions or ':' in old_label:
                raise ReviewRequired(f'{key}：仅支持无显式优先级的唯一动作 ID 行')
            if (
                old_label == new_label
                or label_spacing(old_label) != label_spacing(new_label)
                or LABEL_MARKS.findall(old_label) != LABEL_MARKS.findall(new_label)
            ):
                raise ReviewRequired(f'{key}：标签未变化，或空白/引号/括注标记变化')
            actions.add(action)
            all_actions.append(action)
    if len(all_actions) != 54 or len(set(all_actions)) != 51:
        raise ReviewRequired('语境选项清单应含 54 个选项及 51 个唯一动作 ID')
    return approvals


def main() -> None:
    run_cli(__doc__, read_context_manifest)


if __name__ == '__main__':
    main()

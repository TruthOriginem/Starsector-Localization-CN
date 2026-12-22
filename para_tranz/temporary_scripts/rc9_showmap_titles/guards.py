"""Reusable guards for Call <ref> showMap title-only script migrations."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_display_markup,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

MANIFEST = Path(__file__).with_name('manifest.json')
CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'notes')
OTHER_TEAM_TOKENS = ('gadho', 'anh', 'mk1', 'omki')
SHOWMAP_LINE_RE = re.compile(
    r'^(?P<prefix>[ \t]*Call[ \t]+(?P<ref>\$[A-Za-z0-9_.]+)[ \t]+showMap[ \t]+")'
    r'(?P<arg>[^"\r\n\\]*)(?P<suffix>"[ \t]*)\Z'
)
_VAR_BOUNDARY_BAD = re.compile(r'[A-Za-z0-9_.\\$]')

TARGET_PREFIX_MAP: tuple[tuple[str, str], ...] = (
    ('Target:', '目标：'),
    ('Destination:', '目的地：'),
)


@dataclass(frozen=True)
class ShowMapSpec:
    index: int
    key_str: str
    rule_id: str
    source: str
    translation: str

    @property
    def key(self) -> Key:
        return 'csv', RULES, self.key_str

    def approval(self) -> Approval:
        return Approval(
            key=self.key_str,
            rule_id=self.rule_id,
            source=self.source,
            translation=self.translation,
        )


@dataclass(frozen=True)
class HeldSpec:
    index: int
    rule_id: str
    key_str: str
    source: str
    translation: str
    reason: str

    @property
    def key(self) -> Key:
        return 'csv', RULES, self.key_str


HELD_ITEMS: tuple[HeldSpec, ...] = (
    HeldSpec(
        index=9339,
        rule_id='ddroOfferTextContact1',
        key_str='rules.csv#ddroOfferTextContact1$script',
        source=(
            '$missionId = ddro\n'
            'Highlight $ddro_dist $ddro_reward\n'
            'Call $ddro_ref showMap "Destination: $ddro_systemName"'
        ),
        translation=(
            '$missionId = ddro\n'
            'Highlight $ddro_dist $ddro_reward\n'
            'Call $ddro_ref showMap "目标：$ddro_systemName "'
        ),
        reason=(
            '原文 showMap 参数为 "Destination: $ddro_systemName"，RC8 旧译误作 '
            '"目标：$ddro_systemName "，与同任务 ddroOfferTextBar1（#9336）及同类 '
            'Destination: 译法 "目的地：" 不一致；按不自译原则留待审'
        ),
    ),
)

EXCLUDED_MIXED_ITEMS: tuple[tuple[int, str, str, str], ...] = (
    (
        7221,
        'gaATGreturnLokeZalShows2',
        'rules.csv#gaATGreturnLokeZalShows2$script',
        '含 zalCommHack 与注释 #AddText 混合脚本，按要求排除',
    ),
    (
        7233,
        'gaATGkillLokeKantaCheck',
        'rules.csv#gaATGkillLokeKantaCheck$script',
        '含 KantaCMD 与注释 #AddTextSmall 混合脚本，按要求排除',
    ),
    (
        8407,
        'contactOpenMHOptionText',
        'rules.csv#contactOpenMHOptionText$script',
        '含注释 #SetOptionText 混合脚本，按要求排除',
    ),
    (
        9062,
        'lptPostAccept',
        'rules.csv#lptPostAccept$script',
        '含注释 #AddTextSmall 混合脚本，按要求排除',
    ),
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def is_other_team_key(key: str) -> bool:
    low = key.lower()
    return any(tok in low for tok in OTHER_TEAM_TOKENS)


def _check_var_boundaries(text: str) -> str | None:
    pos = 0
    while True:
        dollar = text.find('$', pos)
        if dollar < 0:
            return None
        match = VARIABLE.match(text, dollar)
        if match is None:
            return '存在非法或未闭合的 $ 变量标记'
        if dollar > 0 and _VAR_BOUNDARY_BAD.fullmatch(text[dollar - 1]):
            return f'变量 {match[0]} 前边界相邻字符非法'
        end = match.end()
        if end < len(text) and _VAR_BOUNDARY_BAD.fullmatch(text[end]):
            return f'变量 {match[0]} 后边界与标识符或分隔符粘连'
        pos = end


def check_showmap_arg(
    before_arg: str,
    after_arg: str,
    *,
    require_prefix_match: bool = True,
) -> str | None:
    """Validate display argument of Call <ref> showMap "..."."""
    if not before_arg.strip() or not after_arg.strip():
        return 'showMap 显示参数不能为空'
    if error := check_display_markup(before_arg, after_arg):
        return error
    if error := _check_var_boundaries(before_arg):
        return f'原文 {error}'
    if error := _check_var_boundaries(after_arg):
        return f'译文 {error}'
    if VARIABLE.findall(before_arg) != VARIABLE.findall(after_arg):
        return 'showMap 显示参数变量顺序或拼写不一致'
    label_prefix_colons = 0
    if require_prefix_match:
        for en_prefix, zh_prefix in TARGET_PREFIX_MAP:
            if before_arg.startswith(en_prefix):
                label_prefix_colons = 1
                if not after_arg.startswith(zh_prefix):
                    return (
                        f'showMap 标签前缀不准确：原文以 {en_prefix!r} 开头，'
                        f'译文未以 {zh_prefix!r} 开头'
                    )
                break
    allowed_colons = before_arg.count(':') - label_prefix_colons
    if after_arg.count(':') > max(0, allowed_colons):
        return 'showMap 译文含多余半角冒号，将影响 Y.createMap 前缀截断高亮'
    return None


def check_showmap_script(
    before: str,
    after: str,
    *,
    require_prefix_match: bool = True,
) -> str | None:
    """Verify a script change modifies only Call <ref> showMap "..." display arg."""
    if '\r' in before or '\r' in after:
        return '脚本包含未规范化的 CR 换行符'
    old_lines = before.split('\n')
    new_lines = after.split('\n')
    if len(old_lines) != len(new_lines):
        return '脚本行数变化'
    changed = 0
    for src, dst in zip(old_lines, new_lines, strict=True):
        if src == dst:
            continue
        changed += 1
        src_m = SHOWMAP_LINE_RE.fullmatch(src)
        dst_m = SHOWMAP_LINE_RE.fullmatch(dst)
        if not src_m or not dst_m:
            return '脚本差异不限于 Call <ref> showMap "..." 单参数行'
        if src_m['prefix'] != dst_m['prefix']:
            return 'showMap 命令前缀或 $ref 句柄发生变化'
        if src_m['suffix'].rstrip(' \t') != '"' or dst_m['suffix'].rstrip(' \t') != '"':
            return 'showMap 引号闭合后存在非空白参数'
        if error := check_showmap_arg(
            src_m['arg'],
            dst_m['arg'],
            require_prefix_match=require_prefix_match,
        ):
            return error
    if changed == 0:
        return '脚本未发生任何 showMap 显示参数改动'
    return None


def load_specs(manifest_path: Path = MANIFEST) -> tuple[ShowMapSpec, ...]:
    """Load and validate the 56 approved Call showMap manifest entries."""
    rows = json.loads(manifest_path.read_text(encoding='utf-8'))
    require(isinstance(rows, list) and len(rows) == 56, '清单应恰含 56 条批准词条')
    specs: list[ShowMapSpec] = []
    seen_indices: set[int] = set()
    seen_keys: set[str] = set()
    held_indices = {item.index for item in HELD_ITEMS}
    excluded_indices = {idx for idx, _, _, _ in EXCLUDED_MIXED_ITEMS}
    for row in rows:
        idx = row['index']
        key = row['key']
        rid = row['id']
        src = row['source']
        tr = row['translation']
        require(
            isinstance(idx, int)
            and idx not in seen_indices
            and idx not in held_indices
            and idx not in excluded_indices,
            f'清单索引重复或包含禁止/留审项：{idx}',
        )
        require(
            key == f'rules.csv#{rid}$script'
            and key not in seen_keys
            and not is_other_team_key(key),
            f'清单键无效、重复或属 other_team：{key}',
        )
        err = check_showmap_script(src, tr)
        require(err is None, f'{key} 未通过 showMap 守卫：{err}')
        seen_indices.add(idx)
        seen_keys.add(key)
        specs.append(ShowMapSpec(idx, key, rid, src, tr))
    return tuple(specs)


def approvals(manifest_path: Path = MANIFEST) -> list[Approval]:
    return [spec.approval() for spec in load_specs(manifest_path)]


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    specs: tuple[ShowMapSpec, ...] | None = None,
) -> None:
    """Verify RC8 original/translation, RC9 stock controls and held #9339."""
    loaded = specs if specs is not None else load_specs()
    for spec in loaded:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'{spec.key_str}: 缺少 RC8 原版、旧译或 RC9 原版规则 {rid}',
        )
        o_row, l_row, s_row = original[rid], localization[rid], stock[rid]
        require(
            o_row.get('script') == spec.source
            and s_row.get('script') == spec.source
            and l_row.get('script') == spec.translation,
            f'{spec.key_str}: RC8 原文、旧译或 RC9 原版脚本与清单见证不符',
        )
        for field in CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{spec.key_str}.{field}: RC8 与 RC9 控制字段发生漂移',
            )
    for held in HELD_ITEMS:
        rid = held.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'留审规则 {rid} 缺失',
        )
        require(
            original[rid].get('script') == held.source
            and stock[rid].get('script') == held.source
            and localization[rid].get('script') == held.translation,
            f'留审规则 {held.key_str} 原文或旧译发生漂移',
        )
        err = check_showmap_script(held.source, held.translation)
        require(
            err is not None and '标签前缀不准确' in err,
            f'留审规则 {held.key_str} 应被守卫拦截为标签前缀不准确：{err}',
        )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    specs: tuple[ShowMapSpec, ...] | None = None,
) -> None:
    """Audit hook for the 56 approved Call showMap script rules and held #9339."""
    loaded = specs if specs is not None else load_specs()
    target_keys = {spec.key for spec in loaded}
    present = receipts & target_keys
    require(
        len(present) in (0, len(target_keys)),
        'showMap 56 键回执必须同时存在或同时缺席，'
        f'当前命中 {len(present)}/{len(target_keys)}',
    )

    ordered_keys = list(inventory)
    for spec in loaded:
        entry = inventory.get(spec.key)
        require(entry is not None, f'盘点缺少键：{spec.key_str}')
        assert entry is not None
        require(
            ordered_keys[spec.index] == spec.key,
            f'盘点索引 #{spec.index} 与 {spec.key_str} 不匹配',
        )
        require(
            entry.status == 'review_rule_action_or_markup'
            and normalize(entry.source) == spec.source
            and normalize(entry.translation) == spec.translation
            and normalize(entry.target or '') == spec.source,
            f'{spec.key_str}: 盘点记录与源值或旧译不符',
        )
        rid = spec.rule_id
        require(rid in stock and rid in overlay, f'缺少规则 {rid}')
        s_row, o_row = stock[rid], overlay[rid]
        require(s_row.keys() == o_row.keys(), f'{rid}: 列集合发生变化')
        require(
            s_row.get('script') == spec.source,
            f'{spec.key_str}: RC9 原版脚本偏离见证',
        )
        expected = spec.translation if spec.key in receipts else spec.source
        require(
            o_row.get('script') == expected,
            f'{spec.key_str}: 隔离层脚本与回执状态不符',
        )
        if spec.key in receipts:
            err = check_showmap_script(s_row['script'], o_row['script'])
            require(err is None, f'{spec.key_str}: 写入脚本未通过守卫：{err}')
        for field in CONTROL_FIELDS:
            require(
                s_row.get(field) == o_row.get(field),
                f'{rid}.{field}: 非目标控制字段发生变化',
            )
        for field in ('text', 'options'):
            if o_row.get(field) != s_row.get(field):
                require(
                    ('csv', RULES, f'rules.csv#{rid}${field}') in receipts,
                    f'{rid}.{field}: 存在未持回执的改动',
                )

    for held in HELD_ITEMS:
        require(
            held.key not in receipts,
            f'{held.key_str}: 留审项不得写入回执（{held.reason}）',
        )
        if held.rule_id in stock and held.rule_id in overlay:
            require(
                overlay[held.rule_id].get('script')
                == stock[held.rule_id].get('script'),
                f'{held.key_str}: 留审项不得修改脚本（{held.reason}）',
            )

    for idx, rid, key_str, reason in EXCLUDED_MIXED_ITEMS:
        excl_key: Key = ('csv', RULES, key_str)
        require(
            excl_key not in receipts,
            f'#{idx} {key_str}: {reason}，不得写入回执',
        )
        if rid in stock and rid in overlay:
            require(
                overlay[rid].get('script') == stock[rid].get('script'),
                f'#{idx} {key_str}: {reason}，不得修改脚本',
            )

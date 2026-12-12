"""Source, AST, variable, dispatch, and overlay guards for AddRaidObjective."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

MANIFEST_PATH = Path(__file__).with_name('manifest.json')
CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')

APPROVED_INDICES: frozenset[int] = frozenset(
    {
        2866,
        3670,
        4150,
        4153,
        7054,
        7083,
        7433,
        8662,
        8663,
        8664,
        8859,
        9175,
        9322,
        10830,
    }
)
HELD_INDICES: frozenset[int] = frozenset({7861, 7888, 7997, 8513, 9145})
STAGE0_INDICES: frozenset[int] = frozenset({7861, 7888, 7997, 8513, 9145})

SUBCAT_RAID_ONLY = 'script_AddRaidObjective_only'
SUBCAT_MIXED = 'script_mixed_AddRaidObjective+SetStoryOption'
HOLD_KIND_STAGE0 = 'retranslation_stage0'

ADD_RAID_OBJECTIVE_RE = re.compile(
    r'^AddRaidObjective\s+(?P<icon>\S+)\s+"(?P<label>(?:[^"\\]|\\.)*)"\s*'
    r'(?P<danger>\S+)\s+(?P<xp>\S+)\s+(?P<trigger>\S+)'
    r'(?:\s+(?P<flag>true|false))?(?:\s+"(?P<tooltip>(?:[^"\\]|\\.)*)")?\s*$'
)
SET_STORY_OPTION_RE = re.compile(
    r'^SetStoryOption\s+(?P<option_id>\S+)\s+'
    r'(?:(?P<num_points>\d+)\s+(?P<bonus_xp_id>\S+)\s+)?'
    r'(?P<sound_id>\S+)\s+"(?P<log_text>(?:[^"\\]|\\.)*)"\s*$'
)
VAR_TOKEN_RE = re.compile(r'\$[A-Za-z0-9_.]+')
NON_UTF8_RE = re.compile(r'[\udc80-\udcff]')


@dataclass(frozen=True)
class AddRaidObjectiveCall:
    """Parsed AddRaidObjective command call."""

    icon: str
    label: str
    danger: str
    xp: str
    trigger: str
    show_in_custom_only: bool | None
    tooltip: str | None
    variables: tuple[str, ...]


@dataclass(frozen=True)
class SetStoryOptionCall:
    """Parsed SetStoryOption command call."""

    option_id: str
    arg_count: int
    num_points: int
    bonus_xp_id: str
    sound_id: str
    log_text: str
    variables: tuple[str, ...]


@dataclass(frozen=True)
class RaidObjectiveMeta:
    """Validated metadata for an AddRaidObjective script change."""

    icon: str
    danger: str
    xp: str
    trigger: str
    show_in_custom_only: bool | None
    tooltip: str | None
    variables: tuple[str, ...]
    source_label: str
    translation_label: str


@dataclass(frozen=True)
class StoryOptionMeta:
    """Validated metadata for a co-occurring SetStoryOption script change."""

    option_id: str
    option_owner_id: str
    arg_count: int
    num_points: int
    bonus_xp_id: str
    sound_id: str
    variables: tuple[str, ...]
    source_log_text: str
    translation_log_text: str


@dataclass(frozen=True)
class RaidObjectiveEntry:
    """Single AddRaidObjective or mixed AddRaidObjective+SetStoryOption entry."""

    index: int
    key: str
    rule_id: str
    subcat: str
    trigger: str
    conditions_rc8: str
    conditions_rc9: str
    source: str
    translation: str
    raid_objective: RaidObjectiveMeta
    story_option: StoryOptionMeta | None
    approved: bool
    hold_kind: str = ''
    disposition: str = ''
    reason: str = ''

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key)

    def to_approval(self) -> Approval:
        require(self.approved, f'{self.key}：留审条目不得转为写入 Approval')
        return Approval(
            key=self.key,
            rule_id=self.rule_id,
            source=self.source,
            translation=self.translation,
        )


@dataclass(frozen=True)
class Stage0RetranslationEntry:
    """Visible key held for manual retranslation (`stage: 0`)."""

    index: int
    key: str
    rule_id: str
    subcat: str
    original: str
    translation: str
    stage: int
    context: str
    legacy_translation: str
    reason: str

    def to_paratranz_dict(self) -> dict[str, object]:
        return {
            'key': self.key,
            'original': self.original,
            'translation': self.translation,
            'stage': self.stage,
            'context': self.context,
        }


@dataclass(frozen=True)
class RaidObjectiveManifest:
    """Validated manifest covering all 19 AddRaidObjective / mixed rule scripts."""

    approved: tuple[RaidObjectiveEntry, ...]
    held: tuple[RaidObjectiveEntry, ...]
    retranslation_stage0: tuple[Stage0RetranslationEntry, ...]
    control_misbound_or_unreachable: tuple[Mapping[str, object], ...]

    @property
    def all_entries(self) -> tuple[RaidObjectiveEntry, ...]:
        return (*self.approved, *self.held)

    @property
    def approved_keys(self) -> set[Key]:
        return {item.canonical_key for item in self.approved}

    @property
    def held_keys(self) -> set[Key]:
        return {item.canonical_key for item in self.held}

    @property
    def stage0_keys(self) -> set[Key]:
        return {('csv', RULES, item.key) for item in self.retranslation_stage0}


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant fails."""
    if not condition:
        raise ReviewRequired(message)


def parse_add_raid_objective_line(line: str, *, context: str) -> AddRaidObjectiveCall:
    """Parse one AddRaidObjective command line into structural params and variables."""
    match = ADD_RAID_OBJECTIVE_RE.fullmatch(line)
    require(
        match is not None,
        f'{context}：非合法 AddRaidObjective 命令行：{line!r}',
    )
    assert match is not None
    label = match.group('label')
    flag_raw = match.group('flag')
    return AddRaidObjectiveCall(
        icon=match.group('icon'),
        label=label,
        danger=match.group('danger'),
        xp=match.group('xp'),
        trigger=match.group('trigger'),
        show_in_custom_only=None if flag_raw is None else (flag_raw == 'true'),
        tooltip=match.group('tooltip'),
        variables=tuple(VAR_TOKEN_RE.findall(label)),
    )


def parse_set_story_option_line(line: str, *, context: str) -> SetStoryOptionCall:
    """Parse one SetStoryOption command line into args and $variables."""
    match = SET_STORY_OPTION_RE.fullmatch(line)
    require(
        match is not None,
        f'{context}：非合法 SetStoryOption 命令行：{line!r}',
    )
    assert match is not None
    option_id = match.group('option_id')
    raw_points = match.group('num_points')
    raw_bxp = match.group('bonus_xp_id')
    log_text = match.group('log_text')
    if raw_points is not None:
        assert raw_bxp is not None
        arg_count = 5
        num_points = int(raw_points)
        bonus_xp_id = raw_bxp
    else:
        arg_count = 3
        num_points = 1
        bonus_xp_id = option_id
    return SetStoryOptionCall(
        option_id=option_id,
        arg_count=arg_count,
        num_points=num_points,
        bonus_xp_id=bonus_xp_id,
        sound_id=match.group('sound_id'),
        log_text=log_text,
        variables=tuple(VAR_TOKEN_RE.findall(log_text)),
    )


def verify_raid_script_diff(
    source: str,
    translation: str,
    *,
    subcat: str,
    context: str,
) -> tuple[
    AddRaidObjectiveCall,
    AddRaidObjectiveCall,
    SetStoryOptionCall | None,
    SetStoryOptionCall | None,
]:
    """Verify AddRaidObjective (+ SetStoryOption) diff lines keep AST params."""
    require(
        subcat in (SUBCAT_RAID_ONLY, SUBCAT_MIXED),
        f'{context}：未知子类 {subcat}',
    )
    src_lines = source.splitlines()
    zh_lines = translation.splitlines()
    require(
        len(src_lines) == len(zh_lines),
        f'{context}：$script 行数变化（{len(src_lines)} -> {len(zh_lines)}）',
    )
    diffs = [
        (s_line, z_line)
        for s_line, z_line in zip(src_lines, zh_lines, strict=True)
        if s_line != z_line
    ]
    expected_diffs = 1 if subcat == SUBCAT_RAID_ONLY else 2
    require(
        len(diffs) == expected_diffs,
        f'{context}：预期恰好 {expected_diffs} 行差异，实际 {len(diffs)} 行',
    )

    raid_diffs = [(s, z) for s, z in diffs if s.startswith('AddRaidObjective')]
    story_diffs = [(s, z) for s, z in diffs if s.startswith('SetStoryOption')]
    require(
        len(raid_diffs) == 1,
        f'{context}：缺少或存在多行 AddRaidObjective 差异',
    )

    s_raid = parse_add_raid_objective_line(raid_diffs[0][0], context=f'{context}[en]')
    z_raid = parse_add_raid_objective_line(raid_diffs[0][1], context=f'{context}[zh]')
    require(
        s_raid.icon == z_raid.icon
        and s_raid.danger == z_raid.danger
        and s_raid.xp == z_raid.xp
        and s_raid.trigger == z_raid.trigger
        and s_raid.show_in_custom_only == z_raid.show_in_custom_only
        and s_raid.tooltip == z_raid.tooltip,
        f'{context}：AddRaidObjective 非显示参数发生变化',
    )
    require(
        Counter(s_raid.variables) == Counter(z_raid.variables),
        f'{context}：AddRaidObjective 变量占位符不一致'
        f'（{s_raid.variables} != {z_raid.variables}）',
    )
    require(
        bool(z_raid.label.strip()) and z_raid.label != s_raid.label,
        f'{context}：AddRaidObjective 目标文本为空或未翻译',
    )

    if subcat == SUBCAT_RAID_ONLY:
        require(not story_diffs, f'{context}：不应存在 SetStoryOption 差异')
        return s_raid, z_raid, None, None

    require(len(story_diffs) == 1, f'{context}：混合规则缺少 SetStoryOption 差异')
    s_story = parse_set_story_option_line(story_diffs[0][0], context=f'{context}[en]')
    z_story = parse_set_story_option_line(story_diffs[0][1], context=f'{context}[zh]')
    require(
        s_story.option_id == z_story.option_id
        and s_story.arg_count == z_story.arg_count
        and s_story.num_points == z_story.num_points
        and s_story.bonus_xp_id == z_story.bonus_xp_id
        and s_story.sound_id == z_story.sound_id,
        f'{context}：SetStoryOption 非显示参数发生变化',
    )
    require(
        Counter(s_story.variables) == Counter(z_story.variables),
        f'{context}：SetStoryOption 变量占位符不一致'
        f'（{s_story.variables} != {z_story.variables}）',
    )
    require(
        bool(z_story.log_text.strip()) and z_story.log_text != s_story.log_text,
        f'{context}：SetStoryOption 日志文本为空或未翻译',
    )
    return s_raid, z_raid, s_story, z_story


def _parse_entry(raw: Mapping[str, object], *, approved: bool) -> RaidObjectiveEntry:
    key = str(raw['key'])
    rid = str(raw['id'])
    subcat = str(raw['subcat'])
    require(
        key == f'rules.csv#{rid}$script',
        f'{key}：清单键格式错误',
    )
    source = str(raw['source'])
    text_field = 'translation' if approved else 'legacy_translation'
    translation = str(raw[text_field])
    require(
        bool(source) and bool(translation) and source != translation,
        f'{key}：原文或旧译不能为空且不能相同',
    )
    require(
        not NON_UTF8_RE.search(source) and not NON_UTF8_RE.search(translation),
        f'{key}：脚本含非法非 UTF-8 代理字节',
    )
    s_raid, z_raid, s_story, z_story = verify_raid_script_diff(
        source, translation, subcat=subcat, context=key
    )

    raid_raw = raw['raid_objective']
    require(isinstance(raid_raw, Mapping), f'{key}：raid_objective 必须为映射')
    assert isinstance(raid_raw, Mapping)
    raid_meta = RaidObjectiveMeta(
        icon=str(raid_raw['icon']),
        danger=str(raid_raw['danger']),
        xp=str(raid_raw['xp']),
        trigger=str(raid_raw['trigger']),
        show_in_custom_only=(
            None
            if raid_raw['show_in_custom_only'] is None
            else bool(raid_raw['show_in_custom_only'])
        ),
        tooltip=(None if raid_raw['tooltip'] is None else str(raid_raw['tooltip'])),
        variables=tuple(str(v) for v in raid_raw['variables']),  # type: ignore[attr-defined]
        source_label=str(raid_raw['source_label']),
        translation_label=str(raid_raw['translation_label']),
    )
    require(
        raid_meta.icon == s_raid.icon
        and raid_meta.danger == s_raid.danger
        and raid_meta.xp == s_raid.xp
        and raid_meta.trigger == s_raid.trigger
        and raid_meta.show_in_custom_only == s_raid.show_in_custom_only
        and raid_meta.tooltip == s_raid.tooltip
        and raid_meta.variables == s_raid.variables
        and raid_meta.source_label == s_raid.label
        and raid_meta.translation_label == z_raid.label,
        f'{key}：raid_objective 元数据与解析结果不符',
    )

    story_meta: StoryOptionMeta | None = None
    story_raw = raw.get('story_option')
    if subcat == SUBCAT_MIXED:
        require(isinstance(story_raw, Mapping), f'{key}：混合规则缺少 story_option')
        assert isinstance(story_raw, Mapping)
        assert s_story is not None and z_story is not None
        story_meta = StoryOptionMeta(
            option_id=str(story_raw['option_id']),
            option_owner_id=str(story_raw['option_owner_id']),
            arg_count=int(str(story_raw['arg_count'])),
            num_points=int(str(story_raw['num_points'])),
            bonus_xp_id=str(story_raw['bonus_xp_id']),
            sound_id=str(story_raw['sound_id']),
            variables=tuple(str(v) for v in story_raw['variables']),  # type: ignore[attr-defined]
            source_log_text=str(story_raw['source_log_text']),
            translation_log_text=str(story_raw['translation_log_text']),
        )
        require(
            story_meta.option_id == s_story.option_id
            and story_meta.option_owner_id == rid
            and story_meta.arg_count == s_story.arg_count
            and story_meta.num_points == s_story.num_points
            and story_meta.bonus_xp_id == s_story.bonus_xp_id
            and story_meta.sound_id == s_story.sound_id
            and story_meta.variables == s_story.variables
            and story_meta.source_log_text == s_story.log_text
            and story_meta.translation_log_text == z_story.log_text,
            f'{key}：story_option 元数据与解析结果不符',
        )
    else:
        require(story_raw is None, f'{key}：非混合规则不应含 story_option')

    hold_kind = '' if approved else str(raw.get('hold_kind', ''))
    disposition = '' if approved else str(raw.get('disposition', ''))
    reason = '' if approved else str(raw.get('reason', ''))
    if not approved:
        require(
            hold_kind == HOLD_KIND_STAGE0 and bool(disposition) and bool(reason),
            f'{key}：留审条目缺少 hold_kind、disposition 或 reason',
        )

    return RaidObjectiveEntry(
        index=int(str(raw['index'])),
        key=key,
        rule_id=rid,
        subcat=subcat,
        trigger=str(raw['trigger']),
        conditions_rc8=str(raw['conditions_rc8']),
        conditions_rc9=str(raw['conditions_rc9']),
        source=source,
        translation=translation,
        raid_objective=raid_meta,
        story_option=story_meta,
        approved=approved,
        hold_kind=hold_kind,
        disposition=disposition,
        reason=reason,
    )


def load_manifest(path: Path = MANIFEST_PATH) -> RaidObjectiveManifest:
    """Load and validate all 19 AddRaidObjective / mixed rule entries and sub-lists."""
    raw = json.loads(path.read_text(encoding='utf-8'))
    raw_approved = raw['approved']
    raw_held = raw['held']
    raw_stage0 = raw['retranslation_stage0']
    raw_misbound = raw['control_misbound_or_unreachable']

    require(
        {int(r['index']) for r in raw_approved} == APPROVED_INDICES
        and len(raw_approved) == len(APPROVED_INDICES),
        'AddRaidObjective 批准清单索引不符（应为 14 项）',
    )
    require(
        {int(r['index']) for r in raw_held} == HELD_INDICES
        and len(raw_held) == len(HELD_INDICES),
        'AddRaidObjective 留审清单索引不符（应为 5 项）',
    )
    require(
        raw.get('total_candidates') == len(APPROVED_INDICES) + len(HELD_INDICES)
        and raw.get('approved_count') == len(APPROVED_INDICES)
        and raw.get('held_count') == len(HELD_INDICES)
        and raw.get('retranslation_stage0_count') == len(STAGE0_INDICES)
        and raw.get('control_misbound_or_unreachable_count') == 0
        and raw_misbound == [],
        'AddRaidObjective 清单计数或错绑单列结构不符',
    )

    approved = tuple(_parse_entry(item, approved=True) for item in raw_approved)
    held = tuple(_parse_entry(item, approved=False) for item in raw_held)

    stage0 = tuple(
        Stage0RetranslationEntry(
            index=int(item['index']),
            key=str(item['key']),
            rule_id=str(item['id']),
            subcat=str(item['subcat']),
            original=str(item['original']),
            translation=str(item['translation']),
            stage=int(item['stage']),
            context=str(item['context']),
            legacy_translation=str(item['legacy_translation']),
            reason=str(item['reason']),
        )
        for item in raw_stage0
    )
    held_by_idx = {item.index: item for item in held}
    require(
        {item.index for item in stage0} == STAGE0_INDICES
        and len(stage0) == len(STAGE0_INDICES),
        'stage:0 重译列表索引不符（应为 5 项）',
    )
    for s0 in stage0:
        h = held_by_idx[s0.index]
        require(
            h.hold_kind == HOLD_KIND_STAGE0
            and s0.key == h.key
            and s0.rule_id == h.rule_id
            and s0.stage == 0
            and s0.translation == ''
            and s0.original == h.source.replace('\\n', '^n')
            and s0.context.startswith('版本：0.98.5a-RC9 '),
            f'{s0.key}：stage:0 条目与留审清单不一致',
        )
    all_entries = (*approved, *held)
    require(
        len({e.key for e in all_entries}) == len(all_entries)
        and len({e.rule_id for e in all_entries}) == len(all_entries)
        and len({e.index for e in all_entries}) == len(all_entries),
        'AddRaidObjective 清单存在重复键、规则或索引',
    )
    return RaidObjectiveManifest(
        approved=approved,
        held=held,
        retranslation_stage0=stage0,
        control_misbound_or_unreachable=tuple(raw_misbound),
    )


def approvals(path: Path = MANIFEST_PATH) -> list[Approval]:
    """Return Approval records for the 14 approved AddRaidObjective / mixed rules."""
    return [item.to_approval() for item in load_manifest(path).approved]


def stage0_retranslation_entries(
    stock: Mapping[str, Mapping[str, str]],
    path: Path = MANIFEST_PATH,
) -> list[dict[str, object]]:
    """Build and verify the 5 ParaTranz stage:0 retranslation JSON records."""
    mf = load_manifest(path)
    out: list[dict[str, object]] = []
    for item in mf.retranslation_stage0:
        row = stock.get(item.rule_id)
        require(row is not None, f'{item.key}：RC9 原版缺少规则行')
        assert row is not None
        require(
            item.original == row.get('script', '').replace('\\n', '^n'),
            f'{item.key}：stage:0 原文与 RC9 原版不符',
        )
        out.append(item.to_paratranz_dict())
    return out


def _has_active_option_publisher(
    rows: Mapping[str, Mapping[str, str]], option_id: str
) -> bool:
    opt_pat = re.compile(rf'(?m)^(?:\d+(?:\.\d+)?:)?{re.escape(option_id)}:')
    assign_pat = re.compile(rf'\$option\s*=\s*{re.escape(option_id)}\b')
    for row in rows.values():
        if opt_pat.search(row.get('options', '')) or assign_pat.search(
            row.get('script', '')
        ):
            return True
    return False


def _has_active_trigger_caller(
    rows: Mapping[str, Mapping[str, str]], trigger: str
) -> bool:
    fire_pat = re.compile(rf'\b(?:FireBest|FireAll)\s+{re.escape(trigger)}\b')
    return any(fire_pat.search(row.get('script', '')) for row in rows.values())


def verify_dispatch_integrity(
    rows: Mapping[str, Mapping[str, str]],
    *,
    manifest: RaidObjectiveManifest | None = None,
) -> None:
    """Verify upstream reachability, raid trigger handlers, and SetStoryOption links."""
    mf = manifest or load_manifest()
    for entry in mf.all_entries:
        row = rows.get(entry.rule_id)
        require(row is not None, f'{entry.key}：缺少规则行')
        assert row is not None

        if entry.trigger == 'DialogOptionSelected':
            opts = re.findall(r'\$option\s*==\s*(\S+)', entry.conditions_rc9)
            require(bool(opts), f'{entry.key}：DialogOptionSelected 缺少 $option 条件')
            for opt_id in opts:
                require(
                    _has_active_option_publisher(rows, opt_id),
                    f'{entry.key}：选项 {opt_id} 缺少主动发布者',
                )
        elif entry.trigger != 'OpenInteractionDialog':
            require(
                _has_active_trigger_caller(rows, entry.trigger),
                f'{entry.key}：自定义触发器 {entry.trigger} 缺少主动调用者',
            )

        raid_trig = entry.raid_objective.trigger
        require(
            any(other.get('trigger') == raid_trig for other in rows.values()),
            f'{entry.key}：AddRaidObjective 目标触发器 {raid_trig} 缺少规则承接',
        )

        if entry.story_option is not None:
            so = entry.story_option
            owner = rows.get(so.option_owner_id)
            require(owner is not None, f'{entry.key}：缺少 SetStoryOption 宿主规则')
            assert owner is not None
            opt_pat = re.compile(rf'(?m)^(?:\d+(?:\.\d+)?:)?{re.escape(so.option_id)}:')
            require(
                bool(opt_pat.search(owner.get('options', ''))),
                f'{entry.key}：宿主规则未声明选项 {so.option_id}',
            )
            sel_pat = re.compile(rf'\$option\s*==\s*{re.escape(so.option_id)}\b')
            require(
                any(
                    other.get('trigger') == 'DialogOptionSelected'
                    and sel_pat.search(other.get('conditions', ''))
                    for other in rows.values()
                ),
                f'{entry.key}：SetStoryOption 选项 {so.option_id} 缺少选中规则',
            )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    manifest: RaidObjectiveManifest | None = None,
    check_dispatch: bool = True,
) -> None:
    """Verify RC8/RC9 source parity, legacy translations, and dispatch links."""
    mf = manifest or load_manifest()
    for entry in mf.all_entries:
        old_row = original.get(entry.rule_id)
        zh_row = translated.get(entry.rule_id)
        rc9_row = stock.get(entry.rule_id)
        require(
            old_row is not None and zh_row is not None and rc9_row is not None,
            f'{entry.key}：缺少 RC8 原版、旧译或 RC9 规则行',
        )
        assert old_row is not None and zh_row is not None and rc9_row is not None
        require(
            old_row.get('script') == entry.source
            and rc9_row.get('script') == entry.source
            and zh_row.get('script') == entry.translation,
            f'{entry.key}：RC8 原文、旧译或 RC9 脚本不符',
        )
        require(
            old_row.get('trigger') == entry.trigger
            and rc9_row.get('trigger') == entry.trigger
            and old_row.get('conditions') == entry.conditions_rc8
            and rc9_row.get('conditions') == entry.conditions_rc9
            and old_row.get('options') == rc9_row.get('options')
            and old_row.get('notes') == rc9_row.get('notes'),
            f'{entry.key}：RC8 与 RC9 触发器、条件或选项字段发生变化',
        )
    if check_dispatch:
        verify_dispatch_integrity(stock, manifest=mf)


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: RaidObjectiveManifest | None = None,
) -> None:
    """Verify exact script/receipt state for the 14 approved and 5 held rules.

    Sibling display columns (`text`, `options`) on target rows are intentionally
    not locked to English stock so prior and concurrent batches remain compatible.
    """
    mf = manifest or load_manifest()
    present = mf.approved_keys & receipts
    require(
        len(present) in (0, len(mf.approved_keys)),
        f'AddRaidObjective 核准回执必须全量存在或全量未写，'
        f'实际 {len(present)}/{len(mf.approved_keys)}',
    )
    applied = bool(present)

    for item in mf.approved:
        s_row = stock.get(item.rule_id)
        o_row = overlay.get(item.rule_id)
        require(s_row is not None and o_row is not None, f'{item.key}：缺少规则行')
        assert s_row is not None and o_row is not None
        require(s_row.get('script') == item.source, f'{item.key}：RC9 原版脚本不符')
        for field in CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{item.key}：非显示控制字段 {field} 发生变化',
            )
        expected = item.translation if applied else item.source
        require(
            o_row.get('script') == expected,
            f'{item.key}：隔离层脚本与回执状态不符',
        )

    for held_item in mf.held:
        require(
            held_item.canonical_key not in receipts,
            f'{held_item.key}：留审规则不得写入回执（{held_item.reason}）',
        )
        s_row = stock.get(held_item.rule_id)
        o_row = overlay.get(held_item.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'{held_item.key}：缺少留审规则行',
        )
        assert s_row is not None and o_row is not None
        require(
            s_row.get('script') == held_item.source,
            f'{held_item.key}：RC9 原版留审脚本不符',
        )
        for field in CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{held_item.key}：留审规则控制字段 {field} 发生变化',
            )
        require(
            o_row.get('script') == s_row.get('script'),
            f'{held_item.key}：留审规则脚本必须保持 RC9 原版英文（{held_item.reason}）',
        )


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: RaidObjectiveManifest | None = None,
) -> None:
    """Shared-audit hook checking inventory alignment and exact 19-cell disposition."""
    mf = manifest or load_manifest()
    for entry in mf.all_entries:
        cand = inventory.get(entry.canonical_key)
        require(cand is not None, f'{entry.key}：盘点缺少该键')
        assert cand is not None
        expected_source = normalize(entry.source)
        require(
            cand.status == 'review_rule_action_or_markup'
            and normalize(cand.source) == expected_source
            and normalize(cand.target or '') == expected_source
            and normalize(cand.translation) == normalize(entry.translation),
            f'{entry.key}：盘点状态、原文或旧译witness不符',
        )
    verify_overlay(stock, overlay, receipts, manifest=mf)

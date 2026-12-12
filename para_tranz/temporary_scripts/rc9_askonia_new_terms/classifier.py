"""Classify RC9 askoniaCrisis2.csv cells and cross-check RC8/ledger donors."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.csv_loader.csv_util import parse_highlight_params
from para_tranz.temporary_scripts.rule_data_guards import PRIORITY
from para_tranz.utils.util import contains_chinese, contains_english

ASKONIA_OPTION_ID = re.compile(r'[A-Za-z_][A-Za-z_0-9-]*\Z')

ASKONIA_REL = 'data/campaign/rules/askoniaCrisis2.csv'
RULES_REL = 'data/campaign/rules.csv'
SETTINGS_REL = 'data/config/settings.json'
RULE_FIELDS: tuple[RuleField, ...] = ('text', 'options', 'script')

RuleField = Literal['text', 'options', 'script']
Disposition = Literal[
    'export_stage0',
    'exclude_no_visible_payload',
    'exclude_comment_only',
    'exclude_pure_control',
    'exclude_pure_id',
    'exclude_reusable_tier1',
    'exclude_reusable_tier2',
    'exclude_reusable_script',
]

# Rules whose ID contains 'Dev' for Devastation (sddDevastationLevel), not devMode.
DEV_FALSE_POSITIVES = frozenset(
    {'PostSDRreynardTalkHectorDev', 'SEFwrapWinnerDefaultDev4'}
)
DEV_TRIGGERS = frozenset(
    {
        'SD7StestOpts',
        'SDSEtestOpts',
        'devKantasVIPrepTestDo',
        'DEVnomiosOpts',
        'DEVyesodOpts',
        'DEVsdseOptions',
        'DEVnortiaOptions',
    }
)
DEV_ID_TOKENS = (
    'DevOpt',
    'DevHub',
    'devTest',
    'DEVsel',
    'DevStart',
    'DevMenu',
    'IrkDev',
    'irkDev',
    'DEVadd',
)
DEV_COND_TOKENS = ('dev_', 'DEV_', 'DEViscare_', 'sd7sGAdev_')

# Unambiguous single-canonical-translation UI navigation option labels in RC8.
SAFE_NAV_OPTION_LABELS: dict[str, str] = {
    'Continue': '继续',
    'Cut the comms': '切断通讯',
    'Leave': '离开',
    'Cut the comm link': '切断通讯链接',
    'Cut the link': '切断通讯链接',
    'Open the comm directory': '打开通讯目录',
    'Close the comms interface': '关闭通信界面',
    '"Patch it through to my TriPad."': '"帮我转到我的 TriPad 上。"',
}

PURE_CONTROL_COMMANDS = frozenset(
    {
        '$VAR',
        'AddCommodity',
        'AddCredits',
        'AddPotentialContact',
        'AddStoryPoints',
        'AddXP',
        'AdjustRep',
        'AdjustRepActivePerson',
        'AdjustRepPerson',
        'BarCMD',
        'BeginConversation',
        'BeginMission',
        'BroadcastCancelPlayerAction',
        'Call',
        'Commission',
        'DoCanAffordCheck',
        'EndConversation',
        'FinishVisualFadeFast',
        'FireAll',
        'FireBest',
        'HA_CMD',
        'HideSecondPerson',
        'HideThirdPerson',
        'HideVisual',
        'MakeOtherFleetAggressive',
        'MakeOtherFleetAllowDisengage',
        'MakeOtherFleetGoAway',
        'MakeOtherFleetHostile',
        'MakeOtherFleetNonHostile',
        'MakeOtherFleetPreventDisengage',
        'MarketCMD',
        'MiscCMD',
        'MovePersonToMarket',
        'PK_CMD',
        'PauseMusic',
        'PersonCMD',
        'PlayCustomMusic',
        'PrintDescription',
        'RemoveCommodity',
        'RemoveOption',
        'ResumeNormalMusic',
        'SetEnabled',
        'SetNearbyFleetsVariable',
        'SetOptionColor',
        'SetPersonHidden',
        'SetShortcut',
        'SetTextHighlightColors',
        'ShowDefaultVisual',
        'ShowImageVisual',
        'ShowLargePlanet',
        'ShowPersonVisual',
        'ShowPlayerPerson',
        'ShowSecondPerson',
        'ShowThirdPerson',
        'unset',
    }
)
DISPLAY_COMMANDS = frozenset({'AddText', 'AddTextSmall', 'SetTooltip'})
HIGHLIGHT_COMMANDS = frozenset(
    {'Highlight', 'SetTextHighlights', 'SetTooltipHighlights'}
)
HARD_DISPLAY_COMMANDS = frozenset(
    {'AddBarEvent', 'SetStoryOption', 'AddRaidObjective', 'SDR_CMD', '$VAR_QUOTED'}
)
HIGHLIGHT_COLOR_FLAGS = frozenset({'highlight', 'positive', 'negative', 'good', 'bad'})
DISPLAY_KEYWORD_RE = re.compile(
    r'AddText|SetTooltip|AddBarEvent|SetStoryOption|AddRaidObjective|Highlight'
)
QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
PURE_CODE_ID_RE = re.compile(r'ANDRADA-[A-Z]+')


@dataclass(frozen=True)
class Rc8OptionDonor:
    rule_id: str
    original_line: str
    translated_line: str
    translated_label: str
    stage: int | None


@dataclass(frozen=True)
class Rc8DonorIndex:
    text_donors: dict[str, tuple[str, str, int | None]]
    text_alt_donors: dict[str, tuple[str, str, int | None]]
    option_line_donors: dict[str, tuple[Rc8OptionDonor, ...]]
    option_label_donors: dict[str, tuple[Rc8OptionDonor, ...]]
    script_line_donors: dict[str, tuple[str, str, int | None]]
    bar_event_donors: dict[tuple[str, str], tuple[str, str, str, int | None]]


@dataclass(frozen=True)
class ReusableItem:
    key: str
    rule_id: str
    field: RuleField
    category: str
    disposition: str
    rc9_original: str
    rc8_donor_key: str
    rc8_donor_original: str
    rc8_donor_translation: str
    rc8_json_stage: int | None


@dataclass(frozen=True)
class MixedItem:
    key: str
    rule_id: str
    field: RuleField
    category: str
    exported: bool
    details: str
    rc9_original: str


@dataclass(frozen=True)
class HardDisplayItem:
    key: str
    rule_id: str
    field: RuleField
    category: str
    exported: bool
    details: str
    rc9_original: str


@dataclass(frozen=True)
class ClassificationReport:
    total_csv_rows: int
    comment_rows: int
    empty_id_rows: int
    active_rule_count: int
    dev_direct_count: int
    dev_total_count: int
    non_dev_rule_count: int
    case_collision_pairs: tuple[tuple[str, ...], ...]
    literal_backslash_n_cells: tuple[str, ...]
    or_text_cells: tuple[str, ...]
    dispositions: dict[tuple[str, RuleField], Disposition]
    disposition_counts: dict[str, int]
    reusable_items: tuple[ReusableItem, ...]
    mixed_items: tuple[MixedItem, ...]
    hard_display_items: tuple[HardDisplayItem, ...]

    @property
    def export_keys(self) -> set[str]:
        return {
            f'askoniaCrisis2.csv#{rid}${field}'
            for (rid, field), disp in self.dispositions.items()
            if disp == 'export_stage0'
        }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_csv_rules(path: Path, rel_path: str = ASKONIA_REL) -> CsvFile:
    """Load a rules CSV via CsvFile without requiring a translation file."""
    loader = CsvFile(
        Path(rel_path),
        'id',
        set(RULE_FIELDS),
        original_path=path.resolve(strict=True),
        translation_path=path.parent / '__nonexistent_translation__.csv',
    )
    return loader


def extract_quoted_strings(line: str) -> list[str]:
    """Extract double-quoted strings, tolerating broken trailing escaped quote."""
    matches = [m.group(1) for m in QUOTED_RE.finditer(line)]
    if not matches and '"' in line:
        # Handle vanilla typo like AddTextSmall "\"...\"
        tail = line.split('"', 1)[1]
        if tail.endswith('\\"'):
            tail = tail[:-2]
        elif tail.endswith('"'):
            tail = tail[:-1]
        return [tail]
    return matches


def split_option_line(line: str) -> tuple[str, str, str] | None:
    """Split an active option line into (priority_prefix, option_id, label)."""
    parts = line.split(':')
    if len(parts) < 2:
        return None
    if len(parts) >= 3 and PRIORITY.fullmatch(parts[0]):
        prio, opt_id, label = parts[0], parts[1], ':'.join(parts[2:])
    else:
        prio, opt_id, label = '', parts[0], ':'.join(parts[1:])
    if not ASKONIA_OPTION_ID.fullmatch(opt_id):
        return None
    return prio, opt_id, label


def parse_script_line(line: str) -> tuple[str, str]:
    """Return (command_name, stripped_line) for an active script line."""
    s = line.strip()
    if s.startswith('$'):
        return ('$VAR_QUOTED' if '"' in s else '$VAR'), s
    match = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)', s)
    cmd = match.group(1) if match else s.split()[0]
    if cmd not in PURE_CONTROL_COMMANDS | DISPLAY_COMMANDS | HIGHLIGHT_COMMANDS | {
        'AddBarEvent',
        'SetStoryOption',
        'AddRaidObjective',
        'SDR_CMD',
    }:
        raise ValueError(f'遇到未登记的脚本命令，需人工审查: {s}')
    return cmd, s


def extract_highlight_targets(line: str) -> list[str]:
    """Extract targets from Highlight/SetTextHighlights/SetTooltipHighlights."""
    _, _, rest = line.partition(' ')
    if line.startswith('SetTooltipHighlights '):
        _, _, rest = rest.lstrip().partition(' ')
    quoted = parse_highlight_params(rest)
    if quoted:
        return [t.rstrip('.,;:!?') for t in quoted]
    # Unquoted highlight arguments (e.g. SetTextHighlights flashing / insufficient bad)
    targets = []
    for tok in rest.split():
        if tok in HIGHLIGHT_COLOR_FLAGS or tok.startswith('$'):
            continue
        targets.append(tok.rstrip('.,;:!?'))
    return targets


def build_rc8_donor_index(
    rc8_orig_path: Path,
    rc8_loc_path: Path,
    rc8_rules_json_path: Path | None = None,
) -> Rc8DonorIndex:
    """Build RC8 donor lookups from original, localization, and output JSON."""
    rc8_loader = CsvFile(
        Path(RULES_REL),
        'id',
        set(RULE_FIELDS),
        original_path=rc8_orig_path.resolve(strict=True),
        translation_path=rc8_loc_path.resolve(strict=True),
    )
    json_stages: dict[str, int] = {}
    if rc8_rules_json_path is not None and rc8_rules_json_path.is_file():
        entries = json.loads(rc8_rules_json_path.read_text(encoding='utf-8'))
        json_stages = {str(e['key']): int(e['stage']) for e in entries}

    text_donors: dict[str, tuple[str, str, int | None]] = {}
    text_alt_donors: dict[str, tuple[str, str, int | None]] = {}
    option_line_donors: dict[str, list[Rc8OptionDonor]] = defaultdict(list)
    option_label_donors: dict[str, list[Rc8OptionDonor]] = defaultdict(list)
    script_line_donors: dict[str, tuple[str, str, int | None]] = {}
    bar_event_donors: dict[tuple[str, str], tuple[str, str, str, int | None]] = {}

    for (rid,), orig_row in rc8_loader.original_id_data.items():
        loc_row = rc8_loader.translation_id_data.get((rid,), {})
        orig_text = orig_row['text']
        loc_text = loc_row.get('text', '')
        text_stage = json_stages.get(f'rules.csv#{rid}$text')
        if orig_text.strip() and contains_chinese(loc_text):
            text_donors.setdefault(orig_text, (rid, loc_text, text_stage))
            orig_alts = orig_text.split('\nOR\n')
            loc_alts = loc_text.split('\nOR\n')
            if len(orig_alts) == len(loc_alts):
                for oa, la in zip(orig_alts, loc_alts, strict=True):
                    if oa.strip() and contains_chinese(la):
                        text_alt_donors.setdefault(oa.strip(), (rid, la, text_stage))

        orig_opts = [
            line.strip()
            for line in orig_row['options'].splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        loc_opts = [
            line.strip()
            for line in loc_row.get('options', '').splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        opt_stage = json_stages.get(f'rules.csv#{rid}$options')
        if len(orig_opts) == len(loc_opts):
            for ol, ll in zip(orig_opts, loc_opts, strict=True):
                parsed_o = split_option_line(ol)
                parsed_l = split_option_line(ll)
                if parsed_o and parsed_l and parsed_o[1] == parsed_l[1]:
                    if contains_chinese(parsed_l[2]) or not contains_english(
                        parsed_o[2]
                    ):
                        donor = Rc8OptionDonor(rid, ol, ll, parsed_l[2], opt_stage)
                        option_line_donors[ol].append(donor)
                        option_label_donors[parsed_o[2]].append(donor)

        orig_script_lines = [
            line.strip()
            for line in orig_row['script'].splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        loc_script_lines = [
            line.strip()
            for line in loc_row.get('script', '').splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        script_stage = json_stages.get(f'rules.csv#{rid}$script')
        if len(orig_script_lines) == len(loc_script_lines):
            for osl, lsl in zip(orig_script_lines, loc_script_lines, strict=True):
                if '"' in osl and contains_chinese(lsl):
                    script_line_donors.setdefault(osl, (rid, lsl, script_stage))
                    if osl.startswith('AddBarEvent ') and lsl.startswith(
                        'AddBarEvent '
                    ):
                        o_qs = extract_quoted_strings(osl)
                        l_qs = extract_quoted_strings(lsl)
                        if len(o_qs) == 2 and len(l_qs) == 2:
                            bar_event_donors.setdefault(
                                (o_qs[0], o_qs[1]),
                                (rid, l_qs[0], l_qs[1], script_stage),
                            )

    return Rc8DonorIndex(
        text_donors=text_donors,
        text_alt_donors=text_alt_donors,
        option_line_donors={k: tuple(v) for k, v in option_line_donors.items()},
        option_label_donors={k: tuple(v) for k, v in option_label_donors.items()},
        script_line_donors=script_line_donors,
        bar_event_donors=bar_event_donors,
    )


def identify_dev_rules(
    rows: Mapping[str, Mapping[str, str]],
) -> tuple[set[str], set[str]]:
    """Identify direct DEV/test rules and rules reachable only from them."""
    dev_direct: set[str] = set()
    for rid, row in rows.items():
        if rid in DEV_FALSE_POSITIVES:
            continue
        cond = row['conditions']
        trig = row['trigger']
        if (
            '$global.isDevMode' in cond
            or rid.startswith(('DEV', 'dev', 'SD7Sdev', 'SDSEdev'))
            or any(tok in rid for tok in DEV_ID_TOKENS)
            or trig in DEV_TRIGGERS
            or any(tok in cond for tok in DEV_COND_TOKENS)
        ):
            dev_direct.add(rid)

    non_dev_fired: set[str] = set()
    non_dev_opts: set[str] = set()
    for rid, row in rows.items():
        if rid in dev_direct:
            continue
        for m in re.finditer(
            r'\b(?:FireAll|FireBest)\s+([A-Za-z0-9_-]+)', row['script']
        ):
            non_dev_fired.add(m.group(1))
        for line in row['options'].splitlines():
            s = line.strip()
            if s and not s.startswith('#') and ':' in s:
                parsed = split_option_line(s)
                if parsed:
                    non_dev_opts.add(parsed[1])
        for m in re.finditer(r'\$option\s*=\s*([A-Za-z0-9_-]+)', row['script']):
            non_dev_opts.add(m.group(1))
        for m in re.finditer(r'\bAddBarEvent\s+([A-Za-z0-9_-]+)', row['script']):
            non_dev_opts.add(m.group(1))

    dev_all = set(dev_direct)
    changed = True
    while changed:
        changed = False
        dev_trigs = {rows[rid]['trigger'] for rid in dev_all} - {
            'PopulateOptions',
            'DialogOptionSelected',
            'PickGreeting',
        }
        dev_opts: set[str] = set()
        for rid in dev_all:
            for line in rows[rid]['options'].splitlines():
                s = line.strip()
                if s and not s.startswith('#') and ':' in s:
                    parsed = split_option_line(s)
                    if parsed:
                        dev_opts.add(parsed[1])
            for m in re.finditer(
                r'\$option\s*=\s*([A-Za-z0-9_-]+)', rows[rid]['script']
            ):
                dev_opts.add(m.group(1))
        for rid, row in rows.items():
            if rid in dev_all:
                continue
            if row['trigger'] in dev_trigs and row['trigger'] not in non_dev_fired:
                dev_all.add(rid)
                changed = True
            elif row['trigger'] == 'DialogOptionSelected':
                m = re.search(r'\$option\s*==\s*([A-Za-z0-9_-]+)', row['conditions'])
                if m and m.group(1) in dev_opts and m.group(1) not in non_dev_opts:
                    dev_all.add(rid)
                    changed = True

    return dev_direct, dev_all


def classify_askonia_rules(
    askonia_loader: CsvFile,
    rc8_donors: Rc8DonorIndex,
    *,
    main_rules_ids: set[str] | None = None,
    settings_path: Path | None = None,
) -> ClassificationReport:
    """Classify all active non-DEV askoniaCrisis2.csv text/options/script cells."""
    if settings_path is not None:
        raw_settings = settings_path.read_text(encoding='utf-8')
        # Strip # line comments as Starsector JSON parser allows them.
        stripped = '\n'.join(
            line
            for line in raw_settings.splitlines()
            if not line.lstrip().startswith('#')
        )
        require(
            f'"{ASKONIA_REL}"' in stripped,
            f'{settings_path} 未注册 {ASKONIA_REL}',
        )

    rows = {rid: row for (rid,), row in askonia_loader.original_id_data.items()}
    if main_rules_ids is not None:
        overlap = set(rows) & main_rules_ids
        require(
            not overlap,
            f'askoniaCrisis2.csv 与 rules.csv 存在重名 ID: {sorted(overlap)[:5]}',
        )
        lower_overlap = {r.lower() for r in rows} & {r.lower() for r in main_rules_ids}
        require(
            not lower_overlap,
            f'askoniaCrisis2.csv 与 rules.csv 存在大小写冲突 ID: '
            f'{sorted(lower_overlap)[:5]}',
        )

    first_col = askonia_loader.column_names[0]
    comment_rows = sum(
        1 for r in askonia_loader.original_data if r[first_col].startswith('#')
    )
    empty_id_rows = sum(
        1
        for r in askonia_loader.original_data
        if not r[first_col].startswith('#') and not r['id']
    )
    require(
        comment_rows + empty_id_rows + len(rows) == len(askonia_loader.original_data),
        'CSV 总行数分解不一致',
    )

    by_lower: dict[str, list[str]] = defaultdict(list)
    for rid in rows:
        by_lower[rid.lower()].append(rid)
    case_collisions = tuple(
        tuple(sorted(ids)) for ids in by_lower.values() if len(ids) > 1
    )

    dev_direct, dev_all = identify_dev_rules(rows)
    non_dev = {rid: row for rid, row in rows.items() if rid not in dev_all}

    dispositions: dict[tuple[str, RuleField], Disposition] = {}
    reusable_items: list[ReusableItem] = []
    mixed_items: list[MixedItem] = []
    hard_display_items: list[HardDisplayItem] = []
    literal_backslash_n_cells: list[str] = []
    or_text_cells: list[str] = []

    for rid, row in non_dev.items():
        # --- 1. $text ---
        t_val = row['text']
        t_key = f'askoniaCrisis2.csv#{rid}$text'
        if not t_val.strip() or not contains_english(t_val):
            dispositions[(rid, 'text')] = 'exclude_no_visible_payload'
        elif t_val in rc8_donors.text_donors:
            donor_id, donor_zh, stage = rc8_donors.text_donors[t_val]
            dispositions[(rid, 'text')] = 'exclude_reusable_tier1'
            reusable_items.append(
                ReusableItem(
                    key=t_key,
                    rule_id=rid,
                    field='text',
                    category='text_exact_rc8',
                    disposition='exclude_reusable_tier1',
                    rc9_original=t_val,
                    rc8_donor_key=f'rules.csv#{donor_id}$text',
                    rc8_donor_original=t_val,
                    rc8_donor_translation=donor_zh,
                    rc8_json_stage=stage,
                )
            )
        else:
            dispositions[(rid, 'text')] = 'export_stage0'
            if '\nOR\n' in t_val:
                or_text_cells.append(t_key)
                alts = t_val.split('\nOR\n')
                matched_branches = [
                    (i, rc8_donors.text_alt_donors[a.strip()][0])
                    for i, a in enumerate(alts)
                    if a.strip() in rc8_donors.text_alt_donors
                ]
                if matched_branches:
                    mixed_items.append(
                        MixedItem(
                            key=t_key,
                            rule_id=rid,
                            field='text',
                            category='text_or_partial_rc8',
                            exported=True,
                            details=(
                                f'共 {len(alts)} 个 OR 分支，'
                                f'命中 RC8 旧译分支: {matched_branches}'
                            ),
                            rc9_original=t_val,
                        )
                    )

        # --- 2. $options ---
        o_val = row['options']
        o_key = f'askoniaCrisis2.csv#{rid}$options'
        raw_o_lines = o_val.splitlines()
        active_o = [
            line.strip()
            for line in raw_o_lines
            if line.strip() and not line.strip().startswith('#')
        ]
        comment_o = [
            line.strip() for line in raw_o_lines if line.strip().startswith('#')
        ]
        if not active_o:
            dispositions[(rid, 'options')] = (
                'exclude_comment_only' if comment_o else 'exclude_no_visible_payload'
            )
        elif all(line in rc8_donors.option_line_donors for line in active_o):
            donors = [rc8_donors.option_line_donors[line][0] for line in active_o]
            dispositions[(rid, 'options')] = 'exclude_reusable_tier1'
            reusable_items.append(
                ReusableItem(
                    key=o_key,
                    rule_id=rid,
                    field='options',
                    category='options_exact_id_label_rc8',
                    disposition='exclude_reusable_tier1',
                    rc9_original=o_val,
                    rc8_donor_key=f'rules.csv#{donors[0].rule_id}$options',
                    rc8_donor_original=' | '.join(d.original_line for d in donors),
                    rc8_donor_translation=' | '.join(d.translated_line for d in donors),
                    rc8_json_stage=donors[0].stage,
                )
            )
        elif (
            len(active_o) == 1
            and not comment_o
            and (parsed_single := split_option_line(active_o[0])) is not None
            and parsed_single[2] in SAFE_NAV_OPTION_LABELS
        ):
            lbl = parsed_single[2]
            canonical_zh = SAFE_NAV_OPTION_LABELS[lbl]
            lbl_donors = rc8_donors.option_label_donors.get(lbl, ())
            prefix = f'{parsed_single[0]}:' if parsed_single[0] else ''
            donor_ref = (
                f'rules.csv#{lbl_donors[0].rule_id}$options'
                if lbl_donors
                else 'RC8_NAV'
            )
            dispositions[(rid, 'options')] = 'exclude_reusable_tier2'
            reusable_items.append(
                ReusableItem(
                    key=o_key,
                    rule_id=rid,
                    field='options',
                    category='options_nav_label_rc8',
                    disposition='exclude_reusable_tier2',
                    rc9_original=o_val,
                    rc8_donor_key=donor_ref,
                    rc8_donor_original=lbl,
                    rc8_donor_translation=f'{prefix}{parsed_single[1]}:{canonical_zh}',
                    rc8_json_stage=lbl_donors[0].stage if lbl_donors else None,
                )
            )
        else:
            dispositions[(rid, 'options')] = 'export_stage0'
            rc8_line_hits = [
                line for line in active_o if line in rc8_donors.option_line_donors
            ]
            nav_line_hits = [
                line
                for line in active_o
                if line not in rc8_donors.option_line_donors
                and (p := split_option_line(line)) is not None
                and p[2] in SAFE_NAV_OPTION_LABELS
            ]
            if rc8_line_hits or comment_o or nav_line_hits:
                reasons = []
                if rc8_line_hits:
                    reasons.append(f'含 RC8 同 id:label 选项 {rc8_line_hits}')
                if nav_line_hits:
                    reasons.append(f'含 RC8 通用导航标签 {nav_line_hits}')
                if comment_o:
                    reasons.append(f'含 {len(comment_o)} 行注释选项')
                mixed_items.append(
                    MixedItem(
                        key=o_key,
                        rule_id=rid,
                        field='options',
                        category='options_mixed',
                        exported=True,
                        details='；'.join(reasons),
                        rc9_original=o_val,
                    )
                )
                for hit in rc8_line_hits:
                    d = rc8_donors.option_line_donors[hit][0]
                    reusable_items.append(
                        ReusableItem(
                            key=o_key,
                            rule_id=rid,
                            field='options',
                            category='options_partial_in_mixed',
                            disposition='partial_in_exported_mixed',
                            rc9_original=hit,
                            rc8_donor_key=f'rules.csv#{d.rule_id}$options',
                            rc8_donor_original=d.original_line,
                            rc8_donor_translation=d.translated_line,
                            rc8_json_stage=d.stage,
                        )
                    )

        # --- 3. $script ---
        s_val = row['script']
        s_key = f'askoniaCrisis2.csv#{rid}$script'
        if '^n' in s_val:
            literal_backslash_n_cells.append(s_key)

        raw_s_lines = s_val.splitlines()
        active_s = [
            line.strip()
            for line in raw_s_lines
            if line.strip() and not line.strip().startswith('#')
        ]
        comment_s = [
            line.strip() for line in raw_s_lines if line.strip().startswith('#')
        ]
        has_comment_disp = any(DISPLAY_KEYWORD_RE.search(c) for c in comment_s)

        if not active_s:
            dispositions[(rid, 'script')] = (
                'exclude_comment_only' if comment_s else 'exclude_no_visible_payload'
            )
            continue

        parsed_cmds = [parse_script_line(line) for line in active_s]
        shortcut_lines = [line for cmd, line in parsed_cmds if cmd == 'SetShortcut']
        disp_lines = [
            (cmd, line) for cmd, line in parsed_cmds if cmd in DISPLAY_COMMANDS
        ]
        hard_lines = [
            (cmd, line)
            for cmd, line in parsed_cmds
            if cmd in HARD_DISPLAY_COMMANDS and (cmd != 'SDR_CMD' or '"' in line)
        ]
        hl_lines = [
            (cmd, line) for cmd, line in parsed_cmds if cmd in HIGHLIGHT_COMMANDS
        ]

        if not disp_lines and not hard_lines and not hl_lines:
            dispositions[(rid, 'script')] = 'exclude_pure_control'
            if shortcut_lines:
                hard_display_items.append(
                    HardDisplayItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_shortcut_excluded',
                        exported=False,
                        details=f'快捷键绑定参数不玩家可见: {shortcut_lines}',
                        rc9_original=s_val,
                    )
                )
            continue

        # Check pure code IDs (ANDRADA-* in AddTextSmall)
        if disp_lines and not hard_lines and not hl_lines:
            all_qs = [q for _, dl in disp_lines for q in extract_quoted_strings(dl)]
            if all_qs and all(PURE_CODE_ID_RE.fullmatch(q) for q in all_qs):
                dispositions[(rid, 'script')] = 'exclude_pure_id'
                hard_display_items.append(
                    HardDisplayItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_pure_code_id_excluded',
                        exported=False,
                        details=(
                            f'纯文件代码 ID（RC8 sdtuDebrisData1 保持英文）: {all_qs}'
                        ),
                        rc9_original=s_val,
                    )
                )
                continue

        # Check standalone highlight-only scripts
        if hl_lines and not disp_lines and not hard_lines:
            hl_targets = [
                t for _, hl in hl_lines for t in extract_highlight_targets(hl)
            ]
            if not any(contains_english(t) for t in hl_targets):
                dispositions[(rid, 'script')] = 'exclude_no_visible_payload'
                hard_display_items.append(
                    HardDisplayItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_numeric_highlight_excluded',
                        exported=False,
                        details=f'纯数字/符号高亮目标无英文: {hl_targets}',
                        rc9_original=s_val,
                    )
                )
                continue
            # Reusable only when Highlight "message for you" pairs with RC8 exact $text
            if (
                hl_lines == [('Highlight', 'Highlight "message for you"')]
                and row['text'] in rc8_donors.text_donors
            ):
                donor_id, donor_zh, stage = rc8_donors.script_line_donors[
                    'Highlight "message for you"'
                ]
                dispositions[(rid, 'script')] = 'exclude_reusable_script'
                reusable_items.append(
                    ReusableItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_highlight_paired_rc8',
                        disposition='exclude_reusable_script',
                        rc9_original=s_val,
                        rc8_donor_key=f'rules.csv#{donor_id}$script',
                        rc8_donor_original='Highlight "message for you"',
                        rc8_donor_translation=donor_zh,
                        rc8_json_stage=stage,
                    )
                )
                continue

        # Check AddTextSmall exact RC8 match
        if disp_lines and not hard_lines and not hl_lines:
            if all(line in rc8_donors.script_line_donors for _, line in disp_lines):
                donors = [rc8_donors.script_line_donors[line] for _, line in disp_lines]
                dispositions[(rid, 'script')] = 'exclude_reusable_script'
                reusable_items.append(
                    ReusableItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_display_exact_rc8',
                        disposition='exclude_reusable_script',
                        rc9_original=s_val,
                        rc8_donor_key=f'rules.csv#{donors[0][0]}$script',
                        rc8_donor_original=disp_lines[0][1],
                        rc8_donor_translation=donors[0][1],
                        rc8_json_stage=donors[0][2],
                    )
                )
                continue

        # Check AddBarEvent exact (title, blurb) RC8 match
        if (
            not disp_lines
            and not hl_lines
            and len(hard_lines) == 1
            and hard_lines[0][0] == 'AddBarEvent'
        ):
            bar_qs = extract_quoted_strings(hard_lines[0][1])
            if (
                len(bar_qs) == 2
                and (bar_qs[0], bar_qs[1]) in rc8_donors.bar_event_donors
            ):
                d_id, d_t, d_b, d_st = rc8_donors.bar_event_donors[
                    (bar_qs[0], bar_qs[1])
                ]
                dispositions[(rid, 'script')] = 'exclude_reusable_script'
                reusable_items.append(
                    ReusableItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_bar_event_exact_rc8',
                        disposition='exclude_reusable_script',
                        rc9_original=s_val,
                        rc8_donor_key=f'rules.csv#{d_id}$script',
                        rc8_donor_original=f'"{bar_qs[0]}" "{bar_qs[1]}"',
                        rc8_donor_translation=f'"{d_t}" "{d_b}"',
                        rc8_json_stage=d_st,
                    )
                )
                hard_display_items.append(
                    HardDisplayItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_add_bar_event_reusable',
                        exported=False,
                        details=f'AddBarEvent 双显示参数与 RC8 {d_id} 同源可复用',
                        rc9_original=s_val,
                    )
                )
                continue

        # Check if any active display text has English (exclude empty/punctuation-only)
        has_eng_payload = False
        for _, dl in (*disp_lines, *hard_lines):
            if any(contains_english(q) for q in extract_quoted_strings(dl)):
                has_eng_payload = True
                break
        if not has_eng_payload and hl_lines:
            hl_targets = [
                t for _, hl in hl_lines for t in extract_highlight_targets(hl)
            ]
            has_eng_payload = any(contains_english(t) for t in hl_targets)

        if not has_eng_payload:
            dispositions[(rid, 'script')] = 'exclude_no_visible_payload'
            continue

        dispositions[(rid, 'script')] = 'export_stage0'

        # Record mixed script items
        rc8_script_hits = [
            line for _, line in disp_lines if line in rc8_donors.script_line_donors
        ]
        bar_title_partial = []
        for cmd, line in hard_lines:
            if cmd == 'AddBarEvent':
                qs = extract_quoted_strings(line)
                if len(qs) == 2:
                    for (dt, _), (d_id, _, _, _) in rc8_donors.bar_event_donors.items():
                        if qs[0] == dt:
                            bar_title_partial.append((d_id, dt))
        if rc8_script_hits or has_comment_disp or bar_title_partial:
            reasons = []
            if rc8_script_hits:
                reasons.append(f'含 RC8 同源脚本显示行 {rc8_script_hits}')
            if bar_title_partial:
                reasons.append(f'AddBarEvent 标题同 RC8 {bar_title_partial[0][0]}')
            if has_comment_disp:
                reasons.append('含已注释的显示命令 (#AddTextSmall/#SetTooltip)')
            mixed_items.append(
                MixedItem(
                    key=s_key,
                    rule_id=rid,
                    field='script',
                    category='script_mixed',
                    exported=True,
                    details='；'.join(reasons),
                    rc9_original=s_val,
                )
            )
            for hit in rc8_script_hits:
                d_id, d_trans, d_st = rc8_donors.script_line_donors[hit]
                reusable_items.append(
                    ReusableItem(
                        key=s_key,
                        rule_id=rid,
                        field='script',
                        category='script_partial_in_mixed',
                        disposition='partial_in_exported_mixed',
                        rc9_original=hit,
                        rc8_donor_key=f'rules.csv#{d_id}$script',
                        rc8_donor_original=hit,
                        rc8_donor_translation=d_trans,
                        rc8_json_stage=d_st,
                    )
                )

        # Record hard-to-judge script display items (exported with guidance)
        hard_cats: list[str] = []
        hard_notes: list[str] = []
        for cmd, line in hard_lines:
            if cmd == 'AddBarEvent':
                hard_cats.append('AddBarEvent')
                hard_notes.append(
                    'AddBarEvent 第 2/3 引号参数为酒吧标题与描述，第 1 参数为选项 ID'
                )
            elif cmd == 'SetStoryOption':
                hard_cats.append('SetStoryOption')
                hard_notes.append(
                    'SetStoryOption 末位引号参数为剧情点确认日志文本，'
                    '前部为 ID/统计键/音效'
                )
            elif cmd == 'AddRaidObjective':
                hard_cats.append('AddRaidObjective')
                hard_notes.append(
                    'AddRaidObjective 第 2 参数为突袭目标显示文本，'
                    '其余为图标/危险度/经验/触发器'
                )
            elif cmd == 'SDR_CMD':
                hard_cats.append('SDR_CMD_quoted')
                hard_notes.append(
                    'SDR_CMD addSDInsurgentActivity 末位引号参数为市场近期动荡原因文本'
                )
            elif cmd == '$VAR_QUOTED':
                hard_cats.append('$callPC_var')
                hard_notes.append(
                    '设置 $callPC 变量并在下游 AddTextSmall "... $callPC ..." '
                    '中玩家可见输出'
                )
        for _, line in disp_lines:
            if line.startswith('AddText"'):
                hard_cats.append('AddText_no_space')
                hard_notes.append(
                    'AddText 与引号间缺少空格，原生 Misc.tokenize 仍拆分为 AddText 渲染'
                )
            if line.endswith('\\"') and not line.endswith('\\\\"'):
                hard_cats.append('AddTextSmall_broken_trailing_quote')
                hard_notes.append(
                    '行末含孤立转义引号 \\"，原生按 AddTextSmall 解析并多出尾引号 token'
                )
            if re.match(r'^SetTooltip\s+"[^"]+"\s+"', line):
                hard_cats.append('SetTooltip_quoted_option_id')
                hard_notes.append(
                    'SetTooltip 首个引号参数为选项 ID，不可翻译，仅翻译第二个引号参数'
                )
        if hl_lines and not disp_lines and not hard_lines:
            hard_cats.append('standalone_english_highlight')
            hard_notes.append(
                '独立高亮目标需与同规则/上游显示文本译名保持一致（含无引号参数）'
            )
        if '^n' in s_val:
            hard_cats.append('literal_backslash_n')
            hard_notes.append(
                '含字面量 \\n（CsvFile 归一化为 ^n），写回 CSV 时须保持 ^n 还原为 \\n'
            )
        if shortcut_lines:
            hard_cats.append('SetShortcut_with_display')
            hard_notes.append('同格含 SetShortcut ... "ESCAPE"，不可翻译快捷键参数')

        if hard_cats:
            hard_display_items.append(
                HardDisplayItem(
                    key=s_key,
                    rule_id=rid,
                    field='script',
                    category='+'.join(dict.fromkeys(hard_cats)),
                    exported=True,
                    details='；'.join(dict.fromkeys(hard_notes)),
                    rc9_original=s_val,
                )
            )

    disp_counts = Counter(
        f'{field}:{disp}' for (_, field), disp in dispositions.items()
    )
    return ClassificationReport(
        total_csv_rows=len(askonia_loader.original_data),
        comment_rows=comment_rows,
        empty_id_rows=empty_id_rows,
        active_rule_count=len(rows),
        dev_direct_count=len(dev_direct),
        dev_total_count=len(dev_all),
        non_dev_rule_count=len(non_dev),
        case_collision_pairs=case_collisions,
        literal_backslash_n_cells=tuple(sorted(literal_backslash_n_cells)),
        or_text_cells=tuple(sorted(or_text_cells)),
        dispositions=dispositions,
        disposition_counts=dict(sorted(disp_counts.items())),
        reusable_items=tuple(reusable_items),
        mixed_items=tuple(mixed_items),
        hard_display_items=tuple(hard_display_items),
    )


def report_summary_dict(report: ClassificationReport) -> dict[str, Any]:
    """Build a JSON-serializable summary of classification counts and invariants."""
    return {
        'total_csv_rows': report.total_csv_rows,
        'comment_rows': report.comment_rows,
        'empty_id_rows': report.empty_id_rows,
        'active_rule_count': report.active_rule_count,
        'dev_direct_count': report.dev_direct_count,
        'dev_total_count': report.dev_total_count,
        'non_dev_rule_count': report.non_dev_rule_count,
        'non_dev_total_cells': report.non_dev_rule_count * len(RULE_FIELDS),
        'export_stage0_count': len(report.export_keys),
        'case_collision_pairs': [list(p) for p in report.case_collision_pairs],
        'literal_backslash_n_count': len(report.literal_backslash_n_cells),
        'or_text_count': len(report.or_text_cells),
        'disposition_counts': report.disposition_counts,
        'reusable_checklist_count': len(report.reusable_items),
        'mixed_checklist_count': len(report.mixed_items),
        'hard_display_checklist_count': len(report.hard_display_items),
        'reusable_items_sample': [asdict(item) for item in report.reusable_items[:5]],
    }

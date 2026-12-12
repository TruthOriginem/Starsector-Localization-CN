"""Strict display-only AddText script guards for B2 (51 write, 3 held)."""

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
from para_tranz.temporary_scripts.rule_data_guards import MARKUP, VARIABLE
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

DEFAULT_STOCK = Path(
    'F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv'
)

APPROVED_INDICES: frozenset[int] = frozenset(
    {
        810,
        1037,
        1045,
        1048,
        1203,
        1261,
        1314,
        1315,
        1316,
        1321,
        1350,
        1364,
        1378,
        1381,
        1402,
        1418,
        1437,
        1574,
        1583,
        2344,
        2347,
        2654,
        4588,
        4589,
        4590,
        4591,
        4596,
        4597,
        4598,
        4599,
        4600,
        4607,
        4611,
        4613,
        4628,
        4657,
        4740,
        4814,
        4816,
        4818,
        4855,
        7139,
        7438,
        8080,
        8081,
        8112,
        8917,
        9696,
        10209,
        10212,
        10756,
    }
)

# Exclusions from B2_pending_script_AddText_only (never write or receipt):
# - other_team=True and #7221/#7233/#8407/#9062 are already excluded from the group.
# - The 3 rules below belong to B2 but fail strict RC8 reuse guards and stay pending.
EXCLUDED_OR_OTHER_INDICES: frozenset[int] = frozenset({7221, 7233, 8407, 9062})


@dataclass(frozen=True)
class HeldSpec:
    """Metadata and blocking reason for a B2 rule kept pending."""

    index: int
    rule_id: str
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$script'

    @property
    def key(self) -> Key:
        return ('csv', RULES, self.key_str)


HELD_SPECS: tuple[HeldSpec, ...] = (
    HeldSpec(
        index=1338,
        rule_id='ome_askSkillsSelNoSkillAdmin',
        reason=(
            '与 rule_nonbody_ome_rc9_holds.tsv 留审重合：$heOrShe 变量次数 '
            '1->2 不一致，且 administrator 译作“管理者”而非规范术语“管理员”'
        ),
    ),
    HeldSpec(
        index=1340,
        rule_id='ome_askHireSelMerc',
        reason=(
            '与 rule_nonbody_ome_rc9_holds.tsv 留审重合：保留未译英文 '
            '"credit"，且两处 AddText 的 \\n\\n 后多出前导空格改变段落缩进'
        ),
    ),
    HeldSpec(
        index=4864,
        rule_id='psi_disableIfCanNotPay',
        reason=(
            '$psi_playerCredits 由 Misc.getDGSCredits 生成并已带 ¢ 后缀，'
            'RC8 旧译追加“星币”导致 “5,000¢ 星币” 单位重复且缺句末句号，'
            '同时上游 psi_pilotBarter$text 仍在留审'
        ),
    ),
)

HELD_BY_ID: dict[str, HeldSpec] = {h.rule_id: h for h in HELD_SPECS}
HELD_INDICES: frozenset[int] = frozenset(h.index for h in HELD_SPECS)

ADD_TEXT_LINE = re.compile(
    r'^(?P<lead>\s*AddText[ \t]+")'
    r'(?P<label>(?:[^"\\]|\\.)*)'
    r'(?P<tail>"(?:[ \t]+\S+)?[ \t]*)$'
)
_ESCAPE_SEQ = re.compile(r'\\.')
_SOURCE_ALLOWED_ESCAPES = frozenset({r'\"', r'\n', r'\''})
_ZH_ALLOWED_ESCAPES = frozenset({r'\"', r'\n'})
_CREDIT_WORD = re.compile(r'\bcredits?\b', re.IGNORECASE)
_CENT_VARS = (
    '$psi_playerCredits',
    '$player.creditsStrC',
    '$psi_credits',
    '$distressPaymentC',
)
_CENT_DUP_UNIT = re.compile(
    '(?:' + '|'.join(re.escape(v) for v in _CENT_VARS) + r')[ \t]*星币'
)
_SET_HIGHLIGHTS_LINE = re.compile(r'^\s*SetTextHighlights[ \t]+(.+?)\s*$')
_OR_SPLIT = re.compile(r'(?:^|\n|\\n)OR(?:\n|\\n|$)')


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant fails."""
    if not condition:
        raise ReviewRequired(message)


def check_addtext_paragraph_script(source: str, translation: str) -> str | None:
    """Validate that translation only replaces AddText display literals cleanly."""
    src_lines = source.split('\n')
    zh_lines = translation.split('\n')
    if len(src_lines) != len(zh_lines):
        return '脚本行数变化'

    changed = 0
    for idx, (s_line, z_line) in enumerate(zip(src_lines, zh_lines, strict=True)):
        if s_line == z_line:
            continue
        changed += 1
        ms = ADD_TEXT_LINE.fullmatch(s_line)
        mz = ADD_TEXT_LINE.fullmatch(z_line)
        if ms is None or mz is None:
            return f'L{idx}: 改动行非规范 AddText 指令'
        if ms['lead'] != mz['lead'] or ms['tail'] != mz['tail']:
            return f'L{idx}: AddText 前缀、引号或颜色参数发生变化'

        s_lbl, z_lbl = ms['label'], mz['label']
        if s_lbl.startswith(r'\"') != z_lbl.startswith(r'\"'):
            return f'L{idx}: 句首转义引号边界不一致'
        if s_lbl.endswith(r'\"') != z_lbl.endswith(r'\"'):
            return f'L{idx}: 句末转义引号边界不一致'
        if (s_lbl[:1] == ' ') != (z_lbl[:1] == ' ') or (
            (s_lbl[-1:] == ' ') != (z_lbl[-1:] == ' ')
        ):
            return f'L{idx}: 首尾空白字符变化'

        s_escapes = set(_ESCAPE_SEQ.findall(s_lbl))
        z_escapes = set(_ESCAPE_SEQ.findall(z_lbl))
        if s_escapes - _SOURCE_ALLOWED_ESCAPES:
            return f'L{idx}: 原文含未批准转义：{sorted(s_escapes)}'
        if z_escapes - _ZH_ALLOWED_ESCAPES:
            return f'L{idx}: 译文含未批准转义：{sorted(z_escapes)}'

        if _OR_SPLIT.search(s_lbl) or _OR_SPLIT.search(z_lbl):
            return f'L{idx}: AddText 含 OR 分支需单独核查'

        s_paras = s_lbl.split(r'\n')
        z_paras = z_lbl.split(r'\n')
        if len(s_paras) != len(z_paras):
            return f'L{idx}: 转义换行段落数变化'
        for p_idx, (sp, zp) in enumerate(zip(s_paras, z_paras, strict=True)):
            if (sp[:1] == ' ') != (zp[:1] == ' '):
                return f'L{idx}.P{p_idx}: 段首空格缩进变化'

        s_clean = s_lbl.replace(r'\"', '').replace(r'\'', "'").replace(r'\n', '\n')
        z_clean = z_lbl.replace(r'\"', '').replace(r'\n', '\n')
        if not z_clean.strip():
            return f'L{idx}: 译文内容为空'

        if Counter(VARIABLE.findall(s_clean)) != Counter(VARIABLE.findall(z_clean)):
            return f'L{idx}: 变量拼写或次数不一致'
        if MARKUP.search(VARIABLE.sub('', s_clean) + VARIABLE.sub('', z_clean)):
            return f'L{idx}: 显示文本含控制标记或未转义反斜杠/花括号/中文弯引号'
        if _CREDIT_WORD.search(z_clean):
            return f'L{idx}: 译文残留未译英文 credit'
        if _CENT_DUP_UNIT.search(z_clean):
            return f'L{idx}: 带 ¢ 后缀变量后重复追加“星币”'

        # Verify subsequent SetTextHighlights $var arguments preserve space boundaries.
        for follow in zh_lines[idx + 1 :]:
            if ADD_TEXT_LINE.fullmatch(follow):
                break
            hm = _SET_HIGHLIGHTS_LINE.fullmatch(follow)
            if not hm:
                continue
            for tok in hm[1].split():
                if tok.startswith('$') and tok in VARIABLE.findall(z_clean):
                    if f' {tok} ' not in z_clean and not z_clean.startswith(f'{tok} '):
                        return f'L{idx}: 高亮变量 {tok} 缺少空格边界'

    if changed == 0:
        return '未修改任何 AddText 行'
    return None


def load_manifest_records(
    manifest_path: Path | None = None,
) -> list[dict[str, object]]:
    """Load raw manifest records and verify exact 51-key coverage."""
    path = manifest_path or Path(__file__).with_name('manifest.json')
    rows: list[dict[str, object]] = json.loads(path.read_text(encoding='utf-8'))
    indices = {int(str(r['index'])) for r in rows}
    require(
        len(rows) == len(APPROVED_INDICES) and indices == APPROVED_INDICES,
        'AddText 正文段落批清单索引或条数不符',
    )
    require(
        not (APPROVED_INDICES & HELD_INDICES)
        and not (APPROVED_INDICES & EXCLUDED_OR_OTHER_INDICES),
        '批准索引与留审或排除索引存在交叠',
    )
    return rows


def approvals(manifest_path: Path | None = None) -> list[Approval]:
    """Load and validate the 51 approved B2 AddText paragraph entries."""
    rows = load_manifest_records(manifest_path)
    result: list[Approval] = []
    for row in rows:
        key = str(row['key'])
        rid = str(row['id'])
        src = str(row['source'])
        zh = str(row['translation'])
        require(
            key == f'rules.csv#{rid}$script' and bool(src) and bool(zh) and src != zh,
            f'{key}: 清单键或内容无效',
        )
        err = check_addtext_paragraph_script(src, zh)
        require(err is None, f'{key}: 清单未通过 AddText 脚本守卫：{err}')
        result.append(Approval(key=key, rule_id=rid, source=src, translation=zh))
    require(len({a.key for a in result}) == len(APPROVED_INDICES), '清单存在重复键')
    return result


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    batch: list[Approval] | None = None,
) -> None:
    """Verify RC8 source/translation, RC9 control fields, and 3 held defects."""
    entries = batch if batch is not None else approvals()
    for a in entries:
        old_row = original.get(a.rule_id, {})
        zh_row = translated.get(a.rule_id, {})
        rc9_row = stock.get(a.rule_id, {})
        require(
            old_row.get('script') == a.source
            and rc9_row.get('script') == a.source
            and zh_row.get('script') == a.translation
            and all(
                old_row.get(field) == rc9_row.get(field) == zh_row.get(field)
                for field in ('id', 'trigger', 'conditions', 'notes')
            ),
            f'{a.key}: RC8 原文、旧译或 RC9 控制字段不符',
        )

    for held in HELD_SPECS:
        old_row = original.get(held.rule_id, {})
        zh_row = translated.get(held.rule_id, {})
        rc9_row = stock.get(held.rule_id, {})
        require(
            bool(old_row)
            and old_row.get('script') == rc9_row.get('script')
            and all(
                old_row.get(field) == rc9_row.get(field) == zh_row.get(field)
                for field in ('id', 'trigger', 'conditions', 'notes')
            ),
            f'{held.key_str}: 留审规则 RC8/RC9 控制字段或原文发生漂移',
        )
        err = check_addtext_paragraph_script(
            rc9_row.get('script', ''), zh_row.get('script', '')
        )
        require(
            err is not None,
            f'{held.key_str}: 留审规则的 RC8 旧译意外通过了脚本守卫',
        )


def verify_inventory(
    inventory: Mapping[Key, Candidate],
    *,
    manifest_path: Path | None = None,
) -> None:
    """Verify exact inventory indices and status for all 54 B2 entries."""
    ordered_keys = list(inventory)
    for row in load_manifest_records(manifest_path):
        idx = int(str(row['index']))
        key: Key = ('csv', RULES, str(row['key']))
        src = str(row['source'])
        zh = str(row['translation'])
        require(
            idx < len(ordered_keys) and ordered_keys[idx] == key,
            f'盘点索引 #{idx} 与 {key[2]} 不匹配',
        )
        entry = inventory[key]
        require(
            entry.status == 'review_rule_action_or_markup'
            and normalize(entry.source) == src
            and normalize(entry.translation) == zh
            and normalize(entry.target or '') == src,
            f'{key[2]}: 盘点状态、原文或旧译与批清单不符',
        )

    for held in HELD_SPECS:
        require(
            held.index < len(ordered_keys) and ordered_keys[held.index] == held.key,
            f'盘点索引 #{held.index} 与留审键 {held.key_str} 不匹配',
        )
        entry = inventory[held.key]
        require(
            entry.status == 'review_rule_action_or_markup'
            and normalize(entry.source) == normalize(entry.target or ''),
            f'{held.key_str}: 留审键盘点状态异常',
        )


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    batch: list[Approval] | None = None,
) -> None:
    """Audit hook for the 51 approved AddText script writes and 3 held keys."""
    entries = batch if batch is not None else approvals()
    batch_keys = {('csv', RULES, a.key) for a in entries}
    present = receipts & batch_keys
    require(
        len(present) in (0, len(entries)),
        'AddText 正文段落批 51 条回执必须全部存在或全部缺席',
    )

    for a in entries:
        key: Key = ('csv', RULES, a.key)
        s_row = stock.get(a.rule_id)
        o_row = overlay.get(a.rule_id)
        require(s_row is not None and o_row is not None, f'缺少规则 {a.rule_id}')
        assert s_row is not None and o_row is not None
        require(s_row.get('script') == a.source, f'{a.key}: RC9 原文与清单不符')
        expected = a.translation if key in receipts else a.source
        require(
            o_row.get('script') == expected,
            f'{a.key}: 隔离层译文或回执状态不符',
        )
        if key in receipts:
            err = check_addtext_paragraph_script(a.source, expected)
            require(err is None, f'{a.key}: 隔离层脚本未通过守卫：{err}')
        for field in ('id', 'trigger', 'conditions', 'notes'):
            require(
                s_row.get(field) == o_row.get(field),
                f'{a.rule_id}.{field}: 非目标控制字段发生变化',
            )

    for held in HELD_SPECS:
        s_row = stock.get(held.rule_id)
        o_row = overlay.get(held.rule_id)
        require(s_row is not None and o_row is not None, f'缺少留审规则 {held.rule_id}')
        assert s_row is not None and o_row is not None
        require(
            held.key not in receipts and o_row.get('script') == s_row.get('script'),
            f'{held.key_str}: {held.reason}',
        )

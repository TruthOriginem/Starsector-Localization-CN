"""Validate local ParaTranz v3 snapshots and generate per-Jar write plans."""

import argparse
import base64
import json
import re
import tempfile
import unicodedata
import warnings
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from para_tranz import arc_unrest
from para_tranz.config import split_header
from para_tranz.utils.util import String
from para_tranz.values import has_translation
from para_tranz.version import GAME_VERSION as TARGET_VERSION

from . import v3_campaign_review as campaign
from .v3_catalog import _BINDINGS_HEADER, _location, _parse_text, _rows
from .v3_context import GAME_VERSION, DisplayNames, merge_context

_KEY = re.compile(r'([^/\\:#\s*?"<>|]+\.jar)#[0-9]{6}')
_OWNER = r'[\w$]+(?:/[\w$]+)*'
_METHOD = re.compile(r'[\w$]+|<init>|<clinit>')
_FIELD_TYPE = rf'\[*(?:[BCDFIJSZ]|L{_OWNER};)'
_DESCRIPTOR = re.compile(rf'\((?:{_FIELD_TYPE})*\)(?:{_FIELD_TYPE}|V)')
_REVIEW_GROUP = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
_TAB_CHAINS = {
    'Fleet': (56, 3574),
    'Cargo': (57, 3572),
    'Refit': (58, 3568, 3569, 3570, 3575),
    'Officers': (59, 3576),
    'Outposts': (60, 3577),
    'Map': (61, 3571),
    'Character': (62, 3573),
}
_BAY = (4407, 4416, 4417)
_AA_SUFFIX = (3638, 3654, 3662, 3664)
_AA_OFF = (3639, 3655, 3663, 3665)
_OBF = 'starfarer_obf.jar'
_API = 'starfarer.api.jar'


def _keys(jar: str, *numbers: int) -> tuple[str, ...]:
    return tuple(f'{jar}#{n:06}' for n in numbers)


def _obf_keys(numbers: tuple[int, ...]) -> set[str]:
    return set(_keys(_OBF, *numbers))


# Two independent size rows. The tooltip reuses a previously translated prefix.
_DESIGN_SIZE_GROUPS = {
    'codex-design-size': set(_keys(_API, *range(7494, 7506))),
    'tooltip-design-size': _obf_keys((4592, *range(5107, 5118))),
}


# 按调用位置指定正文、高亮，不能依赖组表或快照行序。
_HIGHLIGHT_GROUPS = {
    'officer-deactivate-info': _keys(_OBF, 5124, 5125),
    'officer-reactivate-info': _keys(_OBF, 5126, 5127),
    'officer-reactivate-remote': _keys(_OBF, 5129, 5130),
    'codex-parts-warning': _keys(_OBF, 5173, 5174),
    'tooltip-parts-warning': _keys(_OBF, 5185, 5186),
    'duel-tutorial-escape': _keys(_API, 1636, 8158),
    'kallichore-hegemony': _keys(_API, 4851, 8166),
    'burst-topology': _keys(_API, 5724, 5725, 8169),
}
_LATE_HIGHLIGHTS = {
    'askonia-rao-rebels',
    'duel-tutorial-escape',
    'kallichore-hegemony',
    'burst-topology',
}
_DISPLAY_GROUPS = {
    **campaign.GROUPS,
    **_HIGHLIGHT_GROUPS,
    'officer-activation-buttons': _keys(_OBF, 5120, 5121, 5122),
    'officer-tooltip-monthly-salary': _keys(_OBF, 4853, 4854, 4855, 5135),
    'captain-picker-view': _keys(_OBF, 5139, 5140),
    'perma-mod-parts-source': _keys(_OBF, 5167, 5168),
    'perma-mod-parts-stock': _keys(_OBF, 5169, 5170, 5171),
    'derelict-contingent-footnote': _keys(_API, 6215, 6216),
    'polarized-armor-footnote': _keys(_API, 6431, 6432),
    'hull-restoration-chance': _keys(_API, 7514, 7515),
    'hull-restoration-parts': _keys(_API, 7516, 7517),
    'polarized-armor-speed': _keys(_API, 7518, 7519),
    'recent-unrest': campaign.UNREST,
    'crisis-outcome': _keys(_API, 8160, 8162),
    'hub-task': _keys(_API, 8163, 8164),
    'storage-gain': _keys(_API, 8167, 8168),
    'abyss-deep-space': _keys(_API, 8174, 8175),
    'hauler-deep-space': _keys(_API, 8196, 8197),
    # makeStoryOption 直接拼接数量和百分比，不读取跨包的 Misc.STORY。
    'option-sp-xp': _keys(_OBF, 5228, 5229),
    'fighter-blueprints': _keys(_OBF, 5230),
}
_WAIT_FOR_EMPTY = _DESIGN_SIZE_GROUPS.keys() | _DISPLAY_GROUPS.keys()

# 这些位置的百分比由实参或相邻常量提供，只有过载时间后缀自带 %。
_DISPLAY_SITES = {
    *_keys(_OBF, 4853, 4854, 4855, *range(5118, 5195)),
    *_keys(_API, *range(7506, 7523)),
}
_DISPLAY_SYMBOLS = {
    'starfarer.api.jar#007507': '-',
    **dict.fromkeys(_keys(_API, 7508, 7509, 7510, 7519), '*'),
    'starfarer.api.jar#007512': '+',
    'starfarer.api.jar#007518': '+',
}
_EXTERNAL_MULTIPLIER = {
    'starfarer_obf.jar#005128',
    *_DISPLAY_GROUPS['hull-restoration-parts'],
}


# These display values are also looked up by exact text in another method.
_EXACT_LOOKUPS = {
    **{
        f'tab-{label.lower()}': (label, _obf_keys(ids))
        for label, ids in _TAB_CHAINS.items()
    },
    'fighter-bay': ('Fighter Bay', _obf_keys(_BAY)),
    'aa-suffix': (' samples', _obf_keys(_AA_SUFFIX)),
    'aa-off': ('Off', _obf_keys(_AA_OFF)),
    'tutorial-deploy': (
        'Deploy',
        {'starfarer_obf.jar#004217', 'starfarer_obf.jar#004887'},
    ),
    'fleet-casualty-zero': (
        'no',
        {
            'starfarer.api.jar#000575',
            'starfarer.api.jar#000564',
            'starfarer.api.jar#000565',
        },
    ),
    'usurpers-caden-fleet-name': (
        "Lion's Guard Grand Armada",
        {
            'starfarer.api.jar#001853',
            'starfarer.api.jar#004971',
            'starfarer.api.jar#004972',
        },
    ),
    'usurpers-hyder-fleet-name': (
        'Askonia System Defense Armada',
        {
            'starfarer.api.jar#001854',
            'starfarer.api.jar#004969',
            'starfarer.api.jar#004970',
        },
    ),
}
_STAGES = {-1, 0, 1, 2, 3, 5, 9}
# Java Formatter argument specifiers; %% and %n do not consume arguments.
_FORMAT = re.compile(
    r'%(?:(?P<index>[1-9][0-9]*)\$)?(?P<flags>[-#+ 0,(<]*)'
    r'(?P<width>[0-9]+)?(?:\.(?P<precision>[0-9]+))?'
    r'(?:(?P<date>[tT])(?P<date_conversion>[HIklMSLNpzZsQBbhAaCYyjmdeRTrDFc])|(?P<conversion>[bBhHsScCdoxXeEfgGaA%n]))'
)
# 游戏变量用 ASCII 标识符，紧邻的汉字和下一个 $ 变量不属于变量名。
_MARKERS = re.compile(r'\$[A-Za-z0-9_]+|</?[A-Za-z][^>]*>|\[[A-Za-z/][^\]\r\n]*\]')
# 按键设置、模拟器开关和存档空槽的括号是显示文字。仅认可完整的原译文对。
_DISPLAY_LABELS = {
    'starfarer_obf.jar#003828': ('<none>', '<未指定>'),
    'starfarer_obf.jar#003829': ('<press a key>', '<按一个键来指定按键>'),
    'starfarer_obf.jar#004869': (' [off]', ' [关闭]'),
    'starfarer_obf.jar#004870': (' [on]', ' [开启]'),
    'starfarer_obf.jar#004871': (' [on]', ' [开启]'),
    'starfarer_obf.jar#004872': (' [off]', ' [关闭]'),
    'starfarer_obf.jar#005056': ('<empty slot>', '<空槽位>'),
}
_SALVAGE_ARTICLE_SITES = _keys(_API, 5880, 5926, 5999)
# RC10 的 CORE_CHARACTER 固定为 C，原版设置页不可改。按钮初始化自动补 [C]，
# advanceImpl 随后整串覆写，普通态和升级提醒必须与初始化配套。
_CHARACTER_TAB = {
    'starfarer_obf.jar#004994': ('Character', '角色技能'),
    'starfarer_obf.jar#005042': ('Character +', '角色技能 [C] +'),
    'starfarer_obf.jar#005043': ('Character', '角色技能 [C]'),
}


@dataclass(frozen=True)
class _Site:
    key: str
    owner: str
    method: str
    descriptor: str
    ordinal: int
    original: str
    draft: str

    def render_write(self, translation: str) -> str:
        return (
            '\t'.join(
                (
                    self.key,
                    self.owner,
                    self.method,
                    self.descriptor,
                    str(self.ordinal),
                    _encode(self.original),
                    _encode(translation),
                )
            )
            + '\n'
        )


def _encode(text: str) -> str:
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def _decode(value: str) -> str:
    return base64.b64decode(value, validate=True).decode('utf-8')


def _read_manifest(path: Path) -> dict[str, _Site]:
    sites: dict[str, _Site] = {}
    targets: set[tuple[str, str, str, int]] = set()
    jar: str | None = None
    with path.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            label = f'{path}:{number}'
            fields = line.removesuffix('\n').split('\t')
            if len(fields) != 7:
                raise ValueError(f'{label}: expected seven TSV columns without header')
            key, owner, method, descriptor, ordinal, original, draft = fields
            match = _KEY.fullmatch(key)
            if match is None or key in sites:
                raise ValueError(f'{label}: invalid or duplicate key {key!r}')
            if jar is not None and jar != match[1]:
                raise ValueError(f'{label}: expected one Jar ({jar}), got {match[1]}')
            jar = match[1]
            if not (
                re.fullmatch(_OWNER, owner)
                and _METHOD.fullmatch(method)
                and _DESCRIPTOR.fullmatch(descriptor)
                and re.fullmatch(r'[0-9]{1,10}', ordinal)
                and int(ordinal) <= 2_147_483_647
            ):
                raise ValueError(f'{label}: invalid stable use site for {key}')
            target = (owner, method, descriptor, int(ordinal))
            if target in targets:
                raise ValueError(f'{label}: duplicate use site for {key}')
            targets.add(target)
            try:
                sites[key] = _Site(key, *target, _decode(original), _decode(draft))
            except ValueError as exc:
                raise ValueError(f'{label}: invalid base64 UTF-8 for {key}') from exc
    return sites


def _unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON member {key!r}')
        result[key] = value
    return result


def _read_display_percent_sites(path: Path, sites: dict[str, _Site]) -> set[str]:
    approved: set[str] = set()
    used: set[tuple[tuple[str, str, str], int]] = set()
    for label, key, method, data in _rows(path, _BINDINGS_HEADER):
        if (site := sites.get(key)) is None:
            raise ValueError(f'{label}: unknown literal percent site {key}')
        raw_ordinal, expected = data
        ordinal = _location(label, key, method, raw_ordinal, used)
        original = _parse_text(label, 'expected_original_json', expected)
        if (method, ordinal, original) != (
            (site.owner, site.method, site.descriptor),
            site.ordinal,
            site.original,
        ):
            raise ValueError(f'{label}: literal percent binding mismatch for {key}')
        approved.add(key)
    return approved


def review_table(path: Path, keys: set[str]) -> dict[str, list[str]]:
    """按物理文件校验成员归属。翻译导航和实际写入共用此表。"""
    groups: dict[str, list[str]] = {}
    membership: dict[str, str] = {}
    with path.open(encoding='utf-8') as stream:
        if stream.readline().removesuffix('\n') != 'group\tkey':
            raise ValueError(f'{path}:1: expected TSV header group<TAB>key')
        for number, line in enumerate(stream, 2):
            label = f'{path}:{number}'
            fields = line.removesuffix('\n').split('\t')
            if len(fields) != 2:
                raise ValueError(f'{label}: expected group and key TSV columns')
            group, key = fields
            if not _REVIEW_GROUP.fullmatch(group):
                raise ValueError(f'{label}: invalid review group ID {group!r}')
            if key not in keys:
                raise ValueError(f'{label}: unknown review group key {key!r}')
            if (previous := membership.get(key)) is not None:
                if previous == group:
                    raise ValueError(f'{label}: duplicate member {key} in {group!r}')
                raise ValueError(
                    f'{label}: {key} belongs to both {previous!r} and {group!r}'
                )
            membership[key] = group
            groups.setdefault(group, []).append(key)
    if not groups:
        raise ValueError(f'{path}: expected at least one review group member')
    return groups


def _read_review_groups(path: Path, sites: dict[str, _Site]) -> dict[str, list[str]]:
    groups = review_table(path, set(sites))
    membership = {key for members in groups.values() for key in members}
    for name, keys in _DESIGN_SIZE_GROUPS.items():
        if name in groups or (keys - {'starfarer_obf.jar#004592'}).intersection(sites):
            if set(groups.get(name, ())) != keys:
                raise ValueError(f'{path}: {name} 需要完整的设计类型与船体级别组')
    for name, members in _DISPLAY_GROUPS.items():
        # 旧清单已有正文（测绘还有第一个高亮），新高亮入表时才要求完整组。
        required = members[-1:] if name in _LATE_HIGHLIGHTS else members
        if name in groups or not sites.keys().isdisjoint(required):
            if set(groups.get(name, ())) != set(members):
                raise ValueError(f'{path}: {name} 需要完整的联审组')
    for name, (original, keys) in _EXACT_LOOKUPS.items():
        if name in groups or keys.intersection(membership):
            if set(groups.get(name, ())) != keys or any(
                sites[key].original != original for key in keys
            ):
                raise ValueError(f'{path}: {name} 需要完整的原文判等组：{original!r}')
    return groups


# These methods format one sentence *after* concatenation. Bind the
# exceptions to their exact use sites, never to repeated text or a whole class.
# The second sentence inserts getHeOrShe() between its two literals.
_JOINED_FORMATS = (
    (
        'starfarer.api.jar',
        'shadow/starfarer_api/class_000236',
        'method_000617',
        '()Ljava/lang/String;',
        ((2420, 37), (2421, 39), (2422, 41)),
        '',
    ),
    (
        'starfarer.api.jar',
        'shadow/starfarer_api/class_000238',
        'method_000628',
        '(Ljava/lang/String;Ljava/lang/Object;)V',
        ((2460, 68), (2461, 73)),
        '{pronoun}',
    ),
    # MarketTooltipFactory$8: size, faction prefix, then stability.
    (
        'starfarer_obf.jar',
        'shadow/starfarer_obf/class_000057',
        'method_000126',
        '(Z)V',
        ((581, 79), (582, 83)),
        '{location}',
    ),
)


def _validate_translations(
    sites: dict[str, _Site], translations: dict[str, str]
) -> None:
    joined: set[str] = set()
    for jar, owner, method, descriptor, members, separator in _JOINED_FORMATS:
        keys = [f'{jar}#{number:06}' for number, _ in members]
        if not all(key in translations for key in keys):
            # Missing or untranslated fragments retain strict per-site checks.
            continue
        if not all(
            (
                sites[key].owner,
                sites[key].method,
                sites[key].descriptor,
                sites[key].ordinal,
            )
            == (owner, method, descriptor, ordinal)
            for key, (_, ordinal) in zip(keys, members, strict=True)
        ):
            continue
        _validate_format(
            ', '.join(keys),
            separator.join(sites[key].original for key in keys),
            separator.join(translations[key] for key in keys),
        )
        joined.update(keys)
    character_tab = TARGET_VERSION == '0.98.5a-RC10' and all(
        key in translations and (sites[key].original, translations[key]) == pair
        for key, pair in _CHARACTER_TAB.items()
    )
    for key, translation in translations.items():
        original = sites[key].original
        if key not in joined:
            _validate_write(key, original, translation)
        _warn_display(key, original, translation, character_tab=character_tab)


def _validate_controls(sites: dict[str, _Site], translations: dict[str, str]) -> None:
    """Treat an unwritten control literal as its stock value, even in partial plans."""

    def value(original: str, *numbers: int) -> str:
        keys = [f'starfarer_obf.jar#{n:06}' for n in numbers]
        for key in keys:
            if key in translations and sites[key].original != original:
                raise ValueError(f'控制原文漂移：{key}')
        values = {translations.get(key, original) for key in keys}
        if len(values) != 1 or not (text := values.pop()).strip():
            raise ValueError(f'{original!r} 有效值必须一致且非空：{keys}')
        return text

    tabs = {value(original, *ids) for original, ids in _TAB_CHAINS.items()}
    if len(tabs) != len(_TAB_CHAINS):
        raise ValueError('页签有效值发生碰撞')

    sizes = [
        value(label, n) for n, label in enumerate(('Large', 'Medium', 'Small'), 4397)
    ]
    types = [
        value(label, n)
        for n, label in enumerate(
            (
                ' Ballistic',
                ' Energy',
                ' Missile',
                ' Universal',
                ' Hybrid',
                ' Synergy',
                ' Composite',
            ),
            4400,
        )
    ]
    keys = {size + kind for size in sizes for kind in types}
    keys.add(value('Fighter Bay', *_BAY))
    if len(keys) != len(sizes) * len(types) + 1:
        raise ValueError('槽位有效值发生碰撞')

    suffix = value(' samples', *_AA_SUFFIX)
    off = value('Off', *_AA_OFF)
    if re.search(r'[\\^$.|?*+()\[\]{}\d-]', suffix):
        raise ValueError('采样后缀包含不安全字符')
    stripped = off.replace(suffix, '')
    # Integer.parseInt consumes UTF-16 chars, not supplementary code points.
    if re.fullmatch(r'[+-]?\d+', stripped) and all(ord(c) <= 0xFFFF for c in stripped):
        digits = ''.join(
            str(unicodedata.decimal(c)) for c in stripped.lstrip('+-')
        ).lstrip('0')
        limit = '2147483648' if stripped.startswith('-') else '2147483647'
        if (len(digits), digits) <= (len(limit), limit):
            raise ValueError('采样关闭值不能解析为整数')


def _snapshot_rows(path: Path, sites: dict[str, _Site]) -> list[dict[str, Any]]:
    rows = json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members
    )
    if not isinstance(rows, list):
        raise ValueError(f'{path}: expected a ParaTranz JSON array')
    seen: set[str] = set()
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(key := row.get('key'), str):
            raise ValueError(f'{path}: entry {number} requires a string key')
        if key in seen:
            raise ValueError(f'{path}: duplicate key {key!r}')
        if key not in sites:
            raise ValueError(f'{path}: unknown key {key!r}')
        seen.add(key)
        original = row.get('original')
        translation = row.get('translation')
        stage = row.get('stage')
        if not isinstance(original, str) or original != sites[key].original:
            raise ValueError(f'{path}: original mismatch for {key}')
        if not isinstance(translation, str):
            raise ValueError(f'{path}: translation must be a string for {key}')
        if type(stage) is not int or stage not in _STAGES:
            raise ValueError(f'{path}: invalid stage for {key}')
        if 'context' in row and not isinstance(row['context'], str):
            raise ValueError(f'{path}: context must be a string for {key}')
        split_header(row.get('context', ''))
    missing = sites.keys() - seen
    if missing:
        example = ', '.join(sorted(missing)[:3])
        raise ValueError(f'{path}: missing {len(missing)} manifest key(s): {example}')
    return rows


def _placeholders(key: str, text: str) -> Counter[tuple[int, str]]:
    """Resolve ordinary, explicit and relative Java Formatter argument indexes."""
    result: Counter[tuple[int, str]] = Counter()
    ordinary = 0
    previous: int | None = None
    for match in _FORMAT.finditer(text):
        # A word after a literal percent ("% bonus", "%, based on ...") can
        # look like a conversion. A preceding digit alone never rules one out.
        if (
            match['flags'] in (' ', ', ')
            and not (match['index'] or match['width'] or match['precision'])
            and match.end() < len(text)
            and text[match.end()].isascii()
            and text[match.end()].isalpha()
        ):
            continue
        conversion = match['conversion'] or match['date_conversion']
        if conversion in '%n' and not match['date']:
            continue
        flags = match['flags']
        if '<' in flags:
            if previous is None or match['index']:
                raise ValueError(f'{key}: 格式参数引用无效')
            index = previous
        elif match['index']:
            index = int(match['index'])
        else:
            ordinary += 1
            index = ordinary
        previous = index
        kind = 't' + conversion if match['date'] else conversion.lower()
        result[index, kind] += 1
    return result


def _validate_write(key: str, original: str, translation: str) -> None:
    _validate_format(key, original, translation)
    campaign.validate_fragment(key, original, translation)
    if key in _DISPLAY_SITES:
        if translation.count('%') != original.count('%') or '％' in translation:
            raise ValueError(f'{key}: 字面百分号数量不一致')
        if key == 'starfarer.api.jar#007520' and not translation.startswith('%'):
            raise ValueError(f'{key}: 过载时间后缀须以 % 开头')
        if (symbol := _DISPLAY_SYMBOLS.get(key)) and translation.count(symbol) != 1:
            raise ValueError(f'{key}: 须保留一个 {symbol}')
        if key in _EXTERNAL_MULTIPLIER and '×' in translation:
            raise ValueError(f'{key}: 倍率已带 ×')


def _validate_format(key: str, original: str, translation: str) -> None:
    if _placeholders(key, original) != _placeholders(key, translation):
        raise ValueError(f'{key}: 格式参数的数量、类型或对应关系不一致')


def _warn_display(
    key: str, original: str, translation: str, *, character_tab: bool = False
) -> None:
    # The dollar in a Formatter index (e.g. %2$s) does not introduce a game token.
    def markers(text: str) -> Counter[str]:
        return Counter(_MARKERS.findall(_FORMAT.sub(' ', text)))

    expected, actual = markers(original), markers(translation)
    # 三处打捞提示的英文冠词可省略，实体名仍须恰好出现一次。
    omitted_article = (
        key in _SALVAGE_ARTICLE_SITES
        and original.startswith('While exploring $aOrAn $nameInText, ')
        and expected == {'$aOrAn': 1, '$nameInText': 1}
        and actual == {'$nameInText': 1}
    )
    if (
        expected != actual
        and not omitted_article
        and not (character_tab and key in _CHARACTER_TAB)
        and _DISPLAY_LABELS.get(key) != (original, translation)
    ):
        warnings.warn(f'{key}: 变量或标签有变化，请检查', stacklevel=2)
    if any(
        unicodedata.category(c) in {'Cc', 'Cf', 'Cs'} and c not in '\n\t'
        for c in translation
    ):
        warnings.warn(f'{key}: 含特殊字符，请检查', stacklevel=2)


def _write_output(output: Path, text: str, *inputs: Path) -> None:
    if any(output.resolve() == path.resolve() for path in inputs):
        raise ValueError('output must be distinct from every input')
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', encoding='utf-8', newline='\n', dir=output.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        temporary.replace(output)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _headers(
    sites: dict[str, _Site], mappings: Path, version: str
) -> tuple[dict[str, str], Path]:
    names = DisplayNames(mappings, version, next(iter(sites)).partition('#')[0])
    headers = {
        key: names.header(key, site.owner, site.method, site.descriptor, site.ordinal)
        for key, site in sites.items()
    }
    return headers, names.path


def export_snapshot(
    manifest: Path,
    output: Path,
    *,
    reference_version: str,
    include_drafts: bool = False,
    mappings: Path,
    format_context: Callable[[str, str], str] | None = None,
) -> int:
    """首次导出可选 stage 0 草稿；已有完整快照仅刷新上下文。"""
    if not GAME_VERSION.fullmatch(reference_version):
        raise ValueError('reference_version must be a game version such as 0.98a-RC8')
    sites = _read_manifest(manifest)
    inputs = [manifest]
    headers = {}
    if sites:
        headers, tiny = _headers(sites, mappings, reference_version)
        inputs.append(tiny)
    if output.exists():
        rows = _snapshot_rows(output, sites)
        changed = False
        for row in rows:
            key = row['key']
            context = merge_context(key, headers[key], row)
            if format_context is not None:
                context = format_context(key, context)
            if context != row.get('context'):
                row['context'] = context
                changed = True
        if not changed:
            return len(rows)
    else:
        rows = [
            {
                'key': site.key,
                'original': site.original,
                'translation': site.draft if include_drafts else '',
                'stage': 0,
                'context': format_context(site.key, headers[site.key])
                if format_context is not None
                else headers[site.key],
            }
            for site in sites.values()
        ]
    text = json.dumps(rows, ensure_ascii=False, indent=4)
    _write_output(output, text, *inputs)
    return len(rows)


@dataclass(frozen=True)
class SnapshotFiles:
    manifest: Path
    snapshot: Path
    output: Path
    review_groups: Path | None = None
    literal_percent_sites: Path | None = None


# RC10 的 Misc.STORY 由两个 Jar 共用。下列旧组和以 story- 开头的组
# 也属于同一原子单元；Java 端仍按真实指令位置独立检查完整性。
_STORY_GROUPS = {
    'elite-skill-cost',
    'retrain-cost',
    'bonus-xp-balance',
    'max-level-bonus-xp',
    'recover-one-point',
    'recovery-bonus-xp',
    'difficult-recovery-cost',
}


def shares_story(group: str) -> bool:
    return group.startswith('story-') or group in _STORY_GROUPS


def import_snapshots(
    sources: list[SnapshotFiles],
    *,
    rules: dict[str, String] | None = None,
    mappings: Path | None = None,
) -> int:
    """先核对所有身份，再按联审组选择生效值。草稿不改变快照或相邻键的状态。"""
    plans = []
    arc = None
    inputs = set()
    outputs = set()
    story = set()
    pending = set()
    for source in sources:
        inputs.update(
            path.resolve()
            for path in (
                source.manifest,
                source.snapshot,
                source.review_groups,
                source.literal_percent_sites,
            )
            if path is not None
        )
        outputs.add(source.output.resolve())
        sites = _read_manifest(source.manifest)
        if sites and mappings is not None:
            _, tiny = _headers(sites, mappings, TARGET_VERSION)
            inputs.add(tiny.resolve())
        if source.literal_percent_sites is not None:
            _read_display_percent_sites(source.literal_percent_sites, sites)
        rows = _snapshot_rows(source.snapshot, sites)
        for row in rows:
            if row['key'] == arc_unrest.ARC_UNREST:
                arc = String(
                    row['key'], row['original'], row['translation'], row['stage']
                )
        groups = {}
        if source.review_groups is not None:
            groups = _read_review_groups(source.review_groups, sites)
            for group, members in groups.items():
                if shares_story(group):
                    story.update(members)
        # 仅明确要求同退的组等待空草稿，其他组仍须检查缺译。
        wait_for_empty = {
            key for name in _WAIT_FOR_EMPTY for key in groups.get(name, [])
        }
        pending.update(
            row['key']
            for row in rows
            if (
                row['stage'] == 0
                and (row['translation'] or row['key'] in wait_for_empty)
            )
            or (
                row['key'] in campaign.UNREST
                and not has_translation(row['translation'], row['stage'])
            )
        )
        plans.append((source, sites, rows, groups))
    if len(outputs) != len(sources) or outputs & inputs:
        raise ValueError('output must be distinct from every input and other output')
    if rules is not None or arc is not None:
        script = rules.get(arc_unrest.SCRIPT_KEY) if rules is not None else None
        if arc_unrest.effective(arc, script, jar_only=rules is None) is None:
            pending.add(arc_unrest.ARC_UNREST)
    if len(sources) > 1 and pending.intersection(story):
        pending.update(story)
    for _, _, _, groups in plans:
        for members in groups.values():
            if pending.intersection(members):
                pending.update(members)
    rendered = [_render_plan(*plan, pending) for plan in plans]
    writes = {key: text for _, changes in rendered for key, text in changes.items()}
    originals = {
        key: site.original for _, sites, _, _ in plans for key, site in sites.items()
    }
    campaign.validate_unrest(originals, writes)
    if len(sources) > 1:
        campaign.validate_prepositions(writes)
    for source, (text, _) in zip(sources, rendered, strict=True):
        _write_output(source.output, text)
    return sum(len(writes) for _, writes in rendered)


def import_snapshot(
    manifest: Path,
    snapshot: Path,
    output: Path,
    *,
    literal_percent_sites: Path | None = None,
    review_groups: Path | None = None,
) -> int:
    """Single-Jar preview. Use import_snapshots for cross-Jar dependencies."""
    return import_snapshots(
        [
            SnapshotFiles(
                manifest, snapshot, output, review_groups, literal_percent_sites
            )
        ]
    )


# 新名词只在生效时检查共享模板，不把所有旧调用方并入同退组。
_PROMPT_DEPENDENCIES = {
    # endResetReqList(true, 0, 400) 与 addResetReq(false) 各自的前后段。
    'crisis-outcome': _keys(_API, 3118, 3119, 3111, 3112),
    # BaseHubMission 阶段说明、放弃确认、委托人，以及同一套模板的动词与名词。
    'hub-task': _keys(
        _API,
        *range(5036, 5040),
        *range(5062, 5078),
        5095,
        5096,
        4317,
        4318,
        4348,
        4360,
        4456,
        4514,
        4978,
    ),
    # createUI 最终赋给 ENABLE 的是 Select。
    'fighter-blueprints': _keys(_OBF, 497, 502, 503, 672, 697),
}
_CRISIS_LABELS = _keys(
    _API,
    3184,
    3187,
    3240,
    3243,
    3273,
    3278,
    3294,
    3297,
    3368,
    3371,
    3402,
    3406,
    3449,
    3452,
)


def related_keys() -> dict[str, tuple[str, ...]]:
    """除整组回退外，译者还需要同时看到拼接、同译和判等所依赖的词条。"""
    groups = {
        **campaign.related_keys(),
        'officer-reactivate': (
            *_HIGHLIGHT_GROUPS['officer-reactivate-info'],
            *_HIGHLIGHT_GROUPS['officer-reactivate-remote'],
        ),
        'character-button': tuple(_CHARACTER_TAB),
        'tabs': _keys(_OBF, *(n for ids in _TAB_CHAINS.values() for n in ids)),
        'weapon-slots': _keys(_OBF, *range(4397, 4407), *_BAY),
        'antialiasing': _keys(_OBF, *_AA_SUFFIX, *_AA_OFF),
    }
    for name, keys in _PROMPT_DEPENDENCIES.items():
        groups[name] = (*_DISPLAY_GROUPS[name], *keys)
    groups['crisis-outcome'] += _CRISIS_LABELS
    for jar, _, _, _, members, _ in _JOINED_FORMATS:
        keys = _keys(jar, *(n for n, _ in members))
        groups[f'format-{keys[0][-6:]}'] = keys
    return groups


def _validate_joined_prompts(writes: dict[str, str]) -> None:
    for name, keys in _PROMPT_DEPENDENCIES.items():
        if _DISPLAY_GROUPS[name][0] in writes:
            for key in keys:
                if not writes.get(key, '').strip():
                    raise ValueError(f'{name} 缺少配套译文 {key}')
    for name in ('abyss-deep-space', 'hauler-deep-space', 'hub-task', 'crisis-outcome'):
        first, second = _DISPLAY_GROUPS[name]
        if first in writes and writes[first] != writes[second]:
            raise ValueError(f'{name} 两处译文必须一致')
    crisis = _DISPLAY_GROUPS['crisis-outcome'][0]
    if crisis in writes:
        for key in _CRISIS_LABELS:
            if key in writes and writes[key] != writes[crisis]:
                raise ValueError(f'crisis-outcome 须与 {key} 一致')
    fighter = _DISPLAY_GROUPS['fighter-blueprints'][0]
    if fighter in writes:
        names = {writes[key].strip() for key in _keys(_OBF, 672, 697, 5230)}
        if len(names) != 3:
            raise ValueError('fighter-blueprints 三种蓝图名称必须可区分')

    first, last = _DISPLAY_GROUPS['storage-gain']
    if first in writes and not (
        writes[first].endswith(' ')
        and writes[last].startswith(' ')
        and not any(c in writes[first] + writes[last] for c in '%％×')
    ):
        raise ValueError('storage-gain 须保留数量前、商品名后的空格')
    sp, xp = _DISPLAY_GROUPS['option-sp-xp']
    if sp in writes and not (
        re.fullmatch(r' [^%％\[\]\d\r\n]+ ', writes[sp])
        and re.fullmatch(r'%[^%％\[\]\d\r\n]+\]', writes[xp])
        and writes[xp][1:-1].strip()
    ):
        raise ValueError('option-sp-xp 须保留两端空格、字面 % 和闭合 ]，数值由游戏提供')


def _validate_display_groups(translations: dict[str, str]) -> None:
    """先由通用联审检查排除半组写入，再核对实际显示的各组。"""
    for name, (body, *highlights) in _HIGHLIGHT_GROUPS.items():
        if body in translations and highlights[-1] in translations:
            # addPara 先格式化再高亮，不能命中占位符本身。测绘的距离排在两个词之前。
            text = _FORMAT.sub('\0', translations[body])
            end = text.find('\0') + 1 if name == 'burst-topology' else 0
            for highlight in highlights:
                mark = translations[highlight]
                start = text.find(mark)
                if start < end or text.find(mark, start + 1) >= 0:
                    raise ValueError(f'{name} 高亮必须在正文中逐字出现一次，且顺序一致')
                end = start + len(mark)

    _validate_joined_prompts(translations)

    local = _HIGHLIGHT_GROUPS['officer-reactivate-info']
    remote = _HIGHLIGHT_GROUPS['officer-reactivate-remote']
    for a, b in zip(local, remote, strict=True):
        if (
            a in translations
            and b in translations
            and translations[a] != translations[b]
        ):
            raise ValueError(f'{a}、{b} 两处复任正文与高亮必须一致')

    deactivate, activate, initial = _DISPLAY_GROUPS['officer-activation-buttons']
    if activate in translations:
        label = translations[activate]
        if (
            label != translations[initial]
            or label.strip() == translations[deactivate].strip()
        ):
            raise ValueError(
                'officer-activation-buttons 两处 Activate 必须一致且区别于 Deactivate'
            )
    compact, full = _DISPLAY_GROUPS['captain-picker-view']
    if (
        compact in translations
        and translations[compact].strip() == translations[full].strip()
    ):
        raise ValueError('captain-picker-view 两种视图必须可区分')


# 平台保留旧记录和评论。交易明细的内部行 ID 以及仅在开发者模式下
# 启用的变体编辑器入口、性格选项都沿用原文，不影响同文的普通菜单。
_PRESERVE_STOCK = {
    f'starfarer_obf.jar#{number:06}': (
        f'shadow/starfarer_obf/class_{owner:06}',
        f'method_{method:06}',
        desc,
        ordinal,
        original,
    )
    for owner, method, desc, entries in (
        (
            215,
            375,
            '(Lshadow/starfarer_obf/class_000108;)V',
            (
                (2169, 217, 'sell:'),
                (2170, 275, 'buy:'),
                (2171, 577, 'buy:'),
                (2172, 818, 'sell:'),
            ),
        ),
        (
            374,
            638,
            '()V',
            (
                (3438, 13, 'Select personality for this ship'),
                (3439, 22, 'Cautious'),
                (3440, 26, 'Steady'),
                (3441, 30, 'Aggressive'),
                (3442, 34, 'Reckless'),
            ),
        ),
        (437, 732, '()V', ((3797, 225, 'Edit Variants'),)),
    )
    for number, ordinal, original in entries
}


def _render_plan(
    source: SnapshotFiles,
    sites: dict[str, _Site],
    rows: list[dict[str, Any]],
    groups: dict[str, list[str]],
    pending: set[str],
) -> tuple[str, dict[str, str]]:
    review_groups = source.review_groups
    approved = {
        row['key']: row['translation']
        for row in rows
        if row['key'] not in pending
        and has_translation(row['translation'], row['stage'])
    }
    translations = {
        key: text for key, text in approved.items() if text != sites[key].original
    }
    _validate_translations(sites, translations)
    _validate_controls(sites, translations)
    if review_groups is not None:
        for name, (_, keys) in _EXACT_LOOKUPS.items():
            if name not in groups and keys.intersection(translations):
                raise ValueError(f'{review_groups}: 缺少判等组 {name}')
        reviewed = campaign.with_confirmed_names(translations, approved)
        for group, members in groups.items():
            if any(key in translations for key in members):
                incomplete = ', '.join(key for key in members if key not in reviewed)
                if incomplete:
                    raise ValueError(
                        f'{review_groups}: 联审组 {group!r} 缺少译文：{incomplete}'
                    )
                if group in _WAIT_FOR_EMPTY:
                    if any(not reviewed[key].strip() for key in members):
                        raise ValueError(f'{review_groups}: {group} 译文不能为空白')
                # 介词不含槽；整句格式化时显式索引从句首起算，不在片段边界复位。
                if group in ('askonia-fuel', 'askonia-stability'):
                    ordered = campaign.GROUPS[group]
                    _validate_format(
                        group,
                        ''.join(sites[k].original for k in ordered),
                        ''.join(translations[k] for k in ordered),
                    )
                if group in _DESIGN_SIZE_GROUPS:
                    colons = [
                        translations[k] for k in members if sites[k].original == ': '
                    ]
                    if len(colons) != 2 or colons[0] != colons[1]:
                        raise ValueError(
                            f'{review_groups}: {group} 长短两行的冒号必须一致'
                        )
                if group in _EXACT_LOOKUPS:
                    values = {translations[key] for key in members}
                    if len(values) != 1 or not next(iter(values)).strip():
                        raise ValueError(f'{review_groups}: {group} 译文必须一致且非空')
        _validate_display_groups(translations)
        campaign.validate_display(
            reviewed, {key: site.original for key, site in sites.items()}, approved
        )
    for key in _PRESERVE_STOCK.keys() & sites.keys():
        site = sites[key]
        if (
            site.owner,
            site.method,
            site.descriptor,
            site.ordinal,
            site.original,
        ) != _PRESERVE_STOCK[key]:
            raise ValueError(f'{key} 保留原文的位置或原文不匹配')
        translations.pop(key, None)
    writes = ''.join(
        site.render_write(translations[key])
        for key, site in sites.items()
        if key in translations
    )
    return writes, translations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    export = commands.add_parser('export', help='export a ParaTranz JSON snapshot')
    export.add_argument('manifest', type=Path)
    export.add_argument('output', type=Path)
    export.add_argument('--game-version', required=True)
    export.add_argument('--include-drafts', action='store_true')
    export.add_argument('--mappings', type=Path, help='版本目录的上级映射根目录')
    load = commands.add_parser('import', help='validate a snapshot and emit writes TSV')
    load.add_argument('manifest', type=Path)
    load.add_argument('snapshot', type=Path)
    load.add_argument('output', type=Path)
    load.add_argument('--literal-percent-sites', type=Path)
    load.add_argument(
        '--review-groups', type=Path, help='optional same-Jar review groups TSV'
    )
    args = parser.parse_args(argv)
    try:
        if args.command == 'export':
            count = export_snapshot(
                args.manifest,
                args.output,
                reference_version=args.game_version,
                include_drafts=args.include_drafts,
                mappings=args.mappings
                or Path(__file__).resolve().parents[2] / 'data/mappings/jar/tiny',
            )
        else:
            count = import_snapshot(
                args.manifest,
                args.snapshot,
                args.output,
                literal_percent_sites=args.literal_percent_sites,
                review_groups=args.review_groups,
            )
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')
    print(f'{"导出" if args.command == "export" else "导入"}：{count} 条')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

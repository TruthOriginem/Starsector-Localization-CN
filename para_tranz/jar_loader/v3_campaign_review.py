"""战役提示的读取顺序与显示约束。键按调用位置排列，独立于组表与快照行序。"""

import re

from para_tranz.arc_unrest import ARC_UNREST, ENGLISH


def _api(*numbers: int) -> tuple[str, ...]:
    return tuple(f'starfarer.api.jar#{n:06}' for n in numbers)


# 每对依次为正文、静态高亮。Rao 的第二段沿用已有正文。
# 人名允许确认保留原文。两处多撇号的 Hyder 必须纠正，另列在下表。
_NAME_HIGHLIGHTS = {
    'askonia-achilles-fleet': _api(7617, 7618),
    'askonia-caden-fleet': _api(7625, 7626),
    'askonia-hector-fleet': _api(7627, 7628),
    'askonia-hyder-fleet': _api(7630, 7631),
    'askonia-aca-iscare': _api(7645, 7646),
    'askonia-aca-arroyo': _api(7648, 7649),
    'askonia-arc-kato': _api(7654, 7655),
    'askonia-arc-arroyo': _api(7657, 7658),
    'askonia-vsdc-standfast': _api(7665, 7666),
    'askonia-vsdc-arroyo': _api(7668, 7669),
    'askonia-rao-rumors': _api(7678, 7679),
    'askonia-rao-horus': _api(7680, 7681),
    'askonia-rao-campaign': _api(7683, 7677),
    'askonia-arroyo-backing': _api(7698, 7695),
    'askonia-caden-command': _api(7705, 7706),
    'askonia-caden-hyder': _api(7707, 7708),
    'askonia-caden-support': _api(7709, 7704),
    'askonia-kato-hannan': _api(7713, 7714),
    'askonia-kato-support': _api(7715, 7712),
    'askonia-kato-horus-a': _api(7716, 7717),
    'askonia-kato-horus-b': _api(7718, 7719),
    'askonia-inesis-achilles': _api(7728, 7729),
    'askonia-inesis-support': _api(7730, 7727),
    'askonia-inesis-hector': _api(7731, 7732),
    'askonia-inesis-macario': _api(7733, 7734),
    'askonia-macario-support': _api(7747, 7746),
    'askonia-macario-inesis': _api(7748, 7749),
    'askonia-colony-achilles': _api(7755, 7756),
    'askonia-volturn-arroyo': _api(7773, 7774),
    'askonia-rao-rebels': _api(7478, 7682),
}
HIGHLIGHTS = {
    **_NAME_HIGHLIGHTS,
    'askonia-aca-uprising': _api(7647, 7644),
    'askonia-aca-friction': _api(7650, 7651),
    'askonia-arc-uprising': _api(7656, 7653),
    'askonia-arc-youth': _api(7659, 7660),
    'askonia-arc-friction': _api(7661, 7662),
    'askonia-vsdc-uprising': _api(7667, 7664),
    'askonia-vsdc-general': _api(7670, 7671),
    'askonia-rao-ragnar-a': _api(7673, 7674),
    'askonia-rao-ragnar-b': _api(7675, 7676),
    'askonia-arroyo-hector': _api(7696, 7697),
    'askonia-arroyo-achilles': _api(7699, 7700),
    'askonia-arroyo-front': _api(7701, 7702),
    'askonia-hyder-defection': _api(7722, 7723),
    'askonia-hyder-arrest': _api(7724, 7721),
    'askonia-inesis-network': _api(7735, 7736),
    'askonia-charterists-hinder': _api(7740, 7741),
    'askonia-charterists-support': _api(7742, 7739),
    'askonia-charterists-youth': _api(7743, 7744),
    'askonia-macario-friction': _api(7750, 7751),
    'askonia-colony-small': _api(7753, 7754),
    'askonia-colony-significant': _api(7757, 7758),
    'askonia-colony-meaningful': _api(7759, 7760),
    'askonia-colony-appreciable': _api(7761, 7762),
    'askonia-tri-tachyon': _api(7764, 7765),
    'askonia-tri-tachyon-unknown': _api(7767, 7768),
    'askonia-volturn-distinction': _api(7775, 7772),
    'askonia-volturn-officer': _api(7776, 7777),
    'parts-smod': _api(7562, 7563),
    'force-small': _api(8097, 8091),
    'force-medium': _api(8092, 8093),
    'force-large': _api(8094, 8095),
}
GROUPS = {
    **HIGHLIGHTS,
    'askonia-fuel': _api(7634, 7632, 7633),
    'askonia-stability': _api(7642, 7640, 7641),
    'askonia-pledge': _api(7779, 7780),
    'askonia-escape': _api(7781, 7782),
    'askonia-command': _api(7638, 7636, 7637),
    'askonia-dissolution': _api(7794, 7795, 7796, 7797),
    'parts-resale': _api(7558, 7559, 7560, 7561),
    'loss-report': _api(7571, 7569, 7570, 7572, 7573),
    'jump-high': _api(7588, 7589),
    'way-beta': _api(7591, 7592, 7593, 7594, 7595, 7596),
    'way-gamma': _api(7597, 7598, 7599, 7600),
    'historian-retire': _api(7610, 7611, 7612, 7613, 7614, 7615, 7616),
    'eta-prep': _api(7863, 7864),
    'eta-travel': _api(7854, 7855),
    'eta-wait': _api(7857, 7858),
    'support-detail': _api(
        7868, 7870, 7872, 7873, 7874, 7875, 7876, 7877, 7866, 7869, 7871, 7867
    ),
    'order-days': _api(8074, 8075),
}

_HYDER = _api(7721, 7723)
_SIZE = dict(
    zip(
        ('force-small', 'force-medium', 'force-large'),
        _api(8080, 8078, 8079),
        strict=True,
    )
)

# 同译关系不传播等待状态，只有实际就绪的项互相比较。
_SAME = (
    _api(7592, 7595),
    _api(7593, 7596),
    _api(7599, 7600),
    _api(8074, 8075),
    _api(7769, 7771),
    _api(7620, 7622, 8070, 8071),
    _api(7786, 7787),
    _api(7791, 7792, 7793),
    _api(7963, 7965),
    _api(7968, 7970),
    _api(7802, 7805, 7808, 7811, 7813),
    _api(7803, 7806, 7809, 7812, 7815),
    _api(7804, 7807, 7810, 7814),
)
_DISTINCT = (
    tuple(_SIZE.values()),
    _api(7961, 7962),
    _api(8081, 8082),
)
_DYNAMIC = set(
    _api(
        7635,
        7639,
        7643,
        7785,
        7799,
        7801,
        7833,
        7688,
        7689,
        7690,
        7691,
        7692,
        7763,
        7784,
        7825,
        7826,
        7960,
        7862,
    )
) | {key for members in _DISTINCT for key in members}
_MARKET = set(
    _api(
        7852,
        7894,
        7896,
        7898,
        7900,
        7903,
        7905,
        7907,
        7908,
        7914,
        7916,
        7920,
        7945,
        7947,
        7949,
        7950,
        7955,
        7958,
        7994,
        7996,
        7998,
        8000,
        8002,
        8004,
        8007,
        8008,
        8010,
        8012,
        8017,
        8029,
    )
)
# 七处自带介词；其余市场前缀、事件和支援舰队的集结提示依赖空介词。
_ON_OR_AT = (_MARKET - set(_api(7905, 7907, 7908, 7914, 7916, 7920, 7950))) | set(
    _api(7634, 7635, 7638, 7639, 7642, 7643, 7862, 7873)
)


def with_confirmed_names(
    writes: dict[str, str], approved: dict[str, str]
) -> dict[str, str]:
    """不生成 Java 禁止的同文写入，也不把未译、空稿当作已确认的人名。"""
    return writes | {
        mark: approved[mark]
        for body, mark in _NAME_HIGHLIGHTS.values()
        if body in writes and mark in approved
    }


_PREPOSITIONS = ('starfarer_obf.jar#000835', 'starfarer_obf.jar#000836')
_MARKET_ENDINGS = _api(5048, 5049, 5050, 5051, 5057, 5058, 5059, 5060, 5061)


def validate_prepositions(writes: dict[str, str]) -> None:
    """双包导入时单向检查，不把旧键或各个市场前缀并入同退组。"""
    if _ON_OR_AT.intersection(writes):
        for key in _PREPOSITIONS:
            if writes.get(key) != '':
                raise ValueError(f'市场介词 {key} 必须写入空串')


def _validate_market(writes: dict[str, str]) -> None:
    selected = _MARKET.intersection(writes)
    if not selected:
        return
    for key in selected:
        if not re.search(r'[^\s{}]', writes[key]):
            raise ValueError(f'{key}: 市场前缀须有正文')
    # BaseHubMission 的隐藏基地、殖民地各有星系内与超空间两条路径。
    for key in _MARKET_ENDINGS:
        if not writes.get(key, '').strip():
            raise ValueError(f'市场模板缺少后段 {key}')


def _once(name: str, text: str, mark: str) -> None:
    first = text.find(mark)
    if first < 0 or text.find(mark, first + 1) >= 0:
        raise ValueError(f'{name} 高亮 {mark!r} 必须在正文中逐字出现一次')


def validate_display(
    values: dict[str, str], originals: dict[str, str], approved: dict[str, str]
) -> None:
    """整组就绪后检查正文、动态替换与固定高亮，不检查已回退的草稿。"""
    _validate_market(values)
    for key in _DYNAMIC:
        if key in values and not values[key].strip():
            raise ValueError(f'{key}: 动态显示片段不能为空白')
    for members in _SAME:
        if len({approved[k] for k in members if k in approved}) > 1:
            raise ValueError(f'{members} 译文必须一致')
    for members in _DISTINCT:
        labels = [
            values.get(k, originals[k]).strip() for k in members if k in originals
        ]
        if len(labels) != len(set(labels)):
            raise ValueError(f'{members} 标题或标签必须可区分')

    for name, (body, mark) in HIGHLIGHTS.items():
        if body not in values or mark not in originals:
            continue
        if mark in _HYDER and (
            values[mark] != 'Oxana Hyder' or "Oxana Hyder'" in values[body]
        ):
            raise ValueError(f'{name} 高亮应为 Oxana Hyder，不带尾撇号')
        text = values[body]
        if name in _SIZE:
            key = _SIZE[name]
            size = values.get(key, originals.get(key, ''))
            if not size:
                raise ValueError(f'{name} 缺少舰队规模 {key}')
            # 固定片段不能借动态规模名称凑出匹配。
            text = text.replace('%1$s', '%s')
            _once(name, text.replace('%s', '\0'), values[mark])
            text = text.replace('%s', size)
            _once(name, text, size)
        _once(name, text, values[mark])

    first, last, mark = GROUPS['askonia-command']
    if first in values:
        _once('askonia-command', values[first] + values[last], values[mark])
    *bodies, mark = GROUPS['askonia-dissolution']
    if mark in values:
        for body in bodies:
            _once('askonia-dissolution', values[body], values[mark])
    body, mark = GROUPS['jump-high']
    if body in values and values[mark] in values[body]:
        raise ValueError('jump-high 第二槽高亮不能在正文中重复')


# 带槽的提示只传普通字符串。额外的 %、大小写转换或填充会破坏高亮。
_FORMATTED = {k for members in GROUPS.values() for k in members} | _MARKET | _DYNAMIC


def validate_fragment(key: str, original: str, translation: str) -> None:
    if key not in _FORMATTED:
        return
    if '%' in re.sub(r'%(?:[1-9][0-9]*\$)?s', '', translation) or '％' in translation:
        raise ValueError(f'{key}: 不支持额外百分号或格式修饰')
    if (
        re.findall(r'\n+', original) != re.findall(r'\n+', translation)
        or original.startswith('\n') != translation.startswith('\n')
        or original.endswith('\n') != translation.endswith('\n')
    ):
        raise ValueError(f'{key}: 需保留原有换行')


# RecentUnrest.add 和 counter 共用按字符串判等的 TimeoutTracker。
_STABILIZED = 'starfarer_obf.jar#001679'
UNREST = _api(*range(8113, 8138), 8193)
# SDR_CMD、MarketCMD 的规则参数及未映射常量，RC10 两张规则表仍用英文。
_RULE_REASONS = {
    'ACA insurgent activity',
    'Strikes and protests due to vigilante anti-Luddic violence',
    'Ongoing protests and strikes due to vigilante raid on Luddic settlements',
    'Ongoing strikes and protests in response to vigilante raid on Luddic settlements',
}
_FIXED_REASONS = _api(3788, 5214, 5553, 5581, 5582, 5601)
# 破坏、视察、轰炸、劫掠前的派系名可以变化，保守避让整个后缀。
_REASON_SUFFIXES = _api(2907, 3809, 5554, 5583, 5584, 5586, 5587, 5602)


def related_keys() -> dict[str, tuple[str, ...]]:
    """仅扩展译者的查看范围，单向依赖及同译检查不传播等待状态。"""
    return {
        'market-location': (
            *sorted(_MARKET | _ON_OR_AT),
            *_PREPOSITIONS,
            *_MARKET_ENDINGS,
        ),
        'force-size': (*_SIZE.values(), *(k for name in _SIZE for k in GROUPS[name])),
        'recent-unrest': (
            *UNREST,
            ARC_UNREST,
            *_FIXED_REASONS,
            *_REASON_SUFFIXES,
            _STABILIZED,
        ),
        **{
            f'campaign-{keys[0][-6:]}': keys
            for keys in (*_SAME, *_DISTINCT)
            if keys != tuple(_SIZE.values())
        },
    }


def validate_unrest(originals: dict[str, str], writes: dict[str, str]) -> None:
    """在两包都选定生效值后检查，单包预览的殖民地稳定操作按英文处理。"""
    keys = tuple(key for key in UNREST if key in originals)
    if keys and keys != UNREST:
        raise ValueError('recent-unrest 缺少计时键')
    if not writes.keys().isdisjoint(UNREST) and not all(
        key in writes for key in UNREST
    ):
        raise ValueError('recent-unrest 不能只写入部分计时键')
    effective = originals | writes
    reserved = _RULE_REASONS | {effective[k] for k in _FIXED_REASONS if k in effective}
    if ARC_UNREST in originals:
        keys += (ARC_UNREST,)
    else:
        reserved.add(ENGLISH)
    reserved.add(effective.get(_STABILIZED, 'Colony stabilized'))
    suffixes = tuple(effective[k] for k in _REASON_SUFFIXES if k in effective)
    by_source: dict[str, str] = {}
    by_reason: dict[str, str] = {}
    for key in keys:
        source, reason = originals[key], effective[key]
        if not reason.strip() or reason in reserved or reason.endswith(suffixes):
            raise ValueError(
                f'recent-unrest {key} 计时键为空或与外部原因冲突：{reason!r}'
            )
        if by_source.setdefault(source, reason) != reason:
            raise ValueError(f'recent-unrest {key} 同一原因须同译：{source!r}')
        if by_reason.setdefault(reason, source) != source:
            raise ValueError(f'recent-unrest {key} 不同原因计时键碰撞：{reason!r}')

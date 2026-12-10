"""Replay three RC8 Kanta audience bodies on their exact RC9 scene successors."""

import csv
import json
import zipfile
from pathlib import Path
from typing import TypedDict

from .rule_body_academy import (
    FALLBACKS,
    FIELDS,
    LOAN,
    full_bucket,
    predicates,
    read_witness,
)
from .rule_body_display_overlay_rc9 import run_cli, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, scan_bindings
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    BORNANEW_OPTION_GATE,
    check_options,
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from .rule_options_first_batch import RULES, Approval, read_rules_file

MANIFEST = Path(__file__).with_suffix('.tsv')
ROUTES = Path(__file__).with_name('rule_body_kanta_audience_routes_rc9.json')
PICK = 'DialogOptionSelected'
LEGACY, AUDIENCE = 'KDKantaRouteTo', 'KDaudienceIntro'
HUB, INTERCEPT = 'kdKantaAudienceHubOpts', 'FireAllIntercept'
ROOTS = ['kdKantaFirstIntro5', 'kdLandingRevisit3']
OPTIONS = {
    'kd_kantaIntro5',
    'kd_kantaRevisit3',
    'gaATG_kantaMeeting2',
    'kpAudience1',
    'kp_stoleZal2',
    'kp_audienceBluffs2',
}
WATCH = OPTIONS | {LEGACY, AUDIENCE, HUB, 'kpLeave2'}
OLD_GUARDS = {
    LEGACY,
    AUDIENCE,
    'kd_kantaIntro5',
    'kd_kantaRevisit3',
    'gaATG_kantaMeeting2',
    'kpAudience1',
    'kpLeave2',
}
RELOCATED = {
    'kdKantaFirstIntroRouteToGAATG': ('kdKantaAudienceInGAATG', 1),
    'kpAudienceHasProtection': ('kdKantaAudienceInProt', 2),
    'kpAudienceHadProtection': ('kdKantaAudienceInProtLost', 2),
}


class Route(TypedDict):
    buckets: dict[str, list[str]]
    scopes: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


class Witness(TypedDict):
    rc8: Route
    rc9: Route


def key(rid: str, field: str = 'text') -> str:
    return f'rules.csv#{rid}${field}'


def mapped() -> dict[str, str]:
    return {key(src): key(dest) for src, (dest, _) in RELOCATED.items()}


def read_table(path: Path) -> Rows:
    return rule_rows(read_rules_file(path))


def approvals(
    stock: Rows, old: Rows, donor: Rows, manifest: Path = MANIFEST
) -> list[Approval]:
    result = []
    expected = []
    for src, (dest, separators) in RELOCATED.items():
        require(
            src not in stock
            and src in old
            and src in donor
            and dest in stock
            and dest not in old
            and dest not in donor,
            f'{src}：旧键或新目标身份漂移',
        )
        before, previous, target = old[src], donor[src], stock[dest]
        require(
            all(before[f] == previous[f] for f in FIELDS[:-1])
            and check_options(before['options'], previous['options']) is None,
            f'{src}：旧译供体不在原版路由',
        )
        en, zh = target['text'], previous['text']
        require(
            en == before['text']
            and en != zh
            and check_rule_text(en, zh) is None
            and all(
                len(rule_text_alternatives(s)) == 1 and s.count('\n\n') == separators
                for s in (en, zh)
            ),
            f'{dest}：双版正文、占位符、段落或变体漂移',
        )
        expected.append((key(src), key(dest), en, zh))
        result.append(Approval(key(dest), dest, en, zh))
    with manifest.open(encoding='utf-8', newline='') as f:
        reader = csv.reader(f, delimiter='\t', strict=True)
        require(
            next(reader, [])
            == ['old_key', 'new_key', 'rc9_original_json', 'rc8_translation_json'],
            '坎塔正文清单表头漂移',
        )
        actual = [
            (src, dest, json.loads(en), json.loads(zh)) for src, dest, en, zh in reader
        ]
    require(actual == expected, '坎塔三条迁位审批漂移')
    return result


def route(rows: Rows, *, rc8: bool, index: dict[str, list[str]] | None = None) -> Route:
    if rc8:
        gates = OPTIONS & OLD_GUARDS
        scopes: dict[str, list[str]] = {gate: [] for gate in sorted(gates)}
        for rid, row in rows.items():
            if row['trigger'] == PICK:
                for guard in predicates(row):
                    match = BORNANEW_OPTION_GATE.fullmatch(guard)
                    if match is not None and match[1] in scopes:
                        scopes[match[1]].append(rid)
        watched, triggers, additional = OLD_GUARDS, (LEGACY,), set()
    else:
        assert index is not None
        scopes = {gate: index.get(gate, []) for gate in sorted(OPTIONS)}
        watched, triggers, additional = (
            WATCH,
            (AUDIENCE, HUB, INTERCEPT),
            FALLBACKS | {LOAN},
        )
    buckets = {
        trigger: [rid for rid, row in rows.items() if row['trigger'] == trigger]
        for trigger in triggers
    }
    pubs, refs = scan_bindings(rows, watched)
    ids = additional | {
        rid
        for group in (buckets, scopes, pubs, refs)
        for bucket in group.values()
        for rid in bucket
    }
    return dict(
        buckets=buckets,
        scopes=scopes,
        publishers=pubs,
        refs=refs,
        fields={rid: [rows[rid][f] for f in FIELDS] for rid in sorted(ids)},
    )


def check_legacy(old: Rows, frozen: Route) -> None:
    legacy = route(old, rc8=True)
    require(legacy == frozen, 'RC8 完整坎塔路由见证漂移')
    require(
        legacy['refs'][LEGACY] == ROOTS
        and legacy['refs']['kpAudience1'] == ['kdKantaFirstIntroRouteToKP']
        and set(legacy['scopes']['kpAudience1'])
        == {'kpAudience1', 'kpAudienceHasProtection', 'kpAudienceHadProtection'},
        'RC8 首次/重访入口或旧选项桶不闭合',
    )


def check_routes(
    stock: Rows, base: Rows, old: Rows, w: Witness, ledger: set[str]
) -> None:
    i = full_bucket(stock, base, read_witness())
    check_legacy(old, w['rc8'])
    rc9 = route(stock, rc8=False, index=i)
    require(rc9 == w['rc9'], 'RC9 完整坎塔路由见证漂移')
    require(
        rc9['refs'][AUDIENCE] == ROOTS
        and not rc9['refs'][LEGACY]
        and not rc9['scopes']['kpAudience1']
        and list(map(len, rc9['buckets'].values())) == [8, 8, 1]
        and all(len(rc9['scopes'][gate]) == 1 for gate in OPTIONS - {'kpAudience1'}),
        '坎塔的首次/重访入口、旧选项桶或新后继不闭合',
    )
    b = route(base, rc8=False, index=i)
    require(
        all(rc9[k] == b[k] for k in ('buckets', 'scopes', 'publishers', 'refs')),
        '合并层完整坎塔桶、入口或后继漂移',
    )
    check_fields(stock, base, set(rc9['fields']), ledger)


def check_fields(stock: Rows, base: Rows, ids: set[str], ledger: set[str]) -> None:
    for rid in ids:
        a, b = stock[rid], base[rid]
        require(
            all(a[f] == b[f] for f in FIELDS[:-1]),
            f'{rid}：合并层条件、优先级或脚本漂移',
        )
        require(
            a['options'] == b['options']
            or (
                key(rid, 'options') in ledger
                and check_options(a['options'], b['options']) is None
            ),
            f'{rid}：选项控制字段漂移',
        )
        require(
            a['text'] == b['text'] or key(rid) in ledger, f'{rid}：合并层正文变化无回执'
        )


def check_native_refs(core: Path) -> None:
    watch = WATCH | RELOCATED.keys() | {dest for dest, _ in RELOCATED.values()}
    markers = {
        b'\x01' + len(rid).to_bytes(2, 'big') + rid.encode('ascii'): rid
        for rid in watch
    }
    for jar in ('starfarer.api.jar', 'starfarer_obf.jar'):
        with zipfile.ZipFile(core / jar) as archive:
            for entry in archive.namelist():
                if entry.endswith('.class'):
                    content = archive.read(entry)
                    for marker, rid in markers.items():
                        require(
                            marker not in content, f'{jar}:{entry} 新增直接引用 {rid}'
                        )


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    witness: Witness = json.loads(ROUTES.read_text(encoding='utf-8'))
    old = read_table(ROOT / 'game data' / RULES)
    donor = read_table(ROOT / 'localization' / RULES)
    original = read_table(stock)
    a = approvals(original, old, donor)

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        en, current = map(rule_rows, (raw_stock, raw_base))
        require(
            en == original and not (mapped().keys() & keys), '原版漂移或旧键已有回执'
        )
        check_routes(en, current, old, witness, keys)
        check_native_refs(stock.resolve().parents[2])
        require(
            all(current[e.rule_id]['text'] == e.source for e in a),
            '坎塔目标正文已不是原文',
        )
        native = dict(
            buckets={PICK: [rid for rid, row in en.items() if row['trigger'] == PICK]}
            | witness['rc9']['buckets'],
            texts={
                e.rule_id: {
                    lang: rule_text_alternatives(text)[0]
                    for lang, text in [('en', e.source), ('zh', e.translation)]
                }
                for e in a
            },
        )
        return {'native.json': native, 'relocated.json': mapped()}

    return write_layer(baseline, stock, output, a, guard)


if __name__ == '__main__':
    run_cli(__doc__, replay)

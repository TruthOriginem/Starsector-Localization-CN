"""Relocate the RC8 Umbra extraction menu and story log to RC9."""

import argparse
import csv
import json
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from typing import cast

from ..utils.mapping import CsvMapItem
from .migrate_data_batch import csv_sites, normalize, splice
from .rule_body_display_overlay_rc9 import (
    verify_display_dispatch,
    verify_readback,
    write_json,
)
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, read_ledger
from .rule_body_greetings_rc9 import require
from .rule_data_guards import check_display_markup, check_options
from .rule_options_first_batch import RULES, read_rules_file, rule_csv_token, rule_rows

WITNESS = Path(__file__).with_suffix('.json')
PRIMARY = 'sdtuUmbraAdmin'
ALIASES = ('sdtuUmbraQM', 'sdtuUmbraComm', 'sdtuUmbraPM')
POSTS = ('administrator', 'supplyOfficer', 'baseCommander', 'portmaster')
PUBS = ('sdtuUmbraVIPoptA', 'sdtuUmbraVIPoptB')
OPTION_IDS = ('sdtu_umbraAskAgent', 'sdtu_umbraTrickVIP')
WARN = 'SDTUUmbraVIPwarnCheck'
TARGETS = {
    'options': tuple((rule, 'options') for rule in PUBS),
    'script': ((PUBS[1], 'script'),),
}
STORY = re.compile(r'(SetStoryOption sdtu_umbraTrickVIP general ")([^"\n]+)(")')


def key(rule: str, field: str) -> str:
    return f'rules.csv#{rule}${field}'


def patch_rules(stock: str, baseline: str, old_raw: str, donor_raw: str) -> str:
    witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    upstream, current, old, donor = map(
        rule_rows, (stock, baseline, old_raw, donor_raw)
    )
    require(list(upstream) == list(current), 'RC9 规则 ID、顺序或数量漂移')
    old_frozen = cast('Rows', witness['rc8_rows'])
    routes = cast('Rows', witness['rc9_rows'])
    roles = (PRIMARY, *ALIASES)
    require(
        set(old_frozen) == set(roles)
        and not upstream.keys() & old_frozen.keys()
        and all(old.get(r) == row for r, row in old_frozen.items()),
        'RC8 岗位规则见证漂移，或旧 ID 仍被 RC9 加载',
    )
    observed = set(PUBS) | {
        rid
        for rid, row in upstream.items()
        if row['trigger'] == WARN
        or (
            row['trigger'] == 'DialogOptionSelected'
            and any(
                f'$option == {oid}' in row['conditions'].splitlines()
                for oid in OPTION_IDS
            )
        )
    }
    require(
        observed == routes.keys()
        and all(
            upstream[rid] == frozen
            and all(
                current[rid][f] == frozen[f] for f in ('id', 'trigger', 'conditions')
            )
            for rid, frozen in routes.items()
        )
        and all(current[rid] == upstream[rid] for rid in PUBS),
        'RC9 路由或目标发布者见证漂移',
    )
    sources = []
    for rule, post in zip(roles, POSTS, strict=True):
        for field, targets in TARGETS.items():
            en, zh = old[rule][field], donor[rule][field]
            require(
                (en, zh) == (old[PRIMARY][field], donor[PRIMARY][field]),
                f'{rule}${field}：旧岗位英译或中译不等值',
            )
            sources.append(
                {
                    'key': key(rule, field),
                    'post': post,
                    'targets': [key(*site) for site in targets],
                    'source': en,
                    'translation': zh,
                }
            )
    require(sources == witness['sources'], '旧译或目标登记与见证不符')
    originals = old[PRIMARY]['options'].splitlines()
    translated = donor[PRIMARY]['options'].splitlines()
    require(len(originals) == len(translated) == len(PUBS), '预期两条旧选项')
    displays = {}
    moves = []
    for rid, oid, en, zh in zip(PUBS, OPTION_IDS, originals, translated, strict=True):
        require(
            en.startswith(oid + ':')
            and upstream[rid]['options'] == en
            and not check_options(en, zh)
            and [r for r, row in upstream.items() if en in row['options'].splitlines()]
            == [rid],
            f'{rid}：选项 ID、显示格式或唯一发布者漂移',
        )
        displays[oid] = {'english': en.split(':', 1)[1], 'chinese': zh.split(':', 1)[1]}
        moves.append({'rule': rid, 'field': 'options', 'upstream': en, 'candidate': zh})
    old_script = old[PRIMARY]['script']
    upstream_script = upstream[PUBS[1]]['script']
    zh_story = STORY.fullmatch(donor[PRIMARY]['script'])
    en_story = STORY.fullmatch(upstream_script.split('\n', 1)[0])
    if (
        en_story is None
        or zh_story is None
        or old_script != upstream_script
        or upstream_script[en_story.end() :] != '\nFireBest ' + WARN
        or upstream[PUBS[0]]['script']
        or check_display_markup(en_story[2], zh_story[2])
    ):
        raise ValueError('故事日志参数或 RC9 警告命令漂移')
    displays['storyLog'] = {'english': en_story[2], 'chinese': zh_story[2]}
    moves.append(
        {
            'rule': PUBS[1],
            'field': 'script',
            'upstream': upstream_script,
            'candidate': upstream_script[: en_story.start(2)]
            + zh_story[2]
            + upstream_script[en_story.end(2) :],
        }
    )
    require(
        moves == witness['moves'] and displays == witness['displays'],
        'RC9 显示见证漂移',
    )
    sites = csv_sites(
        baseline, RULES, CsvMapItem('csv', RULES, 'id', ['options', 'script'])
    )
    edits = []
    for move in moves:
        site = sites[key(move['rule'], move['field'])]
        require(normalize(site.value) == move['upstream'], f'{site}: 物理字段漂移')
        edits.append(
            (
                site,
                rule_csv_token(
                    baseline[site.start : site.end], site.value, move['candidate']
                ),
            )
        )
    patched = splice(baseline, edits)
    expected = dict(current)
    for move in moves:
        rid = move['rule']
        expected[rid] = expected[rid] | {move['field']: move['candidate']}
    actual = rule_rows(patched)
    require(
        list(expected) == list(actual) and expected == actual,
        '隔离层出现非批准字段变化',
    )
    return patched


def replay(baseline: Path, stock: Path, jars: Path, out: Path) -> tuple[int, int]:
    from .audit_rc9_data_dispositions import verify_rule_receipts

    baseline, stock, jars, out = (p.resolve() for p in (baseline, stock, jars, out))
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    require(
        out != temp
        and out.is_relative_to(temp)
        and out.parent.is_dir()
        and not out.exists()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, jars)),
        '输出须为仓库和输入之外的全新 TEMP 目录，父目录须存在',
    )
    tree = baseline / 'overlay'
    files = files_in(tree)
    new_sites = [site for targets in TARGETS.values() for site in targets]
    prior = read_ledger(
        baseline,
        files,
        {key(r, f) for r, f in new_sites}
        | {key(r, f) for r in (PRIMARY, *ALIASES) for f in TARGETS},
    )
    source, current = read_rules_file(stock), read_rules_file(tree / RULES)
    indexed = {(k, p, r) for k, p, r, _ in prior}
    verify_rule_receipts(rule_rows(source), rule_rows(current), indexed)
    patched = patch_rules(
        source,
        current,
        read_rules_file(ROOT / 'original' / RULES),
        read_rules_file(ROOT / 'localization' / RULES),
    )
    added = [['csv', RULES, key(*site), 'verified_write'] for site in new_sites]
    verify_rule_receipts(
        rule_rows(source),
        rule_rows(patched),
        indexed | {(k, p, r) for k, p, r, _ in added},
    )
    with TemporaryDirectory(prefix='sdtu-umbra-stage-', dir=out.parent) as tmp:
        stage = Path(tmp) / 'layer'
        overlay = stage / 'overlay'
        shutil.copytree(tree, overlay)
        (overlay / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
        after = files_in(overlay)
        require(
            files.keys() == after.keys()
            and {k for k in files if files[k].read_bytes() != after[k].read_bytes()}
            == {RULES},
            '完整隔离层只允许 rules.csv 变化',
        )
        fields = stage / 'approved-fields.tsv'
        fields.write_text(
            ''.join(f'{r}\t{f}\n' for r, f in new_sites), encoding='utf-8', newline='\n'
        )
        for name, log in (
            (
                'native-readback',
                verify_readback(core, tree / RULES, overlay / RULES, fields, jars),
            ),
            (
                'native-dispatch',
                verify_display_dispatch(
                    core,
                    tree / RULES,
                    overlay / RULES,
                    jars,
                    WITNESS,
                    'VerifySdtuUmbra',
                ),
            ),
        ):
            (stage / f'{name}.log').write_text(log, encoding='utf-8', newline='\n')
        write_json(stage / 'result.json', added)
        write_json(stage / 'verified-mapped.json', [*prior, *added])
        stage.rename(out)
    return len(prior), len(added)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        before, count = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        ValueError,
        IndexError,
        KeyError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f'PASS {before} + {count} = {before + count}; Umbra menu and story log')


if __name__ == '__main__':
    main()

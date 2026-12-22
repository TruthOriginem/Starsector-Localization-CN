"""Portable RC9 Standfast migration, retirement guard, and native dispatch verifier."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    STANDFAST_RELOCATED,
    STANDFAST_RETIRED_FIELDS,
    STANDFAST_RETIRED_RULES,
    STANDFAST_VSDC_RULES,
    rule_key,
    verify_rule_receipts,
    verify_standfast_retirement,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base, require
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import (
    HERE as SHARED_HERE,
)
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import (
    verify_readback,
)
from para_tranz.temporary_scripts.rule_body_firebest50 import files_in
from para_tranz.temporary_scripts.rule_bornanew_buyer_rc9 import JARS
from para_tranz.temporary_scripts.rule_data_guards import (
    check_options,
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

REPO = Path(__file__).resolve().parents[2]
LOCAL_HERE = Path(__file__).resolve().parent
DISPATCH_PROBE = LOCAL_HERE / 'VerifyStandfastDispatch.java'

EXPECTED_PENDING_KEYS = {
    rule_key('greetingStandfastDefault', 'text'): 'changed_source',
    rule_key('greetingStandfastDiktat', 'text'): 'missing_key',
    rule_key('greetingStandfastDiktat', 'options'): 'missing_key',
    **{rule_key(rid, field): 'missing_key' for rid, field in STANDFAST_RETIRED_FIELDS},
}


def verify_standfast_guard(
    rc8_orig: Mapping[str, Mapping[str, str]],
    rc8_loc: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    layer: Mapping[str, Mapping[str, str]],
    core_dir: Path,
    rc8_core_dir: Path | None = None,
) -> dict[str, object]:
    """Validate Standfast retirements, 45 VSDC rules, relocations, and shared exits."""
    require(
        (core_dir / 'starfarer.api.jar').is_file(),
        f'缺少 RC9 starfarer.api.jar: {core_dir}',
    )
    verify_standfast_retirement(stock, layer, core_dir=core_dir)
    if rc8_core_dir is not None and (rc8_core_dir / 'starfarer.api.jar').is_file():
        import zipfile

        with zipfile.ZipFile(rc8_core_dir / 'starfarer.api.jar', 'r') as zf:
            rc8_mc = zf.read(
                'com/fs/starfarer/api/impl/campaign/rulecmd/salvage/MarketCMD.class'
            )
            require(
                b'assistVolturnInsurgents' in rc8_mc,
                'RC8 MarketCMD.class 预期包含 assistVolturnInsurgents',
            )

    for rows in (rc8_orig, rc8_loc, stock, layer):
        require('greetingStandfastDefault' in rows, '缺少 greetingStandfastDefault')
    for field in ('trigger', 'conditions', 'script', 'options'):
        require(
            rc8_orig['greetingStandfastDefault'][field]
            == stock['greetingStandfastDefault'][field]
            == layer['greetingStandfastDefault'][field],
            f'greetingStandfastDefault.{field} 结构变化',
        )
    require(
        rc8_orig['greetingStandfastDefault']['text'].replace(
            'relays. Nonetheless,', 'relays.\n\nNonetheless,'
        )
        == stock['greetingStandfastDefault']['text'],
        'greetingStandfastDefault.text 原文差分超出段落切分',
    )

    require(
        'greetingStandfastDiktat' in rc8_orig
        and 'greetingStandfastDiktat' in rc8_loc
        and 'greetingStandfastDiktat' not in stock
        and 'greetingStandfastDiktat' not in layer,
        'greetingStandfastDiktat 新旧存在性不符',
    )
    require(
        'greetingStandfastSDcom' not in rc8_orig
        and 'greetingStandfastSDcom' in stock
        and 'greetingStandfastSDcom' in layer,
        'greetingStandfastSDcom 新旧存在性不符',
    )
    old_diktat = rc8_orig['greetingStandfastDiktat']
    new_sdcom = stock['greetingStandfastSDcom']
    for field in ('trigger', 'conditions', 'options'):
        sdcom_field = layer['greetingStandfastSDcom'][field]
        expected_eq = (
            old_diktat[field] == new_sdcom[field] == sdcom_field
            if field != 'options'
            else old_diktat[field] == new_sdcom[field]
        )
        require(
            expected_eq,
            f'greetingStandfastDiktat -> greetingStandfastSDcom {field} 漂移',
        )
    require(
        old_diktat['script'] == 'FireAll PopulateOptions'
        and new_sdcom['script']
        == 'BeginConversation standfast\nFireAll PopulateOptions'
        and layer['greetingStandfastSDcom']['script'] == new_sdcom['script'],
        'greetingStandfastSDcom.script 偏离预期（须保留 BeginConversation standfast）',
    )
    require(
        old_diktat['text'].replace('relays. Nonetheless,', 'relays.\n\nNonetheless,')
        == new_sdcom['text'],
        'greetingStandfastSDcom.text 原文差分超出段落切分',
    )
    require(
        layer['convOptionLeave']['options'] == '100:cutCommLink:切断通讯链接'
        and layer['convOptionLeavePolite']['options']
        == '100:cutCommLinkPolite:切断通讯链接'
        and layer['convEndPolite'] == stock['convEndPolite'],
        '共用离开菜单或 convEndPolite 状态异常',
    )
    return {
        'retired_rules_absent': list(STANDFAST_RETIRED_RULES),
        'vsdc_rules_preserved': len(STANDFAST_VSDC_RULES),
        'greetingStandfastDefault_controls_identical': True,
        'greetingStandfastSDcom_script_delta': [
            old_diktat['script'],
            new_sdcom['script'],
        ],
    }


def build_candidate_texts(
    rc8_loc: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> tuple[Approval, Approval, Approval]:
    """Construct and validate the 3 approved Standfast display writes."""
    en_def = stock['greetingStandfastDefault']['text']
    zh_def_old = rc8_loc['greetingStandfastDefault']['text']
    require(
        '设备一样。不论如何，' in zh_def_old,
        'RC8 greetingStandfastDefault$text 译文锚点不符',
    )
    zh_def_new = zh_def_old.replace('设备一样。不论如何，', '设备一样。\n\n不论如何，')
    require(
        check_rule_text(en_def, zh_def_new) is None
        and [s.count('\n\n') for s in rule_text_alternatives(en_def)]
        == [s.count('\n\n') for s in rule_text_alternatives(zh_def_new)],
        'greetingStandfastDefault$text 候选校验失败',
    )

    en_sd_t = stock['greetingStandfastSDcom']['text']
    zh_sd_t_old = rc8_loc['greetingStandfastDiktat']['text']
    require(
        '设备一样。不论如何，' in zh_sd_t_old,
        'RC8 greetingStandfastDiktat$text 译文锚点不符',
    )
    zh_sd_t_new = zh_sd_t_old.replace(
        '设备一样。不论如何，', '设备一样。\n\n不论如何，'
    )
    require(
        check_rule_text(en_sd_t, zh_sd_t_new) is None
        and [s.count('\n\n') for s in rule_text_alternatives(en_sd_t)]
        == [s.count('\n\n') for s in rule_text_alternatives(zh_sd_t_new)],
        'greetingStandfastSDcom$text 候选校验失败',
    )

    en_sd_o = stock['greetingStandfastSDcom']['options']
    zh_sd_o = rc8_loc['greetingStandfastDiktat']['options']
    require(
        en_sd_o == '0:cutCommLinkPolite:Cut the comm link'
        and zh_sd_o == '0:cutCommLinkPolite:切断通讯链接'
        and check_options(en_sd_o, zh_sd_o) is None,
        'greetingStandfastSDcom$options 候选校验失败',
    )

    return (
        Approval(
            'rules.csv#greetingStandfastDefault$text',
            'greetingStandfastDefault',
            en_def,
            zh_def_new,
        ),
        Approval(
            'rules.csv#greetingStandfastSDcom$text',
            'greetingStandfastSDcom',
            en_sd_t,
            zh_sd_t_new,
        ),
        Approval(
            'rules.csv#greetingStandfastSDcom$options',
            'greetingStandfastSDcom',
            en_sd_o,
            zh_sd_o,
        ),
    )


def run_native_dispatch(
    core: Path,
    reviewed_jars: Path,
    baseline_overlay: Path,
    candidate_overlay: Path,
    out: Path,
) -> dict[str, object]:
    """Run VerifyStandfastDispatch on stock/baseline/candidate and assert parity."""
    java = core.parent / 'jre/bin/java.exe'
    require(
        java.is_file() and DISPATCH_PROBE.is_file(),
        '缺少 RC9 JRE 或 Standfast 探针',
    )
    classes = out / 'dispatch-classes'
    classes.mkdir(parents=True)
    logging = out / 'dispatch-log4j.properties'
    logging.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    dep_jars = [p for p in sorted(core.glob('*.jar')) if p.name not in JARS]
    patched_jars = [reviewed_jars / j for j in JARS]
    cp_reviewed = os.pathsep.join(map(str, [classes, *patched_jars, *dep_jars]))
    cp_stock = os.pathsep.join(map(str, [classes, core / '*']))
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-d',
            str(classes),
            '-cp',
            cp_reviewed,
            str(SHARED_HERE / 'VerifyAddTextSmall.java'),
            str(DISPATCH_PROBE),
        ],
        cwd=out,
        check=True,
    )
    results: dict[str, dict[str, object]] = {}
    for mode, data_root, cp in (
        ('stock', core, cp_stock),
        ('baseline', baseline_overlay, cp_reviewed),
        ('candidate', candidate_overlay, cp_reviewed),
    ):
        json_out = out / f'dispatch-{mode}.json'
        log_path = out / f'dispatch-{mode}.log'
        with log_path.open('wb') as log:
            res = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={logging.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    cp,
                    DISPATCH_PROBE.stem,
                    mode,
                    str(data_root),
                    str(json_out),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if res.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{mode} Standfast 探针失败:\n' + '\n'.join(tail[-25:]))
        results[mode] = json.loads(json_out.read_text(encoding='utf-8'))

    s_res, b_res, c_res = results['stock'], results['baseline'], results['candidate']
    require(
        s_res['standfastPickGreetingOrder']
        == b_res['standfastPickGreetingOrder']
        == c_res['standfastPickGreetingOrder'],
        'Standfast PickGreeting 顺序漂移',
    )
    for branch in (
        'branch_default_non_diktat',
        'branch_sdcom_diktat',
        'branch_sdr_reynard',
        'branch_sdr_orcus',
    ):
        sb = s_res[branch]
        bb = b_res[branch]
        cb = c_res[branch]
        assert isinstance(sb, dict) and isinstance(bb, dict) and isinstance(cb, dict)
        require(sb['trace'] == bb['trace'] == cb['trace'], f'{branch} trace 漂移')
        require(
            list(sb['options']) == list(bb['options']) == list(cb['options']),
            f'{branch} options IDs 漂移',
        )
        if 'enabled' in sb:
            require(
                sb['enabled'] == bb['enabled'] == cb['enabled'],
                f'{branch} enabled 状态漂移',
            )
        if 'afterOfferHelpOptions' in sb:
            require(
                list(sb['afterOfferHelpOptions'])
                == list(bb['afterOfferHelpOptions'])
                == list(cb['afterOfferHelpOptions'])
                and sb['afterOfferHelpEnabled']
                == bb['afterOfferHelpEnabled']
                == cb['afterOfferHelpEnabled'],
                f'{branch} offerHelp 子菜单漂移',
            )
        if 'afterCutCommLinkPoliteTrace' in sb:
            require(
                sb['afterCutCommLinkPoliteTrace']
                == bb['afterCutCommLinkPoliteTrace']
                == cb['afterCutCommLinkPoliteTrace'],
                f'{branch} cutCommLinkPolite 路由漂移',
            )

    b_def = b_res['branch_default_non_diktat']
    c_def = c_res['branch_default_non_diktat']
    s_def = s_res['branch_default_non_diktat']
    assert (
        isinstance(s_def, dict) and isinstance(b_def, dict) and isinstance(c_def, dict)
    )
    require(
        b_def['paragraphs'] == s_def['paragraphs']
        and c_def['paragraphs'][:2] == b_def['paragraphs'][:2]
        and c_def['paragraphs'][2] != b_def['paragraphs'][2]
        and '神龛祭司 Standfast' in c_def['paragraphs'][2],
        'branch_default_non_diktat 段落差分异常',
    )

    b_sd = b_res['branch_sdcom_diktat']
    c_sd = c_res['branch_sdcom_diktat']
    s_sd = s_res['branch_sdcom_diktat']
    assert isinstance(s_sd, dict) and isinstance(b_sd, dict) and isinstance(c_sd, dict)
    require(
        b_sd['paragraphs'] == s_sd['paragraphs']
        and c_sd['paragraphs'][:2] == b_sd['paragraphs'][:2]
        and c_sd['paragraphs'][2] != b_sd['paragraphs'][2]
        and '真信者回来了' in c_sd['paragraphs'][2],
        'branch_sdcom_diktat 段落差分异常',
    )
    require(
        b_sd['initialOptionsBeforePopulateClear']
        == ['cutCommLinkPolite=Cut the comm link']
        and c_sd['initialOptionsBeforePopulateClear']
        == ['cutCommLinkPolite=切断通讯链接']
        and b_sd['options'] == c_sd['options'],
        '委任分支重绘前初始选项或 PopulateOptions 后菜单异常',
    )
    require(
        b_res['branch_sdr_reynard'] == c_res['branch_sdr_reynard']
        and b_res['branch_sdr_orcus'] == c_res['branch_sdr_orcus'],
        'SDR 邻接分支发生漂移',
    )
    return {
        'standfastPickGreetingOrder': c_res['standfastPickGreetingOrder'],
        'initialOptionsBeforePopulateClear': c_sd['initialOptionsBeforePopulateClear'],
        'branches': 4,
    }


def replay(
    baseline: Path,
    audit_dir: Path,
    stock: Path,
    reviewed_jars: Path,
    out: Path,
    *,
    rc8_core: Path | None = None,
) -> tuple[int, int]:
    """Apply the 3 Standfast writes onto baseline, run native readback & dispatch."""
    baseline, audit_dir, stock, reviewed_jars, out = (
        p.resolve() for p in (baseline, audit_dir, stock, reviewed_jars, out)
    )
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(
            out.is_relative_to(p)
            for p in (REPO, baseline, audit_dir, core, reviewed_jars)
        ),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES
        and stock.is_file()
        and all((reviewed_jars / j).is_file() for j in JARS),
        '缺少 RC9 原版 rules.csv 或四 Jar 输入',
    )

    mapped_disps = json.loads(
        (audit_dir / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    actual_standfast_pending = {
        (d['kind'], d['path'], d['key']): d['status']
        for d in mapped_disps
        if (
            d['key'].startswith('rules.csv#standfast')
            or d['key'].startswith('rules.csv#greetingStandfast')
        )
        and d['resolution']['status'] == 'pending'
    }
    require(
        actual_standfast_pending == EXPECTED_PENDING_KEYS,
        f'Standfast pending 键集合偏离预期：{actual_standfast_pending}',
    )

    rc8_orig = rule_rows(read_rules_file(REPO / 'original' / RULES))
    rc8_loc = rule_rows(read_rules_file(REPO / 'localization' / RULES))
    stock_raw = read_rules_file(stock)
    base_raw = read_rules_file(baseline / 'overlay' / RULES)
    stock_rows = rule_rows(stock_raw)
    base_rows = rule_rows(base_raw)

    prior, _ = read_base(baseline, expected_counts=None)
    prior_keys = {(kind, path, key) for kind, path, key, _ in prior}
    verify_rule_receipts(stock_rows, base_rows, prior_keys)
    guard_report = verify_standfast_guard(
        rc8_orig, rc8_loc, stock_rows, base_rows, core, rc8_core
    )

    a_def_t, a_sd_t, a_sd_o = build_candidate_texts(rc8_loc, stock_rows)
    patched_1, changes_1, already_1 = apply_batch(
        base_raw, stock_raw, [a_def_t, a_sd_t], column='text'
    )
    patched_2, changes_2, already_2 = apply_batch(
        patched_1, stock_raw, [a_sd_o], column='options'
    )
    require(not already_1 and not already_2, '候选字段在基线层已存在写入')
    changes = [*changes_1, *changes_2]
    require(len(changes) == 3, f'预期恰写 3 个字段，实际 {len(changes)}')

    idem_1, c_i1, seen_1 = apply_batch(
        patched_2, stock_raw, [a_def_t, a_sd_t], column='text'
    )
    idem_2, c_i2, seen_2 = apply_batch(idem_1, stock_raw, [a_sd_o], column='options')
    require(
        idem_2 == patched_2
        and not c_i1
        and not c_i2
        and len(seen_1) == 2
        and len(seen_2) == 1,
        '候选写入不可幂等重放',
    )

    candidate_rows = rule_rows(patched_2)
    verify_standfast_guard(
        rc8_orig, rc8_loc, stock_rows, candidate_rows, core, rc8_core
    )
    added = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    new_receipts = prior_keys | {(k, p, r) for k, p, r, _ in added}
    verify_rule_receipts(stock_rows, candidate_rows, new_receipts)

    with TemporaryDirectory(prefix='standfast-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        stage.mkdir()
        overlay_dir = stage / 'overlay'
        shutil.copytree(baseline / 'overlay', overlay_dir)
        (overlay_dir / RULES).write_bytes(patched_2.encode('utf-8', 'surrogateescape'))

        before_files = files_in(baseline / 'overlay')
        after_files = files_in(overlay_dir)
        require(
            before_files.keys() == after_files.keys()
            and {
                p
                for p in before_files
                if before_files[p].read_bytes() != after_files[p].read_bytes()
            }
            == {RULES},
            '候选层只允许 rules.csv 发生变化',
        )

        fields_tsv = stage / 'approved-fields.tsv'
        fields_tsv.write_text(
            'greetingStandfastDefault\ttext\n'
            'greetingStandfastSDcom\ttext\n'
            'greetingStandfastSDcom\toptions\n',
            encoding='utf-8',
            newline='\n',
        )
        native_log = verify_readback(
            core,
            baseline / 'overlay' / RULES,
            overlay_dir / RULES,
            fields_tsv,
            reviewed_jars,
        )
        (stage / 'native-readback.log').write_text(native_log, encoding='utf-8')
        print(native_log.strip())

        dispatch_summary = run_native_dispatch(
            core, reviewed_jars, baseline / 'overlay', overlay_dir, stage
        )

        (stage / 'result.json').write_text(
            json.dumps(added, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        (stage / 'changes.json').write_text(
            json.dumps(
                {
                    'baseline': str(baseline),
                    'stock': str(stock),
                    'writes': [asdict(c) for c in changes],
                },
                ensure_ascii=False,
                indent=2,
            )
            + '\n',
            encoding='utf-8',
        )
        (stage / 'verified-mapped.json').write_text(
            json.dumps([*prior, *added], ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        (stage / 'standfast-audit-report.json').write_text(
            json.dumps(
                {
                    'baseline': str(baseline),
                    'audit_dir': str(audit_dir),
                    'core': str(core),
                    'pending_keys_verified': {
                        k[2]: v for k, v in sorted(actual_standfast_pending.items())
                    },
                    'retired_not_loaded': [
                        rule_key(rid, field)[2]
                        for rid, field in STANDFAST_RETIRED_FIELDS
                    ],
                    'relocated_mapping': {
                        rule_key(old, f)[2]: [rule_key(new, f)[2]]
                        for old, new in STANDFAST_RELOCATED.items()
                        for f in ('text', 'options')
                    },
                    'guard_report': guard_report,
                    'dispatch_summary': dispatch_summary,
                },
                ensure_ascii=False,
                indent=2,
            )
            + '\n',
            encoding='utf-8',
        )
        stage.rename(out)
    return len(changes), len(new_receipts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument('--reviewed-jars', type=Path, required=True)
    parser.add_argument('--rc8-core', type=Path, default=None)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline,
            args.audit_dir,
            args.stock,
            args.reviewed_jars,
            args.output,
            rc8_core=args.rc8_core,
        )
    except (
        OSError,
        ValueError,
        KeyError,
        json.JSONDecodeError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(
        f'PASS {total - count} + {count} = {total}; '
        'Standfast closed 8 not_loaded + 3 writes = 11'
    )


if __name__ == '__main__':
    main()

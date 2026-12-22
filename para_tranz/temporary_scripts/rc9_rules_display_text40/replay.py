"""Dynamic-anchor read-only replay and native probe for the 40-item text slice."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, normalize
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS, anchors
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .manifest import Text40Manifest, load_text40_manifest, require
from .patcher import apply_text40_subset

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / 'para_tranz/temporary_scripts'
THIS_DIR = Path(__file__).resolve().parent
REVIEWED_JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
HISTORICAL_FIRSTPASS_COUNT = 2039
CANONICAL_COUNT = 17847
OVERLAY_FILE_COUNT = 674
EXPECTED_RULE_COUNT = 10627


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )


def files_in(path: Path) -> dict[str, Path]:
    return {p.relative_to(path).as_posix(): p for p in path.rglob('*') if p.is_file()}


def git_head() -> str:
    return subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True
    ).strip()


def snapshot_anchors(ptr: Path, use_ptr: Path) -> dict[str, str]:
    layer, audit, use, jars = anchors(ptr, use_ptr)
    return {
        'head': git_head(),
        'data': str(layer),
        'audit': str(audit),
        'use': str(use),
        'formal': str(jars.parent),
    }


def run_logged(
    command: list[object],
    cwd: Path,
    log_path: Path,
    env: dict[str, str] | None = None,
    *,
    check: bool = True,
) -> str:
    with log_path.open('w', encoding='utf-8') as log:
        subprocess.run(
            [str(part) for part in command],
            cwd=cwd,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=check,
        )
    return log_path.read_text(encoding='utf-8')


def diff_sites(
    before_rows: dict[str, dict[str, str]], after_rows: dict[str, dict[str, str]]
) -> list[tuple[str, str]]:
    require(list(before_rows) == list(after_rows), '规则 ID 或顺序不一致')
    sites: list[tuple[str, str]] = []
    for rid, b_row in before_rows.items():
        a_row = after_rows[rid]
        require(b_row.keys() == a_row.keys(), f'{rid}: 列集合不一致')
        for field, b_val in b_row.items():
            if b_val != a_row[field]:
                require(
                    field in ('text', 'options', 'script'),
                    f'{rid}: 非显示字段发生变更 {field}',
                )
                sites.append((rid, field))
    return sites


def write_sites_tsv(
    path: Path, sites: list[tuple[str, str]] | tuple[tuple[str, str], ...]
) -> None:
    path.write_text(
        ''.join(f'{rid}\t{field}\n' for rid, field in sites), encoding='utf-8'
    )


def verify_firstpass_writes(
    changes: dict,
    base_table: dict[str, dict[str, str]],
    patched_table: dict[str, dict[str, str]],
    approved_keys: set[str],
) -> int:
    writes = changes['writes']
    require(
        len(writes) == HISTORICAL_FIRSTPASS_COUNT
        and len({w['key'] for w in writes}) == HISTORICAL_FIRSTPASS_COUNT
        and not (approved_keys & {w['key'] for w in writes}),
        '2039 首遍写入记录数量或与本批键冲突',
    )
    for witness in writes:
        value = next(csv.reader(io.StringIO(witness['after'], newline=''), strict=True))
        require(len(value) == 1, '首遍记录格式异常')
        expected = value[0].replace('\r\n', '\n').replace('\r', '\n')
        for table in (base_table, patched_table):
            require(
                table[witness['id']][witness['field']] == expected,
                f'首遍写入未保留：{witness["key"]}',
            )
    return len(writes)


def invoke_readback(
    *,
    out: Path,
    java: Path,
    full_cp: str,
    jars: Path,
    before_csv: Path,
    after_csv: Path,
    sites_tsv: Path,
    scratch_name: str,
    log_name: str,
    expected_line: str,
) -> str:
    log_text = run_logged(
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            '-Dlog4j.configuration=' + (out / 'log4j.properties').as_uri(),
            '-cp',
            full_cp,
            'VerifyRc9DisplayBodyReadback',
            before_csv,
            after_csv,
            sites_tsv,
            jars / 'starfarer_obf.jar',
            out / scratch_name,
        ],
        out,
        out / log_name,
    )
    require(
        not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', log_text)
        and expected_line in log_text,
        f'{log_name} 原生 Jar 合并回读异常：{log_text.strip()}',
    )
    return log_text.strip()


_read_json = read_json
_write_json = write_json
_files_in = files_in
_git_head = git_head
_snapshot_anchors = snapshot_anchors
_run_logged = run_logged
_diff_sites = diff_sites
_write_sites_tsv = write_sites_tsv
_verify_firstpass_writes = verify_firstpass_writes


def _verify_native_and_probe(
    out: Path,
    java: Path,
    core: Path,
    jars: Path,
    stock_path: Path,
    baseline_path: Path,
    candidate_path: Path,
    stock_rows: dict[str, dict[str, str]],
    base_rows: dict[str, dict[str, str]],
    patched_rows: dict[str, dict[str, str]],
    batch_sites: tuple[tuple[str, str], ...],
) -> dict[str, object]:
    cls = out / 'classes'
    cls.mkdir()
    reviewed = [jars / name for name in REVIEWED_JARS]
    cp = os.pathsep.join(
        str(p)
        for p in [
            *reviewed,
            *(p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS),
        ]
    )
    _run_logged(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-cp',
            cp,
            '-d',
            cls,
            SCRIPTS_DIR / 'VerifyAddTextSmall.java',
            SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java',
            THIS_DIR / 'VerifyRc9Text40Probe.java',
        ],
        out,
        out / 'compile.log',
    )
    (out / 'log4j.properties').write_text(
        'log4j.rootLogger=WARN, console\n'
        'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.console.layout.ConversionPattern=%p %m%n',
        encoding='utf-8',
    )

    def invoke_readback(
        before_csv: Path,
        after_csv: Path,
        sites_tsv: Path,
        scratch_name: str,
        log_name: str,
        expected_line: str,
    ) -> str:
        log_text = _run_logged(
            [
                java,
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.configuration=' + (out / 'log4j.properties').as_uri(),
                '-cp',
                str(cls) + os.pathsep + cp,
                'VerifyRc9DisplayBodyReadback',
                before_csv,
                after_csv,
                sites_tsv,
                jars / 'starfarer_obf.jar',
                out / scratch_name,
            ],
            out,
            out / log_name,
        )
        require(
            not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', log_text)
            and expected_line in log_text,
            f'{log_name} 原生 Jar 合并回读异常：{log_text.strip()}',
        )
        return log_text.strip()

    stock_base_sites = _diff_sites(stock_rows, base_rows)
    stock_cand_sites = _diff_sites(stock_rows, patched_rows)
    require(
        len(stock_cand_sites) == len(stock_base_sites) + len(batch_sites),
        'stock->candidate 差分数量未精确等于 stock->baseline + 9',
    )
    _write_sites_tsv(out / 'stock-to-baseline-sites.tsv', stock_base_sites)
    _write_sites_tsv(out / 'sites.tsv', batch_sites)
    _write_sites_tsv(out / 'stock-to-candidate-sites.tsv', stock_cand_sites)

    stock_base_msg = invoke_readback(
        stock_path,
        baseline_path,
        out / 'stock-to-baseline-sites.tsv',
        'scratch-stock-base',
        'native-readback-stock-base.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_base_sites)} display field changes.',
    )
    base_cand_msg = invoke_readback(
        baseline_path,
        candidate_path,
        out / 'sites.tsv',
        'scratch-base-cand',
        'native-readback-base-cand.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; exactly {len(batch_sites)} text changes.',
    )
    stock_cand_msg = invoke_readback(
        stock_path,
        candidate_path,
        out / 'stock-to-candidate-sites.tsv',
        'scratch-stock-cand',
        'native-readback-stock-cand.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_cand_sites)} display field changes.',
    )

    def invoke_probe(label: str, csv_path: Path) -> tuple[list[dict], list[str]]:
        probe_root = out / f'probe-root-{label}'
        probe_json = out / f'probe-{label}.json'
        probe_log = _run_logged(
            [
                java,
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.configuration=' + (out / 'log4j.properties').as_uri(),
                '-cp',
                str(cls) + os.pathsep + cp,
                'VerifyRc9Text40Probe',
                probe_root,
                csv_path,
                probe_json,
            ],
            out,
            out / f'probe-{label}.log',
        )
        load_warnings: list[str] = []
        for line in probe_log.splitlines():
            if line.startswith('OpenJDK 64-Bit Server VM warning:'):
                continue
            if line.startswith('WARNING: variable [') and 'only used once;' in line:
                load_warnings.append(line)
            elif re.search(r'(?i)\bWARN(?:ING)?\b|exception|\bERROR\b', line):
                raise ValueError(f'probe-{label} 运行期出现告警或异常：{line}')
        require(
            'PASS VerifyRc9Text40Probe' in probe_log,
            f'probe-{label} 异常：{probe_log.strip()}',
        )
        data = _read_json(probe_json)
        assert isinstance(data, list)
        return data, sorted(load_warnings)

    s_probe, s_warn = invoke_probe('stock', stock_path)
    b_probe, b_warn = invoke_probe('baseline', baseline_path)
    c_probe, c_warn = invoke_probe('candidate', candidate_path)
    require(
        s_warn == b_warn == c_warn and len(s_warn) == 502,
        f'装载期变量提示多重集变化：stock={len(s_warn)}, '
        f'base={len(b_warn)}, cand={len(c_warn)}',
    )
    require(
        len(s_probe) == len(b_probe) == len(c_probe) == 22,
        f'原生探针场景数异常：{len(s_probe)}',
    )
    for sr, br, cr in zip(s_probe, b_probe, c_probe, strict=True):
        require(
            sr['scenario'] == br['scenario'] == cr['scenario'],
            '探针场景顺序漂移',
        )
        scen = sr['scenario']
        for ctrl_key in (
            'events',
            'memory',
            'glamorHidden',
            'smallTexts',
            'highlightCalls',
        ):
            require(
                sr[ctrl_key] == br[ctrl_key] == cr[ctrl_key],
                f'{scen}: {ctrl_key} 在三端不一致',
            )
        require(
            [o.split(':', 1)[0] for o in sr['options']]
            == [o.split(':', 1)[0] for o in br['options']]
            == [o.split(':', 1)[0] for o in cr['options']]
            and br['options'] == cr['options'],
            f'{scen}: 选项 ID 在三端不一致或 baseline->candidate 选项标签变化',
        )
        if scen.startswith('TTmarket_weirdMods1'):
            # Paragraph 0 is #844/#846 (stock == base != cand);
            # Paragraph 1 is TTmarketWeirdMods2/2OMKI (base == cand).
            require(
                len(sr['paragraphs']) == len(br['paragraphs']) == len(cr['paragraphs'])
                and sr['paragraphs'][0] == br['paragraphs'][0]
                and br['paragraphs'][0] != cr['paragraphs'][0]
                and br['paragraphs'][1:] == cr['paragraphs'][1:],
                f'{scen}: TTmarket 段落差分不符合预期',
            )
        else:
            require(
                sr['paragraphs'] == br['paragraphs']
                and br['paragraphs'] != cr['paragraphs'],
                f'{scen}: stock/baseline/candidate 正文差分异常',
            )
        if scen.startswith(('806_', '807_')):
            timeout_val = scen.split('timeout=', 1)[1]
            require(
                f'hlRendered:[{timeout_val}]' in cr['events'],
                f'{scen}: candidate oO0o 渲染器未命中高亮 {timeout_val}',
            )

    return {
        'stock_to_baseline': stock_base_msg,
        'baseline_to_candidate': base_cand_msg,
        'stock_to_candidate': stock_cand_msg,
        'stock_to_baseline_changes': len(stock_base_sites),
        'baseline_to_candidate_changes': len(batch_sites),
        'stock_to_candidate_changes': len(stock_cand_sites),
        'probe_scenarios': len(c_probe),
    }


def _verify_temp_audit(
    out: Path,
    inventory_path: Path,
    candidate_dir: Path,
    stock_path: Path,
    baseline_mapped: list[dict],
    canonical: list[list],
    manifest: Text40Manifest,
) -> dict[str, object]:
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    _run_logged(
        [
            sys.executable,
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
            '--inventory',
            inventory_path,
            '--layer',
            candidate_dir,
            '--stock',
            stock_path,
            '--output',
            out / 'audit-verified',
        ],
        ROOT,
        out / 'audit.log',
        env=env,
    )
    verified = _read_json(out / 'audit-verified/mapped-dispositions.json')
    require(
        isinstance(verified, list)
        and len(verified) == len(baseline_mapped) == CANONICAL_COUNT,
        '候选对账行数异常',
    )
    assert isinstance(verified, list)
    by_index = {item.index: item for item in manifest.approved}
    changed: list[int] = []
    for idx, (before, after, orig) in enumerate(
        zip(baseline_mapped, verified, canonical, strict=True)
    ):
        require(
            [before.get(k) for k in FIELDS] == [after.get(k) for k in FIELDS] == orig,
            f'#{idx}: canonical 七字段漂移',
        )
        item = by_index.get(idx)
        if item is not None:
            require(
                before['resolution']['status'] == 'pending',
                f'#{idx}: 候选写入前基线状态非 pending',
            )
            expected_row = dict(before) | {
                'resolution': {
                    'status': 'verified_write',
                    'target': ['csv', RULES, item.key],
                    'additional_targets': [],
                }
            }
            require(after == expected_row, f'#{idx}: TEMP 对账结果偏离预期')
            changed.append(idx)
        else:
            require(after == before, f'#{idx}: 非本批条目状态意外变化')
    require(set(changed) == set(by_index), 'TEMP 对账转 verified 的条目集合不等于 9 条')
    summary = _read_json(out / 'audit-verified/summary.json')
    assert isinstance(summary, dict)
    return summary


def run_replay(output: Path) -> Path:
    out = output.resolve()
    temp = Path(os.environ['TEMP']).resolve()
    require(
        out != temp and out.is_relative_to(temp) and not out.exists(),
        '输出必须是 TEMP 下尚不存在的新目录',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = _snapshot_anchors(ptr, use_ptr)

    layer = Path(start['data'])
    audit = Path(start['audit'])
    use = Path(start['use'])
    jars = Path(start['formal']) / 'reviewed'

    inventory_path = use / 'data-inventory-checked/data-audit.json'
    mapped_path = audit / 'mapped-dispositions.json'
    changes_path = layer / 'changes.json'

    canonical = _read_json(inventory_path)
    mapped = _read_json(mapped_path)
    changes = _read_json(changes_path)
    assert (
        isinstance(canonical, list)
        and isinstance(mapped, list)
        and isinstance(changes, dict)
    )
    require(len(canonical) == len(mapped) == CANONICAL_COUNT, '完整台账行数漂移')

    stock_path = Path(changes['stock']).resolve(strict=True)
    core = stock_path.parents[2]
    java = (core.parent / 'jre/bin/java.exe').resolve(strict=True)
    baseline_rules_path = layer / 'overlay' / RULES
    old_path = ROOT / 'original' / RULES
    donor_path = ROOT / 'localization' / RULES
    game_path = ROOT / 'game data' / RULES
    overlay_files = _files_in(layer / 'overlay')
    require(len(overlay_files) == OVERLAY_FILE_COUNT, '基线 overlay 文件数不是 674')

    guarded_files = [
        ptr / 'checked-data-layer-pointer.txt',
        ptr / 'checked-data-audit-pointer.txt',
        use_ptr,
        use / 'latest-formal-v3-replay.txt',
        inventory_path,
        mapped_path,
        layer / 'verified-mapped.json',
        changes_path,
        stock_path,
        old_path,
        donor_path,
        game_path,
        SCRIPTS_DIR / 'VerifyAddTextSmall.java',
        SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java',
        THIS_DIR / 'VerifyRc9Text40Probe.java',
        *(jars / name for name in REVIEWED_JARS),
        *core.glob('*.jar'),
        *overlay_files.values(),
        *(
            p
            for module in tuple(sys.modules.values())
            if (name := getattr(module, '__file__', None)) is not None
            and (p := Path(name)).is_relative_to(ROOT)
            and p.is_file()
        ),
    ]
    fingerprints = {p: hashlib.sha256(p.read_bytes()).digest() for p in guarded_files}
    core_jars = set(core.glob('*.jar'))

    manifest = load_text40_manifest()
    old_raw, donor_raw, stock_raw, base_raw, game_raw = (
        read_rules_file(p)
        for p in (old_path, donor_path, stock_path, baseline_rules_path, game_path)
    )
    old_rows, donor_rows, stock_rows, base_rows, game_rows = map(
        rule_rows, (old_raw, donor_raw, stock_raw, base_raw, game_raw)
    )
    require(old_rows == game_rows, 'RC8 original 与 game data/rules.csv 不一致')

    for item in manifest.approved:
        m_row = mapped[item.index]
        c_row = canonical[item.index]
        require(
            [normalize(v) if isinstance(v, str) else v for v in c_row]
            == [
                'csv',
                RULES,
                item.key,
                'same_key_same_source_candidate',
                item.old_source,
                item.old_translation,
                item.rc9_target,
            ],
            f'#{item.index} {item.key}: canonical 七字段不匹配',
        )
        require(
            m_row['key'] == item.key
            and m_row['status'] == 'same_key_same_source_candidate'
            and m_row['resolution']
            == {'status': 'pending', 'target': None, 'additional_targets': []},
            f'#{item.index} {item.key}: live 审计状态非 pending',
        )
        require(
            old_rows[item.rule_id]['text'] == item.old_source
            and donor_rows[item.rule_id]['text'] == item.old_translation
            and stock_rows[item.rule_id]['text'] == item.rc9_target
            and base_rows[item.rule_id]['text'] == item.rc9_target,
            f'#{item.index} {item.key}: 文本前提不符',
        )

    for hold in manifest.held:
        m_row = mapped[hold.index]
        require(
            m_row['key'] == hold.key
            and m_row['status'] == 'same_key_same_source_candidate'
            and m_row['resolution']['status'] == 'pending',
            f'留审行 #{hold.index} {hold.key} 状态异常',
        )

    patch_result = apply_text40_subset(base_raw, stock_raw, manifest)
    patched_rows = rule_rows(patch_result.patched_csv)

    untouched_keys = {
        *(h.key for h in manifest.held),
        'rules.csv#abyssalLight_dwellerContSel$text',
        'rules.csv#TTmarketWeirdModsOutro2c$text',
        'rules.csv#CMSNTextSuitedPart1_persean$text',
        'rules.csv#gaDHOnamelessRock2$text',
        'rules.csv#lppVolturnShrineOption$options',
        'rules.csv#lppVolturnShrineOptionAgain$options',
        'rules.csv#lppVolturnShrineOptionPostLPP$options',
    }
    for key in untouched_keys:
        rid_part, field_part = key.removeprefix('rules.csv#').rsplit('$', 1)
        if rid_part in base_rows:
            require(
                patched_rows[rid_part][field_part] == base_rows[rid_part][field_part],
                f'非本批条目 {key} 在候选中被修改',
            )
        else:
            require(
                rid_part not in patched_rows,
                f'非本批缺失条目 {key} 被意外写入候选',
            )

    prior_ledger, prior_keys = read_base(layer, expected_counts=None)
    added_key_pairs = {(RULES, item.key) for item in manifest.approved}
    require(not (prior_keys & added_key_pairs), '基线台账已包含本批写入键')
    firstpass_count = _verify_firstpass_writes(
        changes,
        base_rows,
        patched_rows,
        {item.key for item in manifest.approved},
    )

    out.mkdir(parents=False, exist_ok=False)
    candidate = out / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patch_result.patched_csv.encode('utf-8', 'surrogateescape')
    )

    copied_files = _files_in(candidate / 'overlay')
    require(
        len(copied_files) == OVERLAY_FILE_COUNT
        and copied_files.keys() == overlay_files.keys(),
        '候选 overlay 文件集合偏离 674',
    )
    changed_files = [
        k
        for k in copied_files
        if copied_files[k].read_bytes() != overlay_files[k].read_bytes()
    ]
    require(changed_files == [RULES], f'文件差分不止 rules.csv：{changed_files}')

    _write_json(
        candidate / 'verified-mapped.json',
        prior_ledger + list(patch_result.added_receipts),
    )
    _write_json(candidate / 'result.json', list(patch_result.added_receipts))
    shutil.copyfile(changes_path, candidate / 'changes.json')
    require(
        (candidate / 'changes.json').read_bytes() == changes_path.read_bytes(),
        'changes.json 未保持字节一致',
    )

    native_summary = _verify_native_and_probe(
        out,
        java,
        core,
        jars,
        stock_path,
        baseline_rules_path,
        candidate / 'overlay' / RULES,
        stock_rows,
        base_rows,
        patched_rows,
        patch_result.sites_tsv_rows,
    )
    audit_summary = _verify_temp_audit(
        out, inventory_path, candidate, stock_path, mapped, canonical, manifest
    )

    end = _snapshot_anchors(ptr, use_ptr)
    require(end == start, f'起止锚点漂移：{start} != {end}')
    require(
        _files_in(layer / 'overlay').keys() == overlay_files.keys()
        and set(core.glob('*.jar')) == core_jars
        and all(
            hashlib.sha256(p.read_bytes()).digest() == h
            for p, h in fingerprints.items()
        ),
        '运行期间输入文件指纹发生漂移',
    )

    _write_json(
        out / 'evidence.json',
        {
            'anchors_start': start,
            'anchors_end': end,
            'anchors_unchanged': True,
            'stock': str(stock_path),
            'overlay_files': len(copied_files),
            'firstpass_writes': firstpass_count,
            'canonical_rows': len(canonical),
            'batch_counts': {
                'selected_total': 40,
                'approved_exact': sum(
                    1
                    for a in manifest.approved
                    if a.disposition == 'exact_approved_for_isolated'
                ),
                'approved_case_repaired': sum(
                    1
                    for a in manifest.approved
                    if a.disposition == 'person_case_repaired_for_isolated'
                ),
                'held': len(manifest.held),
            },
            'native_and_probe': native_summary,
            'audit_summary': audit_summary,
        },
    )
    (out / 'SUCCESS').write_text(
        'All 40-item text slice gates passed.\n', encoding='utf-8'
    )
    print(
        f'PASS 9 safe $text writes (2 exact + 7 person-case-repaired), '
        f'31 held, 674 files, 17847 audit rows: {out}'
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--output', required=True, type=Path, help='TEMP 下新的输出目录'
    )
    args = parser.parse_args()
    try:
        run_replay(args.output)
    except (OSError, ValueError, csv.Error, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()

"""Native RC9 readback driver for default_ranks (4) and variant displayNames (4)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    snapshot_anchors,
)

from .guards import (
    DEFAULT_RANKS_PATH,
    DEFAULT_RANKS_UNTRANSLATED_NEW,
    SPECS,
    require,
)

POSITIVE_CONTROLS_RANKS: dict[str, tuple[str, str]] = {
    'post.criminal': ('Criminal', '罪犯'),
}

NEGATIVE_RANK_IDS: tuple[str, ...] = (
    'artificialIntelligence',
    'fugitive',
)

NEGATIVE_POST_IDS: tuple[str, ...] = (
    'personnelOfficer',
    'underworldBoss',
    'associate_academician',
    'assistant_academician',
    'exile',
)

POSITIVE_VARIANTS: dict[str, tuple[str, str]] = {
    'aurora_Assault': ('Assault', '突击'),
    'aurora_Support': ('Support', '支援'),
    'apogee_Starting': ('Custom', '特装'),
}

NEGATIVE_VARIANTS: dict[str, str] = {
    'afflictor_Mercenary': 'Mercenary',
    'aurora_Advanced': 'Advanced',
    'paragon_Executive': 'Executive',
    'radiant_Restricted': 'Restricted',
}

FACTIONS_CHECKED: tuple[str, ...] = (
    'independent',
    'pirates',
    'hegemony',
    'sindrian_diktat',
    'diktat_achilles',
)


def _run_logged(
    name: str, cmd: Sequence[object], *, cwd: Path, log_path: Path, marker: str | None
) -> str:
    proc = subprocess.run(
        [str(x) for x in cmd],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    log_path.write_text(proc.stdout, encoding='utf-8')
    require(
        proc.returncode == 0 and (marker is None or marker in proc.stdout),
        f'{name} 失败，请检查 {log_path}',
    )
    return proc.stdout


def _check_snapshots(stock: dict, baseline: dict, candidate: dict) -> dict[str, object]:
    # 1. Rank & post table diff: baseline -> candidate must change ONLY the 4 targets.
    require(
        set(stock['ranks']) == set(baseline['ranks']) == set(candidate['ranks'])
        and set(stock['posts']) == set(baseline['posts']) == set(candidate['posts']),
        '原生加载的 default_ranks 键集合在三层间不一致',
    )
    changed_ranks = {
        k for k in baseline['ranks'] if baseline['ranks'][k] != candidate['ranks'][k]
    }
    changed_posts = {
        k for k in baseline['posts'] if baseline['posts'][k] != candidate['posts'][k]
    }
    require(
        changed_ranks == {'criminal'},
        f'baseline -> candidate ranks 变更集合异常：{sorted(changed_ranks)}',
    )
    require(
        changed_posts == {'gammaCore', 'betaCore', 'alphaCore'},
        f'baseline -> candidate posts 变更集合异常：{sorted(changed_posts)}',
    )

    expected_ranks = {
        'criminal': ('Criminal', '罪犯'),
    }
    expected_posts = {
        'gammaCore': ('Gamma Core', 'Gamma 核心'),
        'betaCore': ('Beta Core', 'Beta 核心'),
        'alphaCore': ('Alpha Core', 'Alpha 核心'),
    }
    for rid, (en, zh) in expected_ranks.items():
        require(
            stock['ranks'][rid] == en
            and baseline['ranks'][rid] == en
            and candidate['ranks'][rid] == zh,
            f'原生 ranks.{rid} 三层读回不符预期',
        )
    for pid, (en, zh) in expected_posts.items():
        require(
            stock['posts'][pid] == en
            and baseline['posts'][pid] == en
            and candidate['posts'][pid] == zh,
            f'原生 posts.{pid} 三层读回不符预期',
        )

    # Positive & negative controls on ranks/posts.
    require(
        stock['posts']['criminal'] == 'Criminal'
        and baseline['posts']['criminal'] == '罪犯'
        and candidate['posts']['criminal'] == '罪犯',
        '正控 posts.criminal 读回异常',
    )
    for rid in NEGATIVE_RANK_IDS:
        expected_en = DEFAULT_RANKS_UNTRANSLATED_NEW[
            f'{DEFAULT_RANKS_PATH}$.ranks.{rid}.name'
        ]
        require(
            stock['ranks'][rid]
            == baseline['ranks'][rid]
            == candidate['ranks'][rid]
            == expected_en,
            f'负控 ranks.{rid} 发生非预期改动',
        )
    for pid in NEGATIVE_POST_IDS:
        expected_en = DEFAULT_RANKS_UNTRANSLATED_NEW[
            f'{DEFAULT_RANKS_PATH}$.posts.{pid}.name'
        ]
        require(
            stock['posts'][pid]
            == baseline['posts'][pid]
            == candidate['posts'][pid]
            == expected_en,
            f'负控 posts.{pid} 发生非预期改动',
        )

    # Multi-faction consumer check (no faction overrides).
    for fid in FACTIONS_CHECKED:
        for layer_name, snap, is_cand in (
            ('stock', stock, False),
            ('baseline', baseline, False),
            ('candidate', candidate, True),
        ):
            row = snap['multiFaction'][fid]
            require(
                row['rank.criminal'] == ('罪犯' if is_cand else 'Criminal')
                and row['post.gammaCore'] == ('Gamma 核心' if is_cand else 'Gamma Core')
                and row['post.betaCore'] == ('Beta 核心' if is_cand else 'Beta Core')
                and row['post.alphaCore'] == ('Alpha 核心' if is_cand else 'Alpha Core')
                and row['post.criminal']
                == ('Criminal' if layer_name == 'stock' else '罪犯'),
                f'{layer_name} Faction({fid}) 军衔/职位读回不符预期：{row}',
            )

    # 2. Variants diff: baseline -> candidate must change ONLY the 4 target variants,
    # and only their displayName + derived designation strings.
    stock_vars = stock['variants']
    base_vars = baseline['variants']
    cand_vars = candidate['variants']
    require(
        set(stock_vars) == set(base_vars) == set(cand_vars),
        '原生加载的 variant ID 集合在三层间不一致',
    )
    changed_variant_ids = {vid for vid in base_vars if base_vars[vid] != cand_vars[vid]}
    target_variants = {
        spec.variant_id: spec
        for spec in SPECS
        if spec.group == 'variant_display_name' and spec.variant_id is not None
    }
    require(
        changed_variant_ids == set(target_variants),
        f'baseline -> candidate 变更 variant 集合异常：{sorted(changed_variant_ids)}',
    )

    structural_keys = (
        'hullId',
        'goalVariant',
        'numFluxCapacitors',
        'numFluxVents',
        'sortedMods',
        'weaponGroupCount',
        'fittedWeaponSlots',
    )
    localized_hull_keys = ('hullName', 'designation')
    designation_details: dict[str, dict[str, str]] = {}
    for vid, spec in target_variants.items():
        s_row, b_row, c_row = stock_vars[vid], base_vars[vid], cand_vars[vid]
        require(
            s_row['displayName'] == spec.source
            and b_row['displayName'] == spec.source
            and c_row['displayName'] == spec.translation,
            f'原生 variant {vid}.displayName 三层读回不符预期',
        )
        for sk in structural_keys:
            require(
                s_row[sk] == b_row[sk] == c_row[sk],
                f'原生 variant {vid} 结构字段 {sk} 发生漂移',
            )
        for lk in localized_hull_keys:
            require(
                b_row[lk] == c_row[lk],
                f'原生 variant {vid} 船体字段 {lk} 在 baseline/candidate 间漂移',
            )
        require(
            spec.translation in c_row['fullDesignationForShip']
            and spec.translation in c_row['fullDesignationWithHullName']
            and spec.translation in c_row['fullDesignationWithHullNameForShip'],
            f'原生 variant {vid} 合成舰名未消费译文：{c_row}',
        )
        designation_details[vid] = {
            'stock_displayName': s_row['displayName'],
            'baseline_displayName': b_row['displayName'],
            'candidate_displayName': c_row['displayName'],
            'candidate_fullDesignationWithHullNameForShip': c_row[
                'fullDesignationWithHullNameForShip'
            ],
        }

    for vid, (en, zh) in POSITIVE_VARIANTS.items():
        require(
            stock_vars[vid]['displayName'] == en
            and base_vars[vid]['displayName'] == zh
            and cand_vars[vid]['displayName'] == zh,
            f'正控 variant {vid} 读回异常',
        )
    for vid, en in NEGATIVE_VARIANTS.items():
        require(
            stock_vars[vid]['displayName']
            == base_vars[vid]['displayName']
            == cand_vars[vid]['displayName']
            == en,
            f'负控 variant {vid} 发生非预期改动',
        )

    for snap_name, snap in (
        ('stock', stock),
        ('baseline', baseline),
        ('candidate', candidate),
    ):
        require(
            snap['roles']['hegemony_has_grendel_Assault'] is True
            and snap['roles']['hegemony_has_grendel_Support'] is True,
            f'{snap_name}: hegemony 角色池未正常引用 grendel_Assault/Support',
        )

    return {
        'variant_count': candidate['variantCount'],
        'rank_count': len(candidate['ranks']),
        'post_count': len(candidate['posts']),
        'changed_ranks': sorted(changed_ranks),
        'changed_posts': sorted(changed_posts),
        'changed_variants': sorted(changed_variant_ids),
        'variant_designations': designation_details,
    }


def run_native_probe(
    *,
    base: Path,
    candidate: Path,
    stock_core: Path,
    formal: Path,
    output: Path,
) -> Path:
    """Compile and run isolated native RC9 verification across stock/base/candidate."""
    base, candidate, stock_core, formal, output = (
        p.resolve() for p in (base, candidate, stock_core, formal, output)
    )
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '原生验证输出必须是尚不存在的 TEMP 目录',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = snapshot_anchors(ptr, use_ptr)
    require(Path(start['formal']).resolve() == formal, 'formal 与当前指针不一致')

    reviewed = formal / 'reviewed'
    require(reviewed.is_dir(), f'找不到 formal/reviewed 目录：{reviewed}')
    require(
        (stock_core / DEFAULT_RANKS_PATH).is_file(),
        f'找不到 RC9 原版 {DEFAULT_RANKS_PATH}：{stock_core}',
    )
    java = stock_core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到游戏 JRE：{java}')

    jars = [reviewed / name for name in REVIEWED_JARS]
    require(all(jar.is_file() for jar in jars), '缺少 formal/reviewed 审计 Jar')
    jars += [p for p in sorted(stock_core.glob('*.jar')) if p.name not in REVIEWED_JARS]
    cp = os.pathsep.join(map(str, jars))

    base_overlay = base / 'overlay'
    cand_overlay = candidate / 'overlay'
    require(base_overlay.is_dir() and cand_overlay.is_dir(), '缺少基底或候选 overlay')

    output.mkdir(parents=True)
    (output / 'anchors-start.json').write_text(
        json.dumps(start, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    classes = output / 'classes'
    classes.mkdir()
    empty_mods = output / 'empty-mods'
    empty_mods.mkdir()

    java_src = Path(__file__).with_name('VerifyRankVariantNative.java')
    _run_logged(
        'compile',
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
            classes,
            java_src,
        ],
        cwd=output,
        log_path=output / 'compile.log',
        marker=None,
    )

    run_cp = f'{classes}{os.pathsep}{cp}'
    log4j = Path(__file__).resolve().parents[1] / 'rc9_kanta_options/log4j.properties'
    java_prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        '-Dlog4j.defaultInitOverride=true',
        f'-Dcom.fs.starfarer.settings.paths.mods={empty_mods}',
        f'-Djava.library.path={stock_core / "native" / "windows"}',
        '-Dlog4j.configuration=' + log4j.as_uri(),
        '-cp',
        run_cp,
    ]

    snapshots: dict[str, dict] = {}
    for layer_name, overlay_dir in (
        ('stock', None),
        ('baseline', base_overlay),
        ('candidate', cand_overlay),
    ):
        if overlay_dir is None:
            resource_root = stock_core
        else:
            resource_root = output / f'stage-{layer_name}'
            shutil.copytree(stock_core / 'data', resource_root / 'data')
            shutil.copytree(
                overlay_dir / 'data', resource_root / 'data', dirs_exist_ok=True
            )
        snap_json = output / f'{layer_name}.json'
        _run_logged(
            f'native-{layer_name}',
            [
                *java_prefix,
                'VerifyRankVariantNative',
                resource_root,
                snap_json,
            ],
            cwd=output,
            log_path=output / f'native-{layer_name}.log',
            marker='PASS VerifyRankVariantNative:',
        )
        snapshots[layer_name] = json.loads(snap_json.read_text(encoding='utf-8'))

    summary = _check_snapshots(
        snapshots['stock'], snapshots['baseline'], snapshots['candidate']
    )
    (output / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )

    end = snapshot_anchors(ptr, use_ptr)
    (output / 'anchors-end.json').write_text(
        json.dumps(end, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    require(
        start['head'] == end['head'] and start['formal'] == end['formal'],
        '原生验证期间 HEAD 或 FORMAL 指针已变化',
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--formal', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        out = run_native_probe(
            base=args.base,
            candidate=args.candidate,
            stock_core=args.stock,
            formal=args.formal,
            output=args.output,
        )
    except (OSError, ValueError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()

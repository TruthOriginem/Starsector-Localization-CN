"""从已核验的 RC9 原版重放 24 处固定星系名称，写入新的隔离目录。"""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[2]
LEDGER = REPO / 'docs/paratranz/data_migration_fixed_system_names.tsv'
SYSTEMS = Path('data/scripts/world/systems')
COLUMNS = (
    'path old_key anchor id_rc8 id_rc9 rc8_line rc8_zh_line rc9_line '
    'new_game_entry_line old_en rc9_en trial_zh status'
).split()


class Site(NamedTuple):
    offset: int
    arguments: str
    follow: str = ''


# RC9 已核验的字节位置、完整调用参数与附近的轨道或注册语句。
# @ 只标记名称参数；其原始字节和行号由台账校验。
SITES = {
    'Askonia.java': {
        'jump:jumpPoint': Site(
            2767,
            '"askonia_jump_point_alpha", @);',
            'jumpPoint.setCircularOrbit('
            'system.getEntityById("askonia"), 60, 3000, 100);'
            'system.addEntity(jumpPoint);',
        ),
        'custom:sindria_relay': Site(
            3207,
            '"sindria_relay", @, "comm_relay", "sindrian_diktat");',
            'sindria_relay.setCircularOrbitPointingDown('
            'system.getEntityById("askonia"), -60, 3000, 100);',
        ),
        'belt:star:3600': Site(
            3835, 'star, 150, 3600, 170, 200, 250, Terrain.ASTEROID_BELT, @);'
        ),
        'field:opis_debris_cloud': Site(
            5133,
            'Terrain.ASTEROID_FIELD, '
            'new AsteroidFieldParams(200f, 400f, 20, 30, 4f, 12f, @));',
            'opis_debris_cloud.setCircularOrbitPointingDown('
            'system.getEntityById("salus"), 45, 1100, 70);',
        ),
        'custom:salus_nav': Site(
            5830,
            '"askonia_nav_buoy", @, "nav_buoy", Factions.DIKTAT);',
            'salus_nav.setCircularOrbitPointingDown(a2, 110-60, 1400, 45);',
        ),
        'ring:a2:1800:110.0F': Site(
            6243,
            'a2, "misc", "rings_dust0", 256f, 1, Color.white, '
            '256f, 1800, 110f, Terrain.RING, @);',
        ),
        'ring:a2:2150:90.0F': Site(
            6631,
            'a2, "misc", "rings_ice0", 256f, 1, Color.white, '
            '256f, 2150, 90f, Terrain.RING, @);',
        ),
        'field:salusL4': Site(
            7490,
            'Terrain.ASTEROID_FIELD, '
            'new AsteroidFieldParams(400f, 600f, 20, 30, 4f, 16f, @));',
            'salusL4.setCircularOrbit(star, 230 + 60, 7500, 250);',
        ),
        'field:salusL5': Site(
            7846,
            'Terrain.ASTEROID_FIELD, '
            'new AsteroidFieldParams(400f, 600f, 20, 30, 4f, 16f, @));',
            'salusL5.setCircularOrbit(star, 230 - 60, 7500, 250);',
        ),
        'jump:jumpPoint2': Site(
            8139,
            '"salus_jump", @);',
            'jumpPoint2.setCircularOrbit(star, 230 - 60, 7500, 250);',
        ),
        'custom:askonia_gate': Site(
            8434,
            '"askonia_gate", @, "inactive_gate", null);',
            'askonia_gate.setCircularOrbit(star, 230-180, 7000, 230);',
        ),
        'custom:askonia_outer_array': Site(
            9303,
            '"askonia_sensor_array", @, "sensor_array_makeshift", Factions.DIKTAT);',
            'askonia_outer_array.setCircularOrbitPointingDown('
            'star, 150+180, 11000, 600);',
        ),
        'custom:station': Site(
            9904,
            '"diktat_cnc", @, "station_side02", "sindrian_diktat");',
            'station.setCircularOrbitPointingDown('
            'system.getEntityById("sindria"), 45, 300, 50);',
        ),
    },
    'Galatia.java': {
        'custom:ancyraStation': Site(
            3819,
            '"ancyra_station", @, "station_side00", Factions.HEGEMONY);',
            'ancyraStation.setCircularOrbitPointingDown(ancyra, 300, 350, 30);',
        ),
        'custom:relay': Site(
            6474,
            '"ancyra_relay", @, Entities.COMM_RELAY, Factions.HEGEMONY);',
            'relay.setCircularOrbitPointingDown(star, '
            'ancyra.getCircularOrbitAngle() - 60f, '
            'ancyra.getCircularOrbitRadius(), ancyra.getCircularOrbitPeriod());',
        ),
        'custom:galatiaAcademy': Site(
            7157,
            '"station_galatia_academy", @, "station_galatia", Factions.INDEPENDENT);',
            'galatiaAcademy.setCircularOrbitPointingDown(pontus, 30, 434, 55);',
        ),
        'custom:derinkuyuStation': Site(
            9811,
            '"derinkuyu_station", @, "station_mining00", Factions.PIRATES);',
            'derinkuyuStation.setCircularOrbitWithSpin(star, 135, '
            'beltOrbitRadius - 100f, 300f, 3f, 5f);',
        ),
        'custom:gate': Site(
            11569,
            '"galatia_gate", @, Entities.INACTIVE_GATE, null);',
            'gate.setCircularOrbit(star, 120, 4200, 400);',
        ),
        'jump:inner': Site(
            13393,
            '"galatia_jump_point_alpha", @);',
            'OrbitAPI orbit = Global.getFactory().createCircularOrbit(star, '
            'pontus.getCircularOrbitAngle() + 180f, '
            'pontus.getCircularOrbitRadius() + 1000f, pontus.getCircularOrbitPeriod());'
            'inner.setOrbit(orbit); inner.setStandardWormholeToHyperspaceVisual(); '
            'system.addEntity(inner);',
        ),
        'jump:fringe': Site(
            13965,
            '"galatia_jump_point_fringe", @);',
            'orbit = Global.getFactory().createCircularOrbit(star, 160, 11200, 600);'
            'fringe.setOrbit(orbit); fringe.setStandardWormholeToHyperspaceVisual(); '
            'system.addEntity(fringe);',
        ),
    },
    'TiaTaxet.java': {
        'belt:tia_star:3600': Site(
            3962, 'tia_star, 150, 3600, 170, 200, 250, Terrain.ASTEROID_BELT, @);'
        ),
        'field:tia_field1': Site(
            4312,
            'Terrain.ASTEROID_FIELD, '
            'new AsteroidFieldParams(500f, 700f, 30, 40, 4f, 16f, @));',
            'tia_field1.setCircularOrbit(tia_star, 180, 4500, 250);',
        ),
        'custom:abandoned_station1': Site(
            4572,
            '"abandoned_spacedock", @, "station_side00", "neutral");',
            'abandoned_station1.setCircularOrbitPointingDown('
            'system.getEntityById("tia"), 180, 4450, 250);',
        ),
        'jump:jumpPoint2': Site(
            7869,
            '"tia-taxet_jump", @);',
            'jumpPoint2.setCircularOrbit('
            'system.getEntityById("tia"), 270+60, 11500, 800);',
        ),
    },
}
RC8_AUTO_IDS = {'custom:salus_nav', 'custom:askonia_outer_array'}
CALL_PREFIXES = {
    'jump': 'JumpPointAPI {var} = Global.getFactory().createJumpPoint(',
    'custom': 'SectorEntityToken {var} = system.addCustomEntity(',
    'field': 'SectorEntityToken {var} = system.addTerrain(',
    'belt': 'system.addAsteroidBelt(',
    'ring': 'system.addRingBand(',
}
# 只分离注释、空白、引号字面量和源码 token；选中区间仍使用原始字节。
JAVA_TOKEN = re.compile(
    rb'(?P<trivia>\s+|//[^\r\n]*|/\*[\s\S]*?(?:\*/|\Z))'
    rb"""|"(?:\\[^\r\n]|[^"\\\r\n])*"|'(?:\\[^\r\n]|[^'\\\r\n])*'|[\w$]+|."""
)


class ReviewRequired(ValueError):
    """输入超出已核验的迁移范围。"""


def read_ledger(path: Path) -> dict[tuple[str, str], dict[str, str]]:
    expected = {
        ((SYSTEMS / name).as_posix(), anchor)
        for name, sites in SITES.items()
        for anchor in sites
    }
    rows: dict[tuple[str, str], dict[str, str]] = {}
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.reader(stream, delimiter='\t', strict=True)
        if next(reader, []) != COLUMNS:
            raise ReviewRequired('固定星系名称台账表头不匹配')
        for fields in reader:
            if len(fields) != len(COLUMNS):
                raise ReviewRequired(f'台账第 {reader.line_num} 行列数不匹配')
            row = dict[str, str](zip(COLUMNS, fields, strict=True))
            key = row['path'], row['anchor']
            if (
                key not in expected
                or key in rows
                or row['status'] != 'verified_trial_write'
            ):
                raise ReviewRequired(f'台账点位未核验或重复：{key}')
            rows[key] = row
    if missing := expected - rows.keys():
        raise ReviewRequired(f'台账缺少点位：{sorted(missing)}')
    return rows


def literal(name: str) -> bytes:
    # 此批没有 Java 转义；禁止引入转义、引号或控制字符。
    if not name or re.search(r'["\\\x00-\x1f\x7f]', name):
        raise ReviewRequired(f'不支持的名称字面量：{name!r}')
    return f'"{name}"'.encode('utf-8')


def java_tokens(source: bytes) -> list[re.Match[bytes]]:
    return [tok for tok in JAVA_TOKEN.finditer(source) if tok['trivia'] is None]


def values(source: str) -> list[bytes]:
    return [tok[0] for tok in java_tokens(source.encode('ascii'))]


def occurrences(tokens: list[bytes], fragment: list[bytes]) -> list[int]:
    return [
        i
        for i, tok in enumerate(tokens)
        if tok == fragment[0] and tokens[i : i + len(fragment)] == fragment
    ]


def generator_body(source: bytes, path: Path) -> list[re.Match[bytes]]:
    # 本批原版没有 Unicode 转义或文本块；两者会改变词法边界。
    if b'\\u' in source or b'"""' in source:
        raise ReviewRequired(f'{path}：发现未经核验的 Java 字面量语法')
    tokens = java_tokens(source)
    signature = values('public void generate(SectorAPI sector) {')
    starts = occurrences([tok[0] for tok in tokens], signature)
    if len(starts) == 1:
        start = starts[0] + len(signature)
        body = []
        depth = 1
        for tok in tokens[start:]:
            if tok[0] == b'}':
                depth -= 1
                if depth == 0:
                    return body
            if depth == 1:
                body.append(tok)
            if tok[0] == b'{':
                depth += 1
    raise ReviewRequired(f'{path}：generate(SectorAPI) 方法不唯一或边界不符')


def guarded_end(
    source: bytes, body: list[re.Match[bytes]], site: Site, row: dict[str, str]
) -> int:
    path, anchor = row['path'], row['anchor']
    offset = site.offset
    old = literal(row['rc9_en'])
    end = offset + len(old)
    if (
        source[offset:end] != old
        or row['rc9_line'] != str(source.count(b'\n', 0, offset) + 1)
        or row['old_en'] != row['rc9_en']
        or row['old_key'] != f'{path}#{old.decode("utf-8")}'
    ):
        raise ReviewRequired(f'{path} {anchor}：原名称或位置不符')

    kind, var, *_ = anchor.split(':')
    prefix = values(CALL_PREFIXES[kind].format(var=var))
    args = values(site.arguments)
    name_arg = args.index(b'@')
    rc9_id = args[0].decode('ascii') if kind in ('jump', 'custom') else ''
    rc8_id = 'null' if anchor in RC8_AUTO_IDS else rc9_id
    if (row['id_rc8'], row['id_rc9']) != (rc8_id, rc9_id):
        raise ReviewRequired(f'{path} {anchor}：实体 ID 不符')

    # 有变量的调用以声明为锚点；带和环以名称前的调用参数为锚点。
    # 两者都不靠查找同名字符串来选点。
    anchor_tokens = prefix + (args[:name_arg] if kind in ('belt', 'ring') else [])
    code = [tok[0] for tok in body]
    starts = occurrences(code, anchor_tokens)
    if len(starts) != 1:
        raise ReviewRequired(f'{path} {anchor}：Java 调用锚点不唯一或缺失')
    start = starts[0]
    args[name_arg] = old
    expected = prefix + args
    call_end = start + len(expected)
    if code[start:call_end] != expected or body[
        start + len(prefix) + name_arg
    ].span() != (offset, end):
        raise ReviewRequired(f'{path} {anchor}：Java 调用参数或名称区间不符')
    # L4 等点位的轨道设置前还有少量其他顶层语句。
    if (
        site.follow
        and len(occurrences(code[call_end : call_end + 96], values(site.follow))) != 1
    ):
        raise ReviewRequired(f'{path} {anchor}：轨道或注册上下文不符')
    return end


def check_disjoint(other: Path, path: Path) -> None:
    """拒绝按 Windows 大小写规则重叠的文件或父路径。"""
    current = other
    for part in path.parts:
        matches = [p for p in current.iterdir() if p.name.casefold() == part.casefold()]
        if not matches:
            return
        current = matches[0]
        if (
            len(matches) != 1
            or not current.is_dir()
            or current.is_symlink()
            or current.is_junction()
        ):
            break
    raise ReviewRequired(f'与 v6 非规则 overlay 路径冲突：{current}')


def materialize(
    rc9: Path,
    output: Path,
    *,
    verified_overlay: Path | None = None,
    v6_overlay: Path | None = None,
) -> int:
    output = output.resolve()
    for root in (REPO, rc9, verified_overlay, v6_overlay):
        if root is not None:
            root = root.resolve()
            if output.is_relative_to(root) or root.is_relative_to(output):
                raise ReviewRequired('输出必须在仓库与所有输入目录之外')

    rows = read_ledger(LEDGER)
    files = {}
    report = []
    for name, sites in SITES.items():
        path = SYSTEMS / name
        if v6_overlay is not None:
            check_disjoint(v6_overlay, path)
        source = (rc9 / path).read_bytes()
        body = generator_body(source, path)
        parts = []
        cursor = 0
        for anchor, site in sorted(sites.items(), key=lambda pair: pair[1].offset):
            offset = site.offset
            row = rows[path.as_posix(), anchor]
            end = guarded_end(source, body, site, row)
            if offset < cursor:
                raise ReviewRequired(f'{path} {anchor}：名称区间重叠')
            parts.extend((source[cursor:offset], literal(row['trial_zh'])))
            cursor = end
            report.append(['java', path.as_posix(), row['old_key'], 'verified_write'])
        result = b''.join([*parts, source[cursor:]])
        if (
            verified_overlay is not None
            and result != (verified_overlay / path).read_bytes()
        ):
            raise ReviewRequired(f'{path}：结果与已核验的试写产物不符')
        files[path] = result

    # 全部通过校验后才创建输出；不覆盖已有的 overlay。
    output.mkdir(exist_ok=False)
    for path, result in files.items():
        target = output / 'overlay' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(result)
        if target.read_bytes() != result:
            raise ReviewRequired(f'{path}：写入后回读不一致')
    (output / 'result.json').write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
        newline='\n',
    )
    return len(report)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rc9', type=Path, help='RC9 原版 starsector-core 目录')
    parser.add_argument('output', type=Path, help='仓库外尚不存在的隔离目录')
    parser.add_argument(
        '--verified-overlay', type=Path, help='已核验试写的 overlay 目录'
    )
    parser.add_argument(
        '--v6-overlay', type=Path, help='用于检查路径冲突的 v6 overlay 目录'
    )
    args = parser.parse_args()
    try:
        count = materialize(
            args.rc9,
            args.output,
            verified_overlay=args.verified_overlay,
            v6_overlay=args.v6_overlay,
        )
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'停止生成：{exc}\n')
    print(f'已生成并回读 {count} 处固定星系名称：{args.output / "overlay"}')


if __name__ == '__main__':
    main()

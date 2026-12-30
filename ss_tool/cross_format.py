"""在 Jar 与非 Jar 之间传递联审所需的快照词条和写入计划。"""

from pathlib import Path

from para_tranz import arc_unrest
from para_tranz.utils.util import String
from ss_tool import text_rules, unidentified_vessel
from ss_tool.snapshots import read_entries


def fallback_keys(
    snapshot: Path, name: str, entries: dict[str, String]
) -> frozenset[str]:
    arc = None
    if Path(name) == Path(arc_unrest.RULES):
        api = snapshot / arc_unrest.API
        if api.exists():
            arc = read_entries(api).get(arc_unrest.ARC_UNREST)
    return text_rules.fallback_keys(name, entries, arc_jar=arc)


def prepare_jar_inputs(snapshot: Path, writes: Path) -> dict[str, String] | None:
    """含非 Jar 文本时，提供舰船名谓词和 ARC 动乱脚本供 Jar 校验。"""
    if not (snapshot / 'data').exists():
        return None
    entries = read_entries(snapshot / unidentified_vessel.SNAPSHOT)
    (writes / unidentified_vessel.PLAN).write_text(
        unidentified_vessel.predicate(entries), encoding='utf-8'
    )
    return read_entries(snapshot / arc_unrest.RULES)


def prepare_stock_plan(snapshot: Path, game: Path, writes: Path) -> None:
    """纯 Jar 快照配套未汉化的原版 CSV，构建前核实英文谓词。"""
    if (snapshot / 'data').exists():
        return
    english = unidentified_vessel.ENGLISH.lower()
    unidentified_vessel.verify(
        game / 'starsector-core' / unidentified_vessel.PATH, english
    )
    (writes / unidentified_vessel.PLAN).write_text(english, encoding='utf-8')

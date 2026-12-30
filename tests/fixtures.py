"""临时仓库使用与正式仓库相同的排除规则。"""

from pathlib import Path

from ss_tool.exclusions import load_exclusions
from ss_tool.paths import REPO_ROOT, RepoPaths


def copy_exclusions(repo: Path) -> dict[str, frozenset[str]]:
    target = RepoPaths(repo).exclusions
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(RepoPaths(REPO_ROOT).exclusions.read_bytes())
    return load_exclusions(target)

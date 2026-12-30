"""扫描工程自身的 Python 模块，不执行待审计代码。"""

import ast
import unittest
from graphlib import TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def imports(path: Path):
    package = '.'.join(path.parent.relative_to(ROOT).parts)
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    # ast.walk 也覆盖函数体内的延迟导入。
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name('.' * node.level + (node.module or ''), package)
            yield base
            for alias in node.names:
                yield f'{base}.{alias.name}'
        elif (
            isinstance(node, ast.Call)
            and ast.unparse(node.func)
            in ('importlib.import_module', 'import_module', '__import__')
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            yield resolve_name(node.args[0].value, package)


def dependency_graph() -> dict[str, set[str]]:
    graph = {}
    for root in ('para_tranz', 'ss_tool'):
        for path in (ROOT / root).rglob('*.py'):
            if path.is_relative_to(ROOT / 'para_tranz/json_loader/alexson'):
                continue  # 独立维护的子模块
            name = '.'.join(path.relative_to(ROOT).with_suffix('').parts)
            graph[name.removesuffix('.__init__')] = set(imports(path))
    return graph


class DependencyBoundariesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = dependency_graph()

    def test_parsers_do_not_import_orchestration(self):
        for name, deps in self.graph.items():
            if name.split('.')[0] == 'para_tranz':
                self.assertFalse(
                    {d for d in deps if d.split('.')[0] == 'ss_tool'}, name
                )

    def test_ss_tool_is_acyclic(self):
        modules = {name for name in self.graph if name.split('.')[0] == 'ss_tool'}
        graph = {name: self.graph[name] & modules for name in modules}
        TopologicalSorter(graph).prepare()  # 有环时 CycleError 列出整条依赖链。

    def test_offline_dependencies(self):
        forbidden = {
            'ss_tool.download_credentials',
            'ss_tool.entries',
            'para_tranz.utils.paratranz_api',
            'urllib.request',
            'http.client',
            'socket',
            'requests',
            'httpx',
            'aiohttp',
        }
        pending = {
            'ss_tool.migration',
            'ss_tool.snapshots',
            'ss_tool.texts',
            'ss_tool.jars',
            'ss_tool.review_groups',
            'para_tranz.config',
        }
        visited = set()
        while pending:
            name = pending.pop()
            visited.add(name)
            deps = self.graph[name]
            for dep in deps:
                self.assertFalse(
                    any(dep == f or dep.startswith(f + '.') for f in forbidden),
                    f'{name} → {dep}',
                )
            pending.update((deps & self.graph.keys()) - visited)

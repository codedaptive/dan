"""Check the three W3a package boundaries without executing the v1 program."""
import ast
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import pytest

from dan.layers_imports import imports


ROOT = Path(__file__).resolve().parents[2]
PACKAGES = {"codeteam2": ROOT / "v2/codeteam2", "dan.team": ROOT / "lib/dan/team",
            "dan.lists": ROOT / "lib/dan/lists"}


def package_graph(sources):
    graph = {name: set() for name in PACKAGES}
    for module, (package, source) in sources.items():
        owner = next(key for key in graph if module == key or module.startswith(key + "."))
        for _, target, dynamic in imports(ast.parse(source, filename=module), package, sources):
            if dynamic:
                assert owner == "codeteam2", (module, target)
            for other in graph:
                if other != owner and (target == other or target.startswith(other + ".")):
                    graph[owner].add(other)
    return graph


def test_team_graph():
    sources = {}
    for name, root in PACKAGES.items():
        assert (root / "__init__.py").is_file()
        for path in root.rglob("*.py"):
            module = name + "." + ".".join(path.relative_to(root).with_suffix("").parts)
            sources[module.removesuffix(".__init__")] = module.rpartition(".")[0], path.read_text()
    graph = package_graph(sources)
    assert graph["codeteam2"] == {"dan.team", "dan.lists"}
    assert not graph["dan.team"]
    assert not any(path.exists() for path in (PACKAGES["codeteam2"] / "team", PACKAGES["codeteam2"] / "lists"))
    tuple(TopologicalSorter(graph).static_order())


def test_graph_catches_lazy_return_edge():
    graph = package_graph({
        "codeteam2.patrol.check": ("codeteam2.patrol", "from dan.lists import report"),
        "dan.lists.report": ("dan.lists", "from ..team import seats"),
        "dan.team.seats": ("dan.team", "def launch():\n    from codeteam2 import scheduler"),
    })
    with pytest.raises(CycleError):
        tuple(TopologicalSorter(graph).static_order())

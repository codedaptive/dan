# codechi:test rit
"""Check the team, list and patrol boundaries without executing the v1 program."""
import ast
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import pytest
from dan.layers_imports import imports

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = {"codeteam2": ROOT / "v2/codeteam2", "dan.team": ROOT / "lib/dan/team",
            "dan.lists": ROOT / "lib/dan/lists", "dan.patrol": ROOT / "lib/dan/patrol",
            "dan.scheduler": ROOT / "lib/dan/scheduler", "dan.deck": ROOT / "lib/dan/deck",
            "dan.cli": ROOT / "lib/dan/cli", "dan.plugin": ROOT / "lib/dan/plugin", "dan.screen": ROOT / "lib/dan/screen"}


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
    assert graph["codeteam2"] == {"dan.scheduler", "dan.team", "dan.cli", "dan.plugin", "dan.deck", "dan.screen"}
    assert graph["dan.cli"] == {"dan.scheduler", "dan.team", "dan.lists", "dan.patrol"}
    assert graph["dan.deck"] == {"dan.team", "dan.lists"}
    assert graph["dan.plugin"] == {"dan.team"}
    assert not graph["dan.screen"]
    assert graph["dan.scheduler"] == {"dan.team", "dan.lists", "dan.patrol"}
    assert graph["dan.patrol"] == {"dan.team", "dan.lists"}
    assert graph["dan.lists"] == {"dan.team"}
    assert not graph["dan.team"]
    for old in ("team", "lists", "patrol", "scheduler", "cli", "deck", "plugin", "screen"):
        assert not list((PACKAGES["codeteam2"] / old).rglob("*.py"))
    tuple(TopologicalSorter(graph).static_order())


def test_graph_catches_lazy_return_edge():
    graph = package_graph({
        "codeteam2.patrol.check": ("codeteam2.patrol", "from dan.lists import report"),
        "dan.lists.report": ("dan.lists", "from ..team import seats"),
        "dan.team.seats": ("dan.team", "def launch():\n    from codeteam2 import scheduler"),
    })
    with pytest.raises(CycleError):
        tuple(TopologicalSorter(graph).static_order())

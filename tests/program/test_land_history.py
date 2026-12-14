"""Resolve the history names used by both exec sections and host-bound sections of land."""
import ast

import pytest
from child_process import launch  # noqa: F401
from entry_team import ROOT


def _history_names(tree):
    aliases = {"codeteam_jj"}

    def history(node):
        return (isinstance(node, ast.Name) and node.id in aliases
                or isinstance(node, ast.Attribute) and node.attr == "codeteam_jj")

    def bind(target, value):
        if isinstance(target, ast.Name) and history(value):
            aliases.add(target.id)
        if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple):
            for left, right in zip(target.elts, value.elts):
                bind(left, right)

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                bind(target, node.value)
    return {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute) and history(node.value)}


@pytest.mark.program
def test_land_history_names(launch):  # noqa: F811
    entry = ROOT / "bin/codeteam-land"
    paths = [entry, *entry.with_name("land_v55").rglob("*.py")]
    names = set().union(*(_history_names(ast.parse(path.read_bytes(), filename=str(path))) for path in paths))
    assert {"_try_exclusive", "save_paths", "uncovered_paths", "JjError", "join"} <= names
    result = launch("-c", """
import json, runpy, sys
flow = runpy.run_path(sys.argv[1])["codeteam_jj"]
for name in json.load(sys.stdin):
    getattr(flow, name)
""", entry, event=sorted(names))
    assert result.returncode == 0, result.stderr

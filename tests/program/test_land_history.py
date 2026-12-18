# codechi:test rit
"""Resolve the history operations read by landing packages and J6."""
import ast

import pytest
from dan.program.landing import open_landing
from entry_team import ROOT


def _history_names(tree):
    aliases = {"codeteam_jj"}

    def history(node):
        return (isinstance(node, ast.Name) and node.id in aliases
                or isinstance(node, ast.Attribute) and node.attr in {"codeteam_jj", "workflow", "history"})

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
def test_land_history_names(monkeypatch):  # noqa: F811
    entry = ROOT / "bin/codeteam-land"
    paths = [entry, *(ROOT / "lib/dan/landing").rglob("*.py")]
    names = set().union(*(_history_names(ast.parse(path.read_bytes(), filename=str(path))) for path in paths))
    assert {"_try_exclusive", "uncovered_paths", "JjError", "join"} <= names
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/isolated-agent")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    flow = open_landing(entry.parent).history
    assert not names.difference(dir(flow))

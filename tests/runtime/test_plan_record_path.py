import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec = importlib.util.spec_from_file_location(
        "plan_record_path", ROOT / "bin" / "land_v55" / "session" / "plan_record_path.py",
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace()
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("tree", "expected"),
    [
        ("/w/t", "/w/t/.test-record-preflight-plan.jsonl"),
        ("/another/worktree", "/another/worktree/.test-record-preflight-plan.jsonl"),
    ],
)
def test_record_path_is_inside_tree(module, tree, expected):
    assert module.plan_record_path(tree) == expected

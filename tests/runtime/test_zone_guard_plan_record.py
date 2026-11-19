import importlib.util
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[2] / "share/claude-hooks"


@pytest.fixture
def guard(monkeypatch):
    monkeypatch.syspath_prepend(str(HOOKS))
    spec = importlib.util.spec_from_file_location("guard_plan_record_test", HOOKS / "zone-guard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "protected", lambda path: True)
    monkeypatch.setattr(module, "lane_copy", lambda path: True)
    monkeypatch.setattr(module, "in_lane_scratch", lambda path: False)
    monkeypatch.setattr(module, "repo_rel", lambda path: path.removeprefix("/repo/"))
    monkeypatch.setattr(module, "lane_rule", lambda: None)
    monkeypatch.setattr(module, "refused_by", lambda rel, rule: "outside lane")
    monkeypatch.setattr(module, "untracked_root_file", lambda path: False)
    return module


def test_top_plan_record_is_own_even_when_not_untracked(guard):
    assert guard.classify("/repo/.test-record-preflight-plan.jsonl") == "own"


def test_hex_record_is_own_even_when_not_untracked(guard):
    assert guard.classify("/repo/.test-record-0a1b.json") == "own"


@pytest.mark.parametrize("name", [
    "sub/.test-record-preflight-plan.jsonl",
    ".test-record-preflight-plan.json",
    ".test-record-preflight-plan.jsonl.bak",
])
def test_nested_and_lookalike_plan_records_are_not_own(guard, name):
    assert guard.classify("/repo/" + name) == "outside"

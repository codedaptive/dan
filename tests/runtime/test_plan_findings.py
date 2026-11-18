import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def findings():
    spec = importlib.util.spec_from_file_location(
        "plan_findings", ROOT / "bin/land_v55/session/plan_findings.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace()
    spec.loader.exec_module(module)
    return module.plan_findings


MISSING = {"kind": "missing-plan", "where": "/tree", "what": "Reason: missing-plan no preflight-lookup plan is recorded for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}
X = {"kind": "unplanned-file", "where": "x", "what": "Reason: unplanned-file x changed but is not in the preflight-lookup plan for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}
Y = {"kind": "unplanned-file", "where": "y", "what": "Reason: unplanned-file y changed but is not in the preflight-lookup plan for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}


@pytest.mark.parametrize("changed", [["x"], []])
def test_missing_plan_always_produces_one_finding(findings, changed):
    assert findings(changed, None, "/tree") == [MISSING]


def test_all_files_planned(findings):
    assert findings(["x", "y"], {"x", "y"}, "/tree") == []


def test_unplanned_files_preserve_changed_order(findings):
    assert findings(["y", "planned", "x"], {"planned"}, "/tree") == [Y, X]


def test_duplicate_changed_files_produce_one_finding(findings):
    assert findings(["./x", "x", "y", "x"], set(), "/tree") == [X, Y]


def test_relative_paths_normalize_on_both_sides(findings):
    assert findings(["./x", "a//b.py"], {"x", "./a/b.py"}, "/tree") == []


def test_absolute_paths_under_tree_normalize_on_both_sides(findings):
    assert findings(["/tree/x", "y"], {"x", "/tree/./y"}, "/tree") == []


def test_planned_directory_does_not_cover_child(findings):
    assert findings(["dir/x"], {"dir"}, "/tree") == [{"kind": "unplanned-file", "where": "dir/x", "what": "Reason: unplanned-file dir/x changed but is not in the preflight-lookup plan for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}]

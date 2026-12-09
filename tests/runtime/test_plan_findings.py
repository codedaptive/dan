from types import SimpleNamespace

import pytest


@pytest.fixture
def findings(load_session_module):
    return load_session_module("plan_findings", SimpleNamespace()).plan_findings


@pytest.mark.parametrize(
    ("changed", "planned", "root_files", "expected", "receipts"),
    [
        pytest.param(["x"], None, [], [("missing-plan", "/tree")], set(), id="missing-plan-with-changes"),
        pytest.param([], None, [], [("missing-plan", "/tree")], set(), id="missing-plan-no-changes"),
        pytest.param(["x", "y"], {"x", "y"}, [], [], set(), id="all-planned"),
        pytest.param(["y", "planned", "x"], {"planned"}, [], [("unplanned-file", "y"), ("unplanned-file", "x")], set(), id="changed-order"),
        pytest.param(["./x", "x", "y", "x"], set(), [], [("unplanned-file", "x"), ("unplanned-file", "y")], set(), id="duplicates"),
        pytest.param(["./x", "a//b.py"], {"x", "./a/b.py"}, [], [], set(), id="relative-paths"),
        pytest.param(["/tree/x", "y"], {"x", "/tree/./y"}, [], [], set(), id="absolute-paths"),
        pytest.param(["dir/x"], {"dir"}, [], [("unplanned-file", "dir/x")], set(), id="directory-not-child"),
        pytest.param(["validation/jin/check-unit.json", "y"], set(), ["Cargo.toml", "jin.toml", "validation"],
                     [("unplanned-file", "y")], {"/tree/validation/jin/./check-unit.json"}, id="jin-team"),
        pytest.param(["validation/jin/check-unit.json", "y"], set(), ["jin.toml"],
                     [("unplanned-file", "validation/jin/check-unit.json"), ("unplanned-file", "y")], set(), id="jin-unproven"),
        pytest.param(["validation/jin/check-unit.json", "y"], set(), ["Cargo.toml", "validation"],
                     [("unplanned-file", "validation/jin/check-unit.json"), ("unplanned-file", "y")], set(), id="non-jin-team"),
    ],
)
def test_plan_findings(findings, changed, planned, root_files, expected, receipts):
    result = findings(changed, planned, "/tree", root_files, receipts)
    assert [(item["kind"], item["where"]) for item in result] == expected
    if changed == ["dir/x"] and planned == {"dir"}:
        assert result == [{"kind": "unplanned-file", "where": "dir/x", "what": "Reason: unplanned-file dir/x changed but is not in the preflight-lookup plan for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}]
    for item in result:
        assert item["what"].startswith(f"Reason: {item['kind']} ")
        assert item["kind"] in item["what"]
        assert item["where"] in item["what"]
        assert "codeteam preflight-lookup <every file the request changes> -p /tree" in item["what"]
        assert "plan-check" in item["what"]

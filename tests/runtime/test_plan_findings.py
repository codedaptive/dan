from types import SimpleNamespace

import pytest


@pytest.fixture
def findings(load_session_module):
    return load_session_module("plan_findings", SimpleNamespace()).plan_findings


@pytest.mark.parametrize(
    ("changed", "planned", "root_files", "expected"),
    [
        pytest.param(["x"], None, [], [("missing-plan", "/tree")], id="missing-plan-with-changes"),
        pytest.param([], None, [], [("missing-plan", "/tree")], id="missing-plan-no-changes"),
        pytest.param(["x", "y"], {"x", "y"}, [], [], id="all-planned"),
        pytest.param(["y", "planned", "x"], {"planned"}, [], [("unplanned-file", "y"), ("unplanned-file", "x")], id="changed-order"),
        pytest.param(["./x", "x", "y", "x"], set(), [], [("unplanned-file", "x"), ("unplanned-file", "y")], id="duplicates"),
        pytest.param(["./x", "a//b.py"], {"x", "./a/b.py"}, [], [], id="relative-paths"),
        pytest.param(["/tree/x", "y"], {"x", "/tree/./y"}, [], [], id="absolute-paths"),
        pytest.param(["dir/x"], {"dir"}, [], [("unplanned-file", "dir/x")], id="directory-not-child"),
        pytest.param(["validation/tensile/check-unit.json", "y"], set(), ["Cargo.toml", "tensile.toml", "validation"],
                     [("unplanned-file", "y")], id="tensile-team"),
        pytest.param(["validation/tensile/check-unit.json", "y"], set(), ["Cargo.toml", "validation"],
                     [("unplanned-file", "validation/tensile/check-unit.json"), ("unplanned-file", "y")], id="non-tensile-team"),
    ],
)
def test_plan_findings(findings, changed, planned, root_files, expected):
    result = findings(changed, planned, "/tree", root_files)
    assert [(item["kind"], item["where"]) for item in result] == expected
    if changed == ["dir/x"] and planned == {"dir"}:
        assert result == [{"kind": "unplanned-file", "where": "dir/x", "what": "Reason: unplanned-file dir/x changed but is not in the preflight-lookup plan for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}]
    for item in result:
        assert item["what"].startswith(f"Reason: {item['kind']} ")
        assert item["kind"] in item["what"]
        assert item["where"] in item["what"]
        assert "codeteam preflight-lookup <every file the request changes> -p /tree" in item["what"]
        assert "plan-check" in item["what"]

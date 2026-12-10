from types import SimpleNamespace

import pytest


@pytest.fixture
def findings(load_session_module):
    receipt_path = load_session_module("receipt_path", SimpleNamespace()).receipt_path
    return load_session_module("plan_findings", SimpleNamespace(receipt_path=receipt_path)).plan_findings


@pytest.mark.parametrize(
    ("changed", "planned", "expected"),
    [
        pytest.param(["x"], None, [("missing-plan", "/tree")], id="missing-plan-with-changes"),
        pytest.param([], None, [("missing-plan", "/tree")], id="missing-plan-no-changes"),
        pytest.param(["x", "y"], {"x", "y"}, [], id="all-planned"),
        pytest.param(["y", "planned", "x"], {"planned"}, [("unplanned-file", "y"), ("unplanned-file", "x")], id="changed-order"),
        pytest.param(["./x", "x", "y", "x"], set(), [("unplanned-file", "x"), ("unplanned-file", "y")], id="duplicates"),
        pytest.param(["./x", "a//b.py"], {"x", "./a/b.py"}, [], id="relative-paths"),
        pytest.param(["/tree/x", "y"], {"x", "/tree/./y"}, [], id="absolute-paths"),
        pytest.param(["dir/x"], {"dir"}, [("unplanned-file", "dir/x")], id="directory-not-child"),
        pytest.param(["validation/jin/check-unit.json", "y"], set(), [("unplanned-file", "y")], id="jin-unproven"),
        pytest.param(["validation/jin/tests-runtime/0123456789abcdef.json", "validation/jin/tests-runtime/fedcba9876543210.json", "y"],
                     set(), [("unplanned-file", "y")], id="renamed-receipt"),
        pytest.param([".jin/state", "y"], set(), [("unplanned-file", "y")], id="jin-state"),
        pytest.param(["sub/validation/jin/c/0123456789abcdef.json", "sub/.jin/x", "y"],
                     set(), [("unplanned-file", "sub/validation/jin/c/0123456789abcdef.json"),
                             ("unplanned-file", "sub/.jin/x"), ("unplanned-file", "y")], id="nested-is-code"),
        pytest.param(["/tree/validation/jin/c/a.json"], set(), [], id="absolute-receipt"),
    ],
)
def test_plan_findings(findings, changed, planned, expected):
    result = findings(changed, planned, "/tree")
    assert [(item["kind"], item["where"]) for item in result] == expected
    if changed == ["dir/x"] and planned == {"dir"}:
        assert result == [{"kind": "unplanned-file", "where": "dir/x", "what": "Reason: unplanned-file dir/x changed but is not in the preflight-lookup plan for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}]
    for item in result:
        assert item["what"].startswith(f"Reason: {item['kind']} ")
        assert item["kind"] in item["what"]
        assert item["where"] in item["what"]
        assert "codeteam preflight-lookup <every file the request changes> -p /tree" in item["what"]
        assert "plan-check" in item["what"]

import pytest

from zone_tool.ccjin_checks import ccjin_test


@pytest.mark.parametrize("case,verdict,answered,expected_rc,expected_made", [
    pytest.param("order", "unproven", False, 0, True, id="type-first"),
    pytest.param("type-fails", "unproven", False, 1, False, id="type-failure-stops"),
    pytest.param("command-failed", "failed", False, 0, True, id="failed-command-whole"),
    pytest.param("answered", "proven", True, 0, False, id="receipt-free"),
    pytest.param("empty", "unproven", True, 2, False, id="no-checks"),
    pytest.param("other-level", "unproven", True, 0, False, id="checks-at-other-levels"),
])
def test_ccjin_test(case, verdict, answered, expected_rc, expected_made, capsys):
    checks = [
        {"id": "pkg-test", "kind": "test", "level": "unit", "covers": ["pkg/"],
         "verdict": "unproven", "answered": False},
        {"id": "pkg-type", "kind": "command", "level": "unit", "covers": ["pkg/"],
         "verdict": verdict, "answered": answered},
    ] if case != "empty" else []
    calls = []

    def call(root, words):
        calls.append(list(words))
        verb = words[0]
        selected = [check for check in checks if check["id"] in words]
        failed = case == "type-fails" and any(c["id"] == "pkg-type" for c in selected)
        result = [dict(c, verdict="failed" if failed else "proven", answered=answered) for c in selected]
        shown = [] if case == "other-level" and "--level" in words else checks
        return {"verb": verb, "commit": None, "checks": result if verb == "run" else shown,
                "problems": [], "partial": "--failed" in words, "exit": int(failed), "next": ""}

    assert ccjin_test("/team", "pkg", "unit", call, {}) == (expected_rc, expected_made)
    runs = [words for words in calls if words[0] == "run"]
    if case in ("empty", "other-level"):
        assert not runs
        out = capsys.readouterr().out
        assert ("jin.toml" in out) == (case == "empty")
        assert ("test-one: pkg: no tests" in out) == (case == "other-level")
    else:
        assert "pkg-type" in runs[0]
        assert "pkg-test" not in runs[0]
        assert all("--failed" not in words for words in runs if "pkg-type" in words)
        if case == "type-fails":
            assert len(runs) == 1
        else:
            assert any("pkg-test" in words for words in runs[1:])

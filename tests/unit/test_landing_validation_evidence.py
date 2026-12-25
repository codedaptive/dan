# codechi:test zit
"""What counts as a passing validation."""

from dan.landing.validation.history import stage6_passed

C = "0123456789abcdef"


def row(commit=C, result="pass", tests=None):
    return {"time": "now", "commit": commit, "result": result, "seconds": 1,
            "tests": tests if tests is not None else [{"name": "suite", "result": "pass", "seconds": 1}]}


def test_stage6_passed():
    cases = [
        ("latest_pass", [row(result="fail"), row(commit="other"), row()], True),
        ("latest_fail", [row(), row(commit="other"), row(result="fail")], False),
        ("missing_commit", [row(commit="other")], False),
    ]
    for result in ("fail", "hung", "error"):
        cases.append((f"test_{result}", [row(tests=[{"name": "one", "result": "pass"},
                                                     {"name": "two", "result": result}])], False))
        cases.append((f"run_{result}", [row(result=result)], False))
    failed = []
    for row_id, rows, expected in cases:
        try:
            assert stage6_passed(rows, C) is expected
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"  FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"

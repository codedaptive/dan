import json

import pytest


@pytest.mark.parametrize(
    "history,scenario,committed_planned,untracked_planned,expected_exit,expected_unplanned",
    [
        ("ccwuji", "normal", [], [], 1, {"committed.txt", "working.txt", "new.txt"}),
        (None, "normal", [], [], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("ccwuji", "normal", ["café.txt"], ["naïve.txt"], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("git", "normal", [], [], 2, None),
        ("jj", "normal", [], [], 2, None),
        ("ccwuji", "rewritten", ["committed.txt"], [], 0, set()),
        ("ccwuji", "missing-base", [], [], 2, None),
        ("ccwuji", "invalid-base", [], [], 2, None),
    ],
    ids=["ccwuji", "absent", "ccwuji-non-ascii", "invalid-history", "jj-history", "rewritten-zone", "missing-base", "invalid-base"],
)
def test_plan_check_history(plan_check_sandbox, history, scenario, committed_planned, untracked_planned, expected_exit,
                            expected_unplanned):
    tree = plan_check_sandbox.tree
    run = plan_check_sandbox.run
    run("git", "init", "-b", "zone/cli")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    for name in ["planned.txt", "committed.txt", "working.txt", *committed_planned]:
        (tree / name).write_text("base\n")
    run("git", "add", ".")
    run("git", "commit", "-m", "base")
    if scenario == "rewritten":
        (tree / "other.txt").write_text("zone at cut\n")
        run("git", "add", "other.txt")
        run("git", "commit", "-m", "zone at cut")
    base = run("git", "rev-parse", "HEAD")
    run("git", "switch", "-c", "request")
    for name in ["planned.txt", "committed.txt", *committed_planned]:
        (tree / name).write_text("changed\n")
    run("git", "add", "planned.txt", "committed.txt", *committed_planned)
    run("git", "commit", "-m", "request change")
    if scenario == "rewritten":
        run("git", "switch", "-c", "rewritten", f"{base}^")
        (tree / "rewritten.txt").write_text("rewritten zone\n")
        run("git", "add", "rewritten.txt")
        run("git", "commit", "-m", "rewrite zone")
        run("git", "branch", "-f", "zone/cli", "HEAD")
        run("git", "switch", "request")
    else:
        (tree / "working.txt").write_text("changed\n")
        (tree / "new.txt").write_text("untracked\n")
    for name in untracked_planned:
        (tree / name).write_text("untracked\n")
    record = {"zone": "cli"}
    if scenario != "missing-base":
        record["base"] = "zone/cli" if scenario == "invalid-base" else base
    result, team = plan_check_sandbox.plan_check(
        ["planned.txt", *committed_planned, *untracked_planned], record,
        f'history = "{history}"\n' if history is not None else "",
    )
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    if expected_exit == 2:
        lines = result.stderr.splitlines()
        assert len(lines) == 1 and lines[0].startswith("plan-check: ")
        assert ("history" if history in ("git", "jj") else "base") in lines[0]
        assert "Traceback" not in result.stderr
        assert not (team / "land/findings").exists()
    else:
        assert {line.removeprefix("unplanned-file ").split(":", 1)[0]
                for line in result.stdout.splitlines() if line.startswith("unplanned-file ")} == expected_unplanned
        findings = team / "land/findings/job.json"
        if expected_exit == 1:
            items = json.loads(findings.read_text())
            assert len(items) == len(expected_unplanned)
            assert {item["where"] for item in items} == expected_unplanned
            assert all(item["where"] not in ["planned.txt", *committed_planned, *untracked_planned] for item in items)
            assert all(item["by"] == "plan-check" and item["kind"] == "unplanned-file" and item["state"] == "refused"
                       for item in items)
        else:
            assert not findings.exists()

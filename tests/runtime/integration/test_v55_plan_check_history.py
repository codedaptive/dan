import pytest


@pytest.mark.parametrize(
    "history,committed_planned,untracked_planned,expected_exit,expected_unplanned",
    [
        ("ccwuji", [], [], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("jj", [], [], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("ccwuji", ["café.txt"], ["naïve.txt"], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("git", [], [], 2, None),
    ],
    ids=["ccwuji", "jj", "ccwuji-non-ascii", "invalid-history"],
)
def test_plan_check_history(plan_check_sandbox, history, committed_planned, untracked_planned, expected_exit,
                            expected_unplanned):
    tree = plan_check_sandbox.tree
    run = plan_check_sandbox.run
    if history != "jj":
        run("git", "init", "-b", "zone/cli")
    else:
        run("jj", "git", "init")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    for name in ["planned.txt", "committed.txt", "working.txt", *committed_planned]:
        (tree / name).write_text("base\n")
    if history != "jj":
        run("git", "add", ".")
        run("git", "commit", "-m", "base")
        run("git", "switch", "-c", "request")
    else:
        run("jj", "commit", "-m", "base")
        run("jj", "bookmark", "create", "base", "-r", "@-")
    for name in ["planned.txt", "committed.txt", *committed_planned]:
        (tree / name).write_text("changed\n")
    if history != "jj":
        run("git", "add", "planned.txt", "committed.txt", *committed_planned)
        run("git", "commit", "-m", "request change")
    else:
        run("jj", "commit", "-m", "request change")
    (tree / "working.txt").write_text("changed\n")
    (tree / "new.txt").write_text("untracked\n")
    for name in untracked_planned:
        (tree / name).write_text("untracked\n")
    record = {"zone": "cli"}
    if history == "jj":
        record["bookmark"] = "base"
    result, team = plan_check_sandbox.plan_check(
        ["planned.txt", *committed_planned, *untracked_planned], record,
        f'history = "{history}"\n' if history != "jj" else "",
    )
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    if expected_exit == 2:
        assert any(line.startswith("plan-check: ") and "history" in line for line in result.stderr.splitlines())
        assert "Traceback" not in result.stderr
        assert not (team / "land/findings").exists()
    else:
        assert {line.removeprefix("unplanned-file ").split(":", 1)[0]
                for line in result.stdout.splitlines() if line.startswith("unplanned-file ")} == expected_unplanned

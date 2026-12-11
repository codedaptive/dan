import json
import shutil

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
        (f'history = "{history}"\n' if history is not None else "") + '[[lanes]]\nname = "cli"\npath = "."\n',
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


@pytest.mark.parametrize("changed, renamed_from, expected_exit, outside", [
    pytest.param("cli/x.txt", None, 0, False, id="inside"),
    pytest.param("other/x.txt", None, 1, True, id="outside"),
    pytest.param("cli/renamed.txt", "other/x.txt", 1, True, id="rename-inside"),
])
def test_plan_check_walls(plan_check_sandbox, changed, renamed_from, expected_exit, outside):
    tree, run = plan_check_sandbox.tree, plan_check_sandbox.run
    run("git", "init", "-b", "zone/cli")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    for folder in ("cli", "other"):
        (tree / folder).mkdir()
        (tree / folder / "x.txt").write_text("base\n")
    run("git", "add", ".")
    run("git", "commit", "-m", "base")
    base = run("git", "rev-parse", "HEAD")
    run("git", "switch", "-c", "request")
    if renamed_from:
        run("git", "config", "diff.renames", "true")
        run("git", "mv", renamed_from, changed)
        run("git", "commit", "-m", "rename into lane")
    else:
        (tree / changed).write_text("changed\n")
    result, team = plan_check_sandbox.plan_check(
        [changed, *([renamed_from] if renamed_from else [])], {"zone": "cli", "base": base},
        'history = "ccwuji"\n[[lanes]]\nname = "cli"\npath = "cli"\n')
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    if outside:
        assert any(line.startswith("outside-walls other/x.txt:") for line in result.stdout.splitlines())
        items = json.loads((team / "land/findings/job.json").read_text())
        assert [(item["kind"], item["where"], item["by"], item["state"]) for item in items] == [
            ("outside-walls", "other/x.txt", "plan-check", "refused")]
        if renamed_from:
            assert not any(line.startswith(f"outside-walls {changed}:") for line in result.stdout.splitlines())
            assert not any(item["kind"] == "outside-walls" and item["where"] == changed for item in items)
    else:
        assert "every changed file is in the plan" in result.stdout
        assert not (team / "land/findings/job.json").exists()


@pytest.mark.parametrize("handwritten", [False, True], ids=["receipt-only", "handwritten-notes"])
def test_plan_check_jin_walls(plan_check_sandbox, handwritten):
    if shutil.which("ccjin") is None:
        pytest.skip("ccjin not installed")
    tree, run = plan_check_sandbox.tree, plan_check_sandbox.run
    run("git", "init", "-b", "zone/cli")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    (tree / "cli").mkdir()
    (tree / "cli/x.txt").write_text("base\n")
    (tree / "jin.toml").write_text(
        '[[check]]\nid = "a-check"\nkind = "command"\nlevel = "unit"\n'
        'covers = ["cli"]\nrun = ["bash", "-c", "test -f cli/x.txt"]\n')
    run("git", "add", ".")
    run("git", "commit", "-m", "input")
    run("ccjin", "init", "--no-learn", "--json")
    run("git", "add", "jin.toml", ".gitattributes", "validation/jin/.gitkeep")
    run("git", "commit", "-m", "jin init")
    base = run("git", "rev-parse", "HEAD")
    run("git", "switch", "-c", "request")
    (tree / "cli/x.txt").write_text("changed\n")
    run("ccjin", "run", "a-check", "--json")
    receipt_dir = tree / "validation/jin/a-check"
    receipt = str(next(receipt_dir.glob("*.json")).relative_to(tree))
    tests = str(next(receipt_dir.glob("tests-*.txt")).relative_to(tree))
    notes = "validation/jin/a-check/notes.txt"
    if handwritten:
        (tree / notes).write_text("not a receipt\n")
    result, team = plan_check_sandbox.plan_check(
        ["cli/x.txt"], {"zone": "cli", "base": base},
        'history = "ccwuji"\nroot_files = ["jin.toml"]\n[[lanes]]\nname = "cli"\npath = "cli"\n')
    assert result.returncode == (1 if handwritten else 0), (result.stdout, result.stderr)
    findings = team / "land/findings/job.json"
    if handwritten:
        assert any(line.startswith("outside-walls validation/jin/a-check/notes.txt:")
                   for line in result.stdout.splitlines())
        items = json.loads(findings.read_text())
        assert any(item["kind"] == "outside-walls" and item["where"] == notes
                   and item["by"] == "plan-check" and item["state"] == "refused" for item in items)
        assert all(item["where"] not in (receipt, tests) for item in items)
    else:
        assert "every changed file is in the plan" in result.stdout
        assert not findings.exists()

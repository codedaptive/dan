import json

import pytest


@pytest.mark.parametrize(
    "history,scenario,committed_planned,untracked_planned,expected_exit,expected_unplanned",
    [
        ("ccwuji", "normal", [], [], 1, {"committed.txt"}),
        (None, "normal", [], [], 1, {"committed.txt"}),
        ("ccwuji", "normal", ["café.txt"], ["naïve.txt"], 1, {"committed.txt"}),
        ("ccwuji", "normal", ["committed.txt"], ["naïve.txt"], 0, set()),
        ("git", "normal", [], [], 2, None),
        ("jj", "normal", [], [], 2, None),
        ("ccwuji", "rewritten", ["committed.txt"], [], 0, set()),
        ("ccwuji", "missing-base", [], [], 2, None),
        ("ccwuji", "invalid-base", [], [], 2, None),
    ],
    ids=["ccwuji", "absent", "ccwuji-non-ascii", "untracked-planned", "invalid-history", "jj-history", "rewritten-zone", "missing-base", "invalid-base"],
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
            if untracked_planned:
                assert "(2 files)" in result.stdout


@pytest.mark.parametrize("changed, renamed_from, saved, expected_exit, outside", [
    pytest.param("cli/x.txt", None, True, 0, False, id="inside"),
    pytest.param("other/x.txt", None, True, 1, True, id="outside"),
    pytest.param("cli/renamed.txt", "other/x.txt", True, 1, True, id="rename-inside"),
    pytest.param("other/x.txt", None, False, 0, False, id="outside-unsaved"),
])
def test_plan_check_walls(plan_check_sandbox, changed, renamed_from, saved, expected_exit, outside):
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
        if saved:
            run("git", "add", changed)
            run("git", "commit", "-m", "request change")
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


@pytest.mark.parametrize(("scenario", "expected_exit"), [
    pytest.param("receipt-only", 0, id="receipt-only"),
    pytest.param("superseded-receipt", 0, id="superseded-receipt"),
    pytest.param("handwritten-notes", 0, id="handwritten-notes"),
    pytest.param("jin-state", 0, id="jin-state"),
    pytest.param("unsaved-replacement", 0, id="unsaved-replacement"),
    pytest.param("outside-with-receipts", 1, id="outside-with-receipts"),
])
def test_plan_check_jin_walls(plan_check_sandbox, scenario, expected_exit):
    tree, run = plan_check_sandbox.tree, plan_check_sandbox.run
    run("git", "init", "-b", "zone/cli")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    (tree / "cli").mkdir()
    (tree / "cli/x.txt").write_text("base\n")
    run("git", "add", ".")
    run("git", "commit", "-m", "input")
    (tree / "jin.toml").write_text(
        '[[check]]\nid = "a-check"\nkind = "command"\nlevel = "unit"\n'
        'covers = ["cli"]\nrun = ["bash", "-c", "test -f cli/x.txt"]\n')
    (tree / "validation/jin").mkdir(parents=True)
    (tree / "validation/jin/.gitkeep").touch()
    run("git", "add", "jin.toml", "validation/jin/.gitkeep")
    run("git", "commit", "-m", "jin init")
    base = run("git", "rev-parse", "HEAD")
    run("git", "switch", "-c", "request")
    (tree / "cli/x.txt").write_text("changed\n")
    receipt_dir = tree / "validation/jin/a-check"
    receipt_dir.mkdir()

    def write_receipt(digest: str) -> None:
        (receipt_dir / f"tests-{digest}.txt").write_text("a-check\n")
        (receipt_dir / f"{digest}.json").write_text("{}\n")

    write_receipt("1111111111111111")
    tests = str(next(receipt_dir.glob("tests-*.txt")).relative_to(tree))
    if scenario == "handwritten-notes":
        (receipt_dir / "notes.txt").write_text("not a receipt\n")
    if scenario == "jin-state":
        (tree / ".jin").mkdir(exist_ok=True)
        (tree / ".jin/state").write_text("saved state\n")
        run("git", "add", "-f", ".jin/state")
    if scenario == "outside-with-receipts":
        (tree / "other").mkdir()
        (tree / "other/x.txt").write_text("outside\n")
        run("git", "add", "other/x.txt")
    if scenario == "superseded-receipt":
        old = {path.name: path.read_bytes() for path in receipt_dir.iterdir()}
        (tree / "cli/x.txt").write_text("changed again\n")
        write_receipt("2222222222222222")
        for name, data in old.items():
            (receipt_dir / name).write_bytes(data)
        assert len(list(receipt_dir.glob("*.json"))) == 2
    run("git", "add", "cli/x.txt", "validation/jin")
    run("git", "commit", "-m", "request change and receipts")
    if scenario == "unsaved-replacement":
        (tree / tests).unlink()
        replacement = "validation/jin/a-check/tests-0000000000000000.txt"
        (tree / replacement).write_text("replacement tests list\n")
        status = run("git", "status", "--porcelain", "--untracked-files=all").splitlines()
        assert any(line.lstrip() == f"D {tests}" for line in status)
        assert any(line == f"?? {replacement}" for line in status)
    planned = ["cli/x.txt", *(["other/x.txt"] if scenario == "outside-with-receipts" else [])]
    result, team = plan_check_sandbox.plan_check(
        planned, {"zone": "cli", "base": base},
        'history = "ccwuji"\nroot_files = ["jin.toml"]\n[[lanes]]\nname = "cli"\npath = "cli"\n')
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    findings = team / "land/findings/job.json"
    if scenario == "outside-with-receipts":
        items = json.loads(findings.read_text())
        assert [(item["kind"], item["where"], item["by"], item["state"]) for item in items] == [
            ("outside-walls", "other/x.txt", "plan-check", "refused")]
    else:
        assert "every changed file is in the plan" in result.stdout
        assert not findings.exists()

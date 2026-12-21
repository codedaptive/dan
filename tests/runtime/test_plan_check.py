# codechi:test zit
import io
import json
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import JjError
from dan.runtime.approvals import Approvals
from dan.runtime.planning import Planning

RECORD = "/team/land/wo/job.json"
PLAN = "/plans/tree.jsonl"
BASE = "a" * 40
MISSING = {"kind": "missing-plan", "where": "/tree", "what": "Reason: missing-plan no preflight-lookup plan is recorded for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}
X = {"kind": "unplanned-file", "where": "x", "what": "x is unplanned"}
Y = {"kind": "unplanned-file", "where": "y", "what": "y is unplanned"}


@pytest.fixture
def env(tmp_path, monkeypatch):
    tree = str(tmp_path)
    clock = FakeClock()
    files = FakeFiles("/team/land/wo", "/plans", clock=clock)
    files.write_text(RECORD, json.dumps({"tree": tree, "zone": "cli", "base": BASE}))

    out, err = io.StringIO(), io.StringIO()
    stdout = {"log": f"{BASE}\0rwt-job\0\n", "show": "x\0"}
    git = Mock(side_effect=lambda ports, tree, verb, *args, check: SimpleNamespace(returncode=0, stdout=stdout[verb], stderr=""))
    rows = Mock(return_value=[])
    existing = []
    team = Mock(side_effect=lambda manifest, create: SimpleNamespace(manifest=manifest, create=create))
    append = Mock(side_effect=lambda team, wo, build: build(existing))
    land = SimpleNamespace(Team=team, append_findings=append)
    module = Planning(SimpleNamespace(files=files, clock=clock, stdout=lambda: out, stderr=lambda: err))
    module.ports.history = Mock()
    monkeypatch.setattr("dan.runtime.planning.git", git)
    module.plan_record_path = Mock(return_value=PLAN)
    module.plan_findings, module.plan_walls = rows, Mock(return_value=[])
    module.ports.land_module = Mock(return_value=land)
    module.local_now = Mock()
    module.local_now.return_value.astimezone.return_value = datetime.fromisoformat("2026-01-02T03:04:05+00:00")
    return SimpleNamespace(module=module, git=git, files=files, stdout=stdout, land=land, existing=existing, out=out,
                           err=err, tree=tree,
                           t=SimpleNamespace(root="/team", product="demo", manifest=Path("/team/m.toml"),
                                             m={"land": {"v55": True, "root_files": ["jin.toml"]}}))


@pytest.mark.parametrize("case,expected", [
    pytest.param("partner-commit", ["overlap", "z", "a"], id="partner-commit"),
    pytest.param("partner-merge", ["overlap", "z", "a"], id="partner-merge"),
    pytest.param("own-commits", ["overlap", "z", "a"], id="own-commits"),
])
def test_plan_check_own_commits_only(init_git_team, tmp_path, case, expected):
    _, git, make = init_git_team
    make()
    tree = tmp_path / "repo"
    git("config", "user.name", "Test User")
    git("config", "user.email", "test@example.invalid")
    base = git("rev-parse", "HEAD")
    git("branch", "zone/cli")
    if case == "partner-merge":
        git("checkout", "-b", "partner")
        (tree / "partner").write_text("partner")
        git("add", "partner")
        git("commit", "-m", "partner", "-m", "Wuji-Request: rwt-other")
        git("checkout", "develop")
    for files, message in [(("overlap", "z"), "first"), (("overlap", "a"), "second")]:
        for name in files:
            (tree / name).write_text(message)
        git("add", *files)
        git("commit", "-m", message, "-m", "Wuji-Request: rwt-job")
    if case == "partner-commit":
        (tree / "partner").write_text("partner")
        git("add", "partner")
        git("commit", "-m", "partner", "-m", "Wuji-Request: rwt-other")
    elif case == "partner-merge":
        git("merge", "--no-ff", "partner", "-m", "merge partner")
    record = tmp_path / "land/wo/job.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"tree": str(tree), "zone": "cli", "base": base}))
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), env=dict(os.environ), history=Mock(),
                            stdout=io.StringIO, stderr=io.StringIO)
    module = Planning(ports)
    module.plan_findings, module.plan_walls = Mock(return_value=[]), Mock(return_value=[])
    team = SimpleNamespace(root=tmp_path, product="demo", manifest=tmp_path / "m.toml", m={"land": {"v55": True}})
    assert module.plan_check(team, "job") == 0
    assert module.plan_findings.call_args.args[0] == expected
    assert module.plan_walls.call_args.args[2] == expected


@pytest.mark.parametrize("case,exit_code", [
    pytest.param("partner-only", 2, id="partner-only"),
    pytest.param("plain-only", 2, id="plain-only"),
    pytest.param("own-and-merge", 0, id="own-and-merge"),
    pytest.param("no-commits", 0, id="no-commits"),
    pytest.param("worktree-only", 0, id="worktree-only"),
])
def test_plan_check_untrailered(init_git_team, tmp_path, case, exit_code):
    _, git, make = init_git_team
    make()
    tree = tmp_path / "repo"
    git("config", "user.name", "Test User")
    git("config", "user.email", "test@example.invalid")
    base = git("rev-parse", "HEAD")
    git("branch", "zone/cli")
    if case == "own-and-merge":
        git("checkout", "-b", "partner")
        (tree / "partner").write_text("partner")
        git("add", "partner")
        git("commit", "-m", "partner", "-m", "Wuji-Request: rwt-other")
        git("checkout", "develop")
        (tree / "own").write_text("own")
        git("add", "own")
        git("commit", "-m", "own", "-m", "Wuji-Request: rwt-job")
        git("merge", "--no-ff", "partner", "-m", "merge partner")
    elif case in ("partner-only", "plain-only"):
        (tree / "other").write_text("other")
        git("add", "other")
        if case == "partner-only":
            git("commit", "-m", "other", "-m", "Wuji-Request: rwt-other")
        else:
            git("commit", "-m", "other")
    elif case == "worktree-only":
        (tree / "own").write_text("own")
        git("add", "own")
        git("commit", "-m", "own", "-m", "Worktree: req/cli/rwt-job")
    untrailered = [git("rev-parse", "HEAD")[:12]] if exit_code == 2 else []
    record = tmp_path / "land/wo/job.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"tree": str(tree), "zone": "cli", "base": base}))
    out, err = io.StringIO(), io.StringIO()
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), env=dict(os.environ), history=Mock(),
                            stdout=lambda: out, stderr=lambda: err)
    module = Planning(ports)
    module.plan_findings, module.plan_walls = Mock(return_value=[]), Mock(return_value=[])
    team = SimpleNamespace(root=tmp_path, product="demo", manifest=tmp_path / "m.toml", m={"land": {"v55": True}})
    assert module.plan_check(team, "job") == exit_code
    if untrailered:
        lines = err.getvalue().splitlines()
        assert len(lines) == 1
        assert all(commit in lines[0] for commit in untrailered)
        module.plan_findings.assert_not_called()
    else:
        assert err.getvalue() == ""
        module.plan_findings.assert_called_once()
        assert module.plan_findings.call_args.args[0] == (["own"] if case in ("own-and-merge", "worktree-only") else [])
        if case == "no-commits":
            assert out.getvalue() == "plan-check job: every changed file is in the plan (0 files)\n"


@pytest.mark.parametrize(("changed", "ccjin", "sent", "outside"), [
    pytest.param(["cli/x", ".jin/state"], True, ["cli/x"], [], id="jin-store-ccjin"),
    pytest.param(["cli/x", ".jin/state"], False, ["cli/x", ".jin/state"], [".jin/state"], id="jin-store-plain"),
    pytest.param(["cli/x", "validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"],
                 True, ["cli/x"], [], id="receipt-and-tests"),
    pytest.param(["validation/jin/a/0123456789abcdef.json", ".jin/state"], True, None, [], id="all-receipts"),
    pytest.param(["cli/x", "validation/jin/a/notes.txt"], True, ["cli/x"], [], id="handwritten-note"),
    pytest.param(["cli/x", "validation/jin/a/0123456789abcdef.json"], False,
                 ["cli/x", "validation/jin/a/0123456789abcdef.json"],
                 ["validation/jin/a/0123456789abcdef.json"], id="non-ccjin-receipt"),
    pytest.param(["cli/x", "pkg/validation/jin/a/0123456789abcdef.json"], True,
                 ["cli/x", "pkg/validation/jin/a/0123456789abcdef.json"],
                 ["pkg/validation/jin/a/0123456789abcdef.json"], id="nested-is-code"),
    pytest.param(["other/a", ".jin/state", "other/b", "other/a"], True,
                 ["other/a", "other/b"], ["other/a", "other/b"], id="order-and-deduplication"),
])
def test_plan_walls(changed, ccjin, sent, outside):
    checks = Planning(SimpleNamespace())
    checks.runs_ccjin = Approvals.runs_ccjin
    land = SimpleNamespace(Team=Mock(), g1_outside_walls=Mock(return_value=outside),
                           jin_receipts_passing=Mock(return_value=set()))
    checks.ports.land_module = Mock(return_value=land)
    t = SimpleNamespace(manifest=Path("/team/m.toml"), m={"land": {"v55": True, "root_files": ["jin.toml"] if ccjin else []}})
    record = {"zone": "cli", "tree": "/tree"}
    rows = checks.plan_walls(t, record, changed)
    assert [(row["kind"], row["where"]) for row in rows] == [("outside-walls", path) for path in outside]
    land.jin_receipts_passing.assert_not_called()
    if sent is None:
        land.g1_outside_walls.assert_not_called()
        checks.ports.land_module.assert_not_called()
    else:
        land.Team.assert_called_once_with(t.manifest, create=False)
        land.g1_outside_walls.assert_called_once_with(land.Team.return_value, record, sent)


def test_v54_refused_without_running_git(env):
    env.t.m = {}
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: demo is not on [land] v55; nothing checked\n"
    env.git.assert_not_called()
    env.module.ports.land_module.assert_not_called()


@pytest.mark.parametrize("record", [
    None, "not json", "[]", "{}", '{"tree": 1, "zone": "cli"}', '{"tree": "/tree", "zone": null}',
])
def test_invalid_request_record_refused(env, record):
    if record is None:
        env.files.remove(RECORD)
    else:
        env.files.write_text(RECORD, record)
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: no request folder record for job at /team/land/wo/job.json\n"
    env.git.assert_not_called()
    env.module.ports.land_module.assert_not_called()


def test_git_failure_reports_first_stderr_line_without_filing(env):
    env.git.side_effect = lambda ports, tree, verb, *args, check: SimpleNamespace(returncode=7, stdout="",
                                                                               stderr="oops\nmore\n")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: git log exited 7: oops\n"
    env.git.assert_called_once_with(env.module.ports, env.tree, "log", "--reverse",
                                    "--format=%H%x00%(trailers:key=Wuji-Request,valueonly,separator=%x1f)%x00%(trailers:key=Worktree,valueonly,separator=%x1f)",
                                    "HEAD", "--not", "refs/heads/zone/cli", BASE, "--", check=False)
    env.module.plan_findings.assert_not_called()
    env.module.ports.land_module.assert_not_called()


def test_git_that_cannot_start_exits_2_without_filing(env):
    env.git.side_effect = FileNotFoundError("x")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == f"plan-check: git log could not run in {env.tree}: x\n"
    env.module.ports.land_module.assert_not_called()


def test_missing_plan_stores_complete_refused_finding(env):
    env.module.plan_findings.return_value = [{key: value.replace("/tree", env.tree) for key, value in MISSING.items()}]
    assert env.module.plan_check(env.t, "job") == 1
    env.module.plan_findings.assert_called_once_with(["x"], None, env.tree)
    env.module.ports.land_module.assert_called_once_with()
    env.land.Team.assert_called_once_with(Path("/team/m.toml"), create=False)
    env.land.append_findings.assert_called_once()
    team, wo, build = env.land.append_findings.call_args.args
    assert (team.manifest, team.create) == (Path("/team/m.toml"), False)
    assert wo == "job"
    assert build([]) == [{"id": "job#1", "time": "2026-01-02T03:04:05+00:00", "by": "plan-check", "also": [], "feature": "job", "wos": ["job"], "zone": "cli", "where": env.tree, "severity": 2, "kind": "missing-plan", "what": f"Reason: missing-plan no preflight-lookup plan is recorded for {env.tree}; fix: rerun `codeteam preflight-lookup <every file the request changes> -p {env.tree}` on the full file set, then plan-check again", "belongs": None, "fixed_by": None, "state": "refused", "closed": "2026-01-02T03:04:05+00:00", "reason": "refused by plan-check at G1; sent back to the lead"}]
    assert env.out.getvalue() == f"missing-plan {env.tree}: Reason: missing-plan no preflight-lookup plan is recorded for {env.tree}; fix: rerun `codeteam preflight-lookup <every file the request changes> -p {env.tree}` on the full file set, then plan-check again\n"


def test_unplanned_rows_follow_and_preserve_existing_other_writer(env):
    env.existing.append({"id": "old", "by": "reviewer", "kind": "unplanned-file", "where": "x"})
    env.module.plan_findings.return_value = [X, Y]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    build = env.land.append_findings.call_args.args[2]
    items = build(env.existing)
    assert [(item["id"], item["where"], item["what"]) for item in items] == [("job#2", "x", "x is unplanned"), ("job#3", "y", "y is unplanned")]
    assert env.out.getvalue() == "unplanned-file x: x is unplanned\nunplanned-file y: y is unplanned\n"


def test_rerun_dedupes_but_still_reports(env):
    env.existing.append({"id": "job#1", "by": "plan-check", "kind": "unplanned-file", "where": "x"})
    env.module.plan_findings.return_value = [X]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    assert env.land.append_findings.call_args.args[2](env.existing) == []
    assert env.out.getvalue() == "unplanned-file x: x is unplanned\n"


def test_all_planned_reports_count_without_filing(env):
    env.files.write_text(PLAN, '{"files": ["x", "y"]}\n')
    env.stdout.update({"show": "x\0y\0"})
    assert env.module.plan_check(env.t, "job") == 0
    assert [call.args[2] for call in env.git.call_args_list] == ["log", "show"]
    env.module.plan_findings.assert_called_once_with(["x", "y"], {"x", "y"}, env.tree)
    assert env.out.getvalue() == "plan-check job: every changed file is in the plan (2 files)\n"
    env.module.ports.land_module.assert_not_called()


def test_plan_unions_valid_lines_skipping_bad_lines(env):
    # "w" is only on the first good line, so a plan built from the last good line alone would lack it.
    env.files.write_text(PLAN, '{"files": ["w", "x"]}\nnot json\n{"files": ["y", "x"]}\n{"files": [3]}\n[]\n')
    assert env.module.plan_check(env.t, "job") == 0
    plan = env.module.plan_findings.call_args.args[1]
    assert "w" in plan
    env.module.plan_findings.assert_called_once_with(["x"], {"w", "x", "y"}, env.tree)


def test_duplicate_rows_are_filed_once(env):
    env.module.plan_findings.return_value = [X, dict(X)]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    items = env.land.append_findings.call_args.args[2]([])
    assert [(item["id"], item["kind"], item["where"]) for item in items] == [("job#1", "unplanned-file", "x")]


@pytest.mark.parametrize("history", ["git", "jj"])
def test_plan_check_invalid_history_precedes_diff(env, history):
    env.module.ports.history.side_effect = JjError(f"unsupported history {history}")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == f"plan-check: unsupported history {history}\n"
    env.git.assert_not_called()
    env.module.ports.land_module.assert_not_called()

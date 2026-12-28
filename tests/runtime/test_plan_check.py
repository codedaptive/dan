# codechi:test zit
import io
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import GitError, JjError
from dan.runtime.approvals import Approvals
from dan.runtime.planning import Planning

RECORD = "/team/land/wo/job.json"
PLAN = "/plans/tree.jsonl"
BASE = "a" * 40
OWN = "b" * 40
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
    stdout = {"show": "x\0"}
    git = Mock(side_effect=lambda ports, tree, verb, *args, check: SimpleNamespace(returncode=0, stdout=stdout.get(verb, ""), stderr=""))
    rows = Mock(return_value=[])
    existing = []
    team = Mock(side_effect=lambda manifest, create: SimpleNamespace(manifest=manifest, create=create))
    append = Mock(side_effect=lambda team, wo, build: build(existing))
    land = SimpleNamespace(Team=team, append_findings=append)
    module = Planning(SimpleNamespace(files=files, clock=clock, stdout=lambda: out, stderr=lambda: err))
    module.ports.history = Mock()
    module.ports.git = SimpleNamespace(commit_requests=Mock(return_value=[(OWN, ["rwt-job"])]))
    monkeypatch.setattr("dan.runtime.planning.git", git)
    module.plan_record_path = Mock(return_value=PLAN)
    module.plan_findings, module.plan_walls = rows, Mock(return_value=[])
    module.ports.land_module = Mock(return_value=land)
    module.local_now = Mock()
    module.local_now.return_value.astimezone.return_value = datetime.fromisoformat("2026-01-02T03:04:05+00:00")
    return SimpleNamespace(module=module, git=git, files=files, stdout=stdout, land=land, existing=existing, out=out,
                           err=err, tree=tree,
                           t=SimpleNamespace(root="/team", product="demo", manifest=Path("/team/m.toml"),
                                             m={"land": {"enabled": True, "root_files": ["jin.toml"]}}))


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
    t = SimpleNamespace(manifest=Path("/team/m.toml"), m={"land": {"enabled": True, "root_files": ["jin.toml"] if ccjin else []}})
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


def test_non_landing_refused_without_running_git(env):
    env.t.m = {}
    assert env.module.plan_check(env.t, "job") == 2
    assert "nothing checked" in env.err.getvalue()
    env.git.assert_not_called()
    env.module.ports.git.commit_requests.assert_not_called()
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
    env.module.ports.git.commit_requests.assert_not_called()
    env.module.ports.land_module.assert_not_called()


def test_git_failure_reports_first_stderr_line_without_filing(env):
    env.git.side_effect = lambda ports, tree, verb, *args, check: SimpleNamespace(returncode=7, stdout="",
                                                                               stderr="oops\nmore\n")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: git show exited 7: oops\n"
    env.git.assert_called_once()
    assert env.git.call_args.args[:3] == (env.module.ports, env.tree, "show")
    env.module.plan_findings.assert_not_called()
    env.module.ports.land_module.assert_not_called()


def test_git_that_cannot_start_exits_2_without_filing(env):
    env.git.side_effect = FileNotFoundError("x")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == f"plan-check: git show could not run in {env.tree}: x\n"
    env.module.plan_findings.assert_not_called()
    env.module.ports.land_module.assert_not_called()


def test_commit_requests_error_exits_2_without_filing(env):
    env.module.ports.git.commit_requests.side_effect = GitError("fatal: bad revision 'zone/cli'")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "fatal: bad revision 'zone/cli'\n"
    env.module.ports.git.commit_requests.assert_called_once_with(
        env.tree, ("HEAD", "--not", "refs/heads/zone/cli", BASE))
    env.git.assert_not_called()
    env.module.plan_findings.assert_not_called()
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
    assert build([]) == [{"id": "job#1", "time": "2026-01-02T03:04:05+00:00", "by": "plan-check", "also": [], "feature": "job", "wos": ["job"], "zone": "cli", "where": env.tree, "severity": 2, "kind": "missing-plan", "what": f"Reason: missing-plan no preflight-lookup plan is recorded for {env.tree}; fix: rerun `codeteam preflight-lookup <every file the request changes> -p {env.tree}` on the full file set, then plan-check again", "belongs": None, "fixed_by": None, "state": "refused", "closed": "2026-01-02T03:04:05+00:00", "reason": "refused by plan-check at request tests; sent back to the lead"}]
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
    assert [call.args[2] for call in env.git.call_args_list] == ["show"]
    env.module.ports.git.commit_requests.assert_called_once_with(
        env.tree, ("HEAD", "--not", "refs/heads/zone/cli", BASE))
    env.module.plan_findings.assert_called_once_with(["x", "y"], {"x", "y"}, env.tree)
    assert env.out.getvalue() == "plan-check job: every changed file is in the plan (2 files)\n"
    env.module.ports.land_module.assert_not_called()


def test_add_then_delete_is_still_judged(env):
    env.files.write_text(PLAN, '{"files": ["keep"]}\n')
    env.stdout.update({"show": "tmp\0keep\0"})
    assert env.module.plan_check(env.t, "job") == 0
    env.module.plan_findings.assert_called_once_with(["tmp", "keep"], {"keep"}, env.tree)
    assert [call.args[2] for call in env.git.call_args_list] == ["show"]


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
    env.module.ports.git.commit_requests.assert_not_called()
    env.module.ports.land_module.assert_not_called()

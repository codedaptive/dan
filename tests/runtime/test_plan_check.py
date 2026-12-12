import io
import json
import posixpath
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


RECORD = "/team/land/wo/job.json"
PLAN = "/plans/tree.jsonl"
BASE = "a" * 40
PICK = "b" * 40
MISSING = {"kind": "missing-plan", "where": "/tree", "what": "Reason: missing-plan no preflight-lookup plan is recorded for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}
X = {"kind": "unplanned-file", "where": "x", "what": "x is unplanned"}
Y = {"kind": "unplanned-file", "where": "y", "what": "y is unplanned"}


@pytest.fixture
def env(load_session_module, tmp_path):
    tree = str(tmp_path)
    files = {RECORD: json.dumps({"tree": tree, "zone": "cli", "base": BASE})}

    class FakePath:
        def __init__(self, *parts):
            self.path = posixpath.join(*(str(p) for p in parts))

        def __str__(self):
            return self.path

        def read_text(self, *args, **kwargs):
            if self.path not in files:
                raise FileNotFoundError(self.path)
            return files[self.path]

    class Clock:
        @classmethod
        def now(cls):
            return cls()

        def astimezone(self):
            return self

        def isoformat(self, timespec):
            assert timespec == "seconds"
            return "2026-01-02T03:04:05+00:00"

    out, err = io.StringIO(), io.StringIO()
    stdout = {"diff": "x\0", "ls-files": ""}
    git = Mock(side_effect=lambda tree, verb, *args, check: SimpleNamespace(returncode=0, stdout=stdout[verb], stderr=""))
    rows = Mock(return_value=[])
    existing = []
    team = Mock(side_effect=lambda manifest, create: SimpleNamespace(manifest=manifest, create=create))
    append = Mock(side_effect=lambda team, wo, build: build(existing))
    land = SimpleNamespace(Team=team, append_findings=append)
    host = SimpleNamespace(
        land_v55=Mock(return_value=True), history_problem=Mock(return_value=None), Path=FakePath, json=json, re=re,
        git=git, cut_base=Mock(return_value=PICK), datetime=Clock,
        plan_record_path=Mock(return_value=PLAN), plan_findings=rows, plan_walls=Mock(return_value=[]),
        land_module=Mock(return_value=land),
        sys=SimpleNamespace(stdout=out, stderr=err),
    )
    module = load_session_module("plan_check", host)
    return SimpleNamespace(module=module, host=host, files=files, stdout=stdout, land=land, existing=existing, out=out,
                           err=err, tree=tree,
                           t=SimpleNamespace(root="/team", product="demo", manifest=Path("/team/m.toml"),
                                             m={"land": {"root_files": ["jin.toml"]}}))


@pytest.mark.parametrize(("changed", "ccjin", "accepted", "asked", "sent", "outside"), [
    pytest.param(["cli/x", ".jin/state"], True, set(), None,
                 ["cli/x", ".jin/state"], [".jin/state"], id="jin-store-ccjin"),
    pytest.param(["cli/x", ".jin/state"], False, set(), None,
                 ["cli/x", ".jin/state"], [".jin/state"], id="jin-store-plain"),
    pytest.param(["cli/x", "validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"],
                 True, {"validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"},
                 ["validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"],
                 ["cli/x"], [], id="accepted-receipt-and-tests"),
    pytest.param(["cli/x"], False, set(), None, ["cli/x"], ["cli/x"], id="in-zone-sent"),
    pytest.param(["validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"],
                 True, {"validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"},
                 ["validation/jin/a/0123456789abcdef.json", "validation/jin/a/tests-0123456789abcdef.txt"],
                 None, [], id="all-accepted"),
    pytest.param(["cli/x", "validation/jin/a/notes.txt", "validation/jin/a/0123456789abcdef.json"],
                 True, {"validation/jin/a/0123456789abcdef.json"},
                 ["validation/jin/a/notes.txt", "validation/jin/a/0123456789abcdef.json"],
                 ["cli/x", "validation/jin/a/notes.txt"], ["validation/jin/a/notes.txt"], id="handwritten-note"),
    pytest.param(["cli/x", "validation/jin/a/fedcba9876543210.json"], True, set(),
                 ["validation/jin/a/fedcba9876543210.json"],
                 ["cli/x", "validation/jin/a/fedcba9876543210.json"],
                 ["validation/jin/a/fedcba9876543210.json"], id="unaccepted-receipt"),
    pytest.param(["cli/x", "validation/jin/a/0123456789abcdef.json"], False, set(), None,
                 ["cli/x", "validation/jin/a/0123456789abcdef.json"],
                 ["validation/jin/a/0123456789abcdef.json"], id="non-ccjin-receipt"),
    pytest.param(["cli/x", "pkg/validation/jin/a/0123456789abcdef.json"], True, set(), None,
                 ["cli/x", "pkg/validation/jin/a/0123456789abcdef.json"],
                 ["pkg/validation/jin/a/0123456789abcdef.json"], id="nested-is-code"),
])
def test_plan_walls(load_session_module, changed, ccjin, accepted, asked, sent, outside):
    runs_ccjin = load_session_module("roles/runs_ccjin", SimpleNamespace()).runs_ccjin
    land = SimpleNamespace(Team=Mock(), g1_outside_walls=Mock(return_value=outside),
                           jin_receipts_passing=Mock(return_value=accepted))
    host = SimpleNamespace(runs_ccjin=runs_ccjin, land_module=Mock(return_value=land))
    t = SimpleNamespace(manifest=Path("/team/m.toml"), m={"land": {"root_files": ["jin.toml"] if ccjin else []}})
    record = {"zone": "cli", "tree": "/tree"}
    rows = load_session_module("plan_walls", host).plan_walls(t, record, changed)
    assert [(row["kind"], row["where"]) for row in rows] == [("outside-walls", path) for path in outside]
    if asked is None:
        land.jin_receipts_passing.assert_not_called()
    else:
        land.jin_receipts_passing.assert_called_once_with(record["tree"], asked)
    if sent is None:
        land.g1_outside_walls.assert_not_called()
    else:
        land.Team.assert_called_once_with(t.manifest, create=False)
        land.g1_outside_walls.assert_called_once_with(land.Team.return_value, record, sent)


def test_v54_refused_without_running_git(env):
    env.host.land_v55.return_value = False
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: demo is not on [land] v55; nothing checked\n"
    env.host.git.assert_not_called()
    env.host.land_module.assert_not_called()


@pytest.mark.parametrize("record", [
    None, "not json", "[]", "{}", '{"tree": 1, "zone": "cli"}', '{"tree": "/tree", "zone": null}',
])
def test_invalid_request_record_refused(env, record):
    if record is None:
        del env.files[RECORD]
    else:
        env.files[RECORD] = record
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: no request folder record for job at /team/land/wo/job.json\n"
    env.host.git.assert_not_called()
    env.host.land_module.assert_not_called()


def test_git_failure_reports_first_stderr_line_without_filing(env):
    env.host.git.side_effect = lambda tree, verb, *args, check: SimpleNamespace(returncode=7, stdout="",
                                                                               stderr="oops\nmore\n")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: git diff exited 7: oops\n"
    env.host.cut_base.assert_called_once_with(env.tree, "cli", BASE, env.module._git)
    env.host.git.assert_called_once_with(env.tree, "diff", "--name-only", "-z", "--no-renames", "--no-relative",
                                                  "--no-ext-diff", PICK, "HEAD", check=False)
    env.host.plan_findings.assert_not_called()
    env.host.land_module.assert_not_called()


def test_git_that_cannot_start_exits_2_without_filing(env):
    env.host.git.side_effect = FileNotFoundError("x")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == f"plan-check: git diff could not run in {env.tree}: x\n"
    env.host.land_module.assert_not_called()


def test_missing_plan_stores_complete_refused_finding(env):
    env.host.plan_findings.return_value = [{key: value.replace("/tree", env.tree) for key, value in MISSING.items()}]
    assert env.module.plan_check(env.t, "job") == 1
    env.host.plan_findings.assert_called_once_with(["x"], None, env.tree)
    env.host.land_module.assert_called_once_with()
    env.land.Team.assert_called_once_with(Path("/team/m.toml"), create=False)
    env.land.append_findings.assert_called_once()
    team, wo, build = env.land.append_findings.call_args.args
    assert (team.manifest, team.create) == (Path("/team/m.toml"), False)
    assert wo == "job"
    assert build([]) == [{"id": "job#1", "time": "2026-01-02T03:04:05+00:00", "by": "plan-check", "also": [], "feature": "job", "wos": ["job"], "zone": "cli", "where": env.tree, "severity": 2, "kind": "missing-plan", "what": f"Reason: missing-plan no preflight-lookup plan is recorded for {env.tree}; fix: rerun `codeteam preflight-lookup <every file the request changes> -p {env.tree}` on the full file set, then plan-check again", "belongs": None, "fixed_by": None, "state": "refused", "closed": "2026-01-02T03:04:05+00:00", "reason": "refused by plan-check at G1; sent back to the lead"}]
    assert env.out.getvalue() == f"missing-plan {env.tree}: Reason: missing-plan no preflight-lookup plan is recorded for {env.tree}; fix: rerun `codeteam preflight-lookup <every file the request changes> -p {env.tree}` on the full file set, then plan-check again\n"


def test_unplanned_rows_follow_and_preserve_existing_other_writer(env):
    env.existing.append({"id": "old", "by": "reviewer", "kind": "unplanned-file", "where": "x"})
    env.host.plan_findings.return_value = [X, Y]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    build = env.land.append_findings.call_args.args[2]
    items = build(env.existing)
    assert [(item["id"], item["where"], item["what"]) for item in items] == [("job#2", "x", "x is unplanned"), ("job#3", "y", "y is unplanned")]
    assert env.out.getvalue() == "unplanned-file x: x is unplanned\nunplanned-file y: y is unplanned\n"


def test_rerun_dedupes_but_still_reports(env):
    env.existing.append({"id": "job#1", "by": "plan-check", "kind": "unplanned-file", "where": "x"})
    env.host.plan_findings.return_value = [X]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    assert env.land.append_findings.call_args.args[2](env.existing) == []
    assert env.out.getvalue() == "unplanned-file x: x is unplanned\n"


def test_all_planned_reports_count_without_filing(env):
    env.files[PLAN] = '{"files": ["x", "y"]}\n'
    env.stdout.update({"diff": "x\0y\0", "ls-files": ""})
    assert env.module.plan_check(env.t, "job") == 0
    assert all(call.args[1] == "diff" for call in env.host.git.call_args_list)
    env.host.plan_findings.assert_called_once_with(["x", "y"], {"x", "y"}, env.tree)
    assert env.out.getvalue() == "plan-check job: every changed file is in the plan (2 files)\n"
    env.host.land_module.assert_not_called()


def test_plan_unions_valid_lines_skipping_bad_lines(env):
    # "w" is only on the first good line, so a plan built from the last good line alone would lack it.
    env.files[PLAN] = '{"files": ["w", "x"]}\nnot json\n{"files": ["y", "x"]}\n{"files": [3]}\n[]\n'
    assert env.module.plan_check(env.t, "job") == 0
    plan = env.host.plan_findings.call_args.args[1]
    assert "w" in plan
    env.host.plan_findings.assert_called_once_with(["x"], {"w", "x", "y"}, env.tree)


def test_duplicate_rows_are_filed_once(env):
    env.host.plan_findings.return_value = [X, dict(X)]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    items = env.land.append_findings.call_args.args[2]([])
    assert [(item["id"], item["kind"], item["where"]) for item in items] == [("job#1", "unplanned-file", "x")]

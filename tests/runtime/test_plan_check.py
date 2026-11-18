import importlib.util
import io
import json
import posixpath
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]
RECORD = "/team/land/wo/job.json"
STORE = "/team/land/findings/job.json"
TEMP = "/team/land/findings/.job.json.tmp"
PLAN = "/plans/tree.jsonl"
MISSING = {"kind": "missing-plan", "where": "/tree", "what": "Reason: missing-plan no preflight-lookup plan is recorded for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again"}
X = {"kind": "unplanned-file", "where": "x", "what": "x is unplanned"}
Y = {"kind": "unplanned-file", "where": "y", "what": "y is unplanned"}


@pytest.fixture
def env():
    files = {RECORD: json.dumps({"tree": "/tree", "bookmark": "base", "zone": "cli"})}
    writes = []
    events = []

    class FakePath:
        def __init__(self, *parts):
            self.path = posixpath.join(*(str(p) for p in parts))

        def __str__(self):
            return self.path

        def __truediv__(self, other):
            return FakePath(self.path, other)

        def exists(self):
            return self.path in files

        def read_text(self, *args, **kwargs):
            if self.path not in files:
                raise FileNotFoundError(self.path)
            return files[self.path]

        def write_text(self, text, *args, **kwargs):
            writes.append((self.path, text))
            events.append(("write", self.path))
            files[self.path] = text
            return len(text)

        def mkdir(self, *args, **kwargs):
            events.append(("mkdir", self.path, args, kwargs))

    def replace(src, dst):
        events.append(("replace", str(src), str(dst)))
        files[str(dst)] = files.pop(str(src))

    def open_fd(path, flags, mode):
        events.append(("open", str(path), flags, mode))
        return 42

    def close_fd(fd):
        events.append(("close", fd))

    def flock(fd, mode):
        events.append(("flock", fd, mode))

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
    run = Mock(return_value=SimpleNamespace(returncode=0, stdout="x\n", stderr=""))
    rows = Mock(return_value=[])
    existing = []
    team = Mock(side_effect=lambda manifest, create: SimpleNamespace(manifest=manifest, create=create))
    append = Mock(side_effect=lambda team, wo, build: build(existing))
    land = SimpleNamespace(Team=team, append_findings=append)
    host = SimpleNamespace(
        land_v55=Mock(return_value=True), Path=FakePath, json=json,
        subprocess=SimpleNamespace(run=run), datetime=Clock,
        os=SimpleNamespace(open=open_fd, close=close_fd, replace=replace, O_RDWR=2, O_CREAT=512),
        plan_record_path=Mock(return_value=PLAN), plan_findings=rows, re=re, land_module=Mock(return_value=land),
        sys=SimpleNamespace(stdout=out, stderr=err),
    )
    spec = importlib.util.spec_from_file_location("plan_check", ROOT / "bin/land_v55/session/plan_check.py")
    module = importlib.util.module_from_spec(spec)
    module.host = host
    spec.loader.exec_module(module)
    module.fcntl = SimpleNamespace(flock=flock, LOCK_EX=8)
    return SimpleNamespace(module=module, host=host, files=files, writes=writes, land=land, existing=existing,
                           events=events, out=out, err=err,
                           t=SimpleNamespace(root="/team", product="demo", manifest=Path("/team/m.toml")))


def test_v54_refused_without_running_jj(env):
    env.host.land_v55.return_value = False
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: demo is not on [land] v55; nothing checked\n"
    env.host.subprocess.run.assert_not_called()
    assert env.events == []


@pytest.mark.parametrize("record", [None, "not json", "[]", "{}", '{"tree": 1, "bookmark": "base"}', '{"tree": "/tree", "bookmark": null}'])
def test_invalid_request_record_refused(env, record):
    if record is None:
        del env.files[RECORD]
    else:
        env.files[RECORD] = record
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: no request folder record for job at /team/land/wo/job.json\n"
    env.host.subprocess.run.assert_not_called()
    assert env.writes == []


def test_jj_failure_reports_first_stderr_line_without_writing(env):
    env.host.subprocess.run.return_value = SimpleNamespace(returncode=7, stdout="", stderr="oops\nmore\n")
    assert env.module.plan_check(env.t, "job") == 2
    assert env.err.getvalue() == "plan-check: jj diff exited 7: oops\n"
    env.host.subprocess.run.assert_called_once_with(["jj", "diff", "-R", "/tree", "-r", "base..@", "--name-only"], capture_output=True, text=True, cwd="/tree")
    assert env.writes == []


def test_missing_plan_stores_complete_refused_finding(env):
    env.host.plan_findings.return_value = [MISSING]
    assert env.module.plan_check(env.t, "job") == 1
    env.host.plan_findings.assert_called_once_with(["x"], None, "/tree")
    env.host.land_module.assert_called_once_with()
    env.land.Team.assert_called_once_with(Path("/team/m.toml"), create=False)
    env.land.append_findings.assert_called_once()
    team, wo, build = env.land.append_findings.call_args.args
    assert (team.manifest, team.create) == (Path("/team/m.toml"), False)
    assert wo == "job"
    assert build([]) == [{"id": "job#1", "time": "2026-01-02T03:04:05+00:00", "by": "plan-check", "also": [], "feature": "job", "wos": ["job"], "zone": "cli", "where": "/tree", "severity": 2, "kind": "missing-plan", "what": "Reason: missing-plan no preflight-lookup plan is recorded for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again", "belongs": None, "fixed_by": None, "state": "refused", "closed": "2026-01-02T03:04:05+00:00", "reason": "refused by plan-check at G1; sent back to the lead"}]
    assert env.out.getvalue() == "missing-plan /tree: Reason: missing-plan no preflight-lookup plan is recorded for /tree; fix: rerun `codeteam preflight-lookup <every file the request changes> -p /tree` on the full file set, then plan-check again\n"


def test_unplanned_rows_follow_and_preserve_existing_other_writer(env):
    env.existing.append({"id": "old", "by": "reviewer", "kind": "unplanned-file", "where": "x"})
    env.host.plan_findings.return_value = [X, Y]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    build = env.land.append_findings.call_args.args[2]
    items = build(env.existing)
    assert [(item["id"], item["where"], item["what"]) for item in items] == [("job#2", "x", "x is unplanned"), ("job#3", "y", "y is unplanned")]
    assert env.out.getvalue() == "unplanned-file x: x is unplanned\nunplanned-file y: y is unplanned\n"


def test_rerun_dedupes_without_writing_but_still_reports(env):
    env.existing.append({"id": "job#1", "by": "plan-check", "kind": "unplanned-file", "where": "x"})
    env.host.plan_findings.return_value = [X]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    assert env.land.append_findings.call_args.args[2](env.existing) == []
    assert env.out.getvalue() == "unplanned-file x: x is unplanned\n"


def test_all_planned_reports_count_without_writing(env):
    env.files[PLAN] = '{"files": ["x", "y"]}\n'
    env.host.subprocess.run.return_value.stdout = "x\n\ny\n"
    assert env.module.plan_check(env.t, "job") == 0
    env.host.plan_findings.assert_called_once_with(["x", "y"], {"x", "y"}, "/tree")
    assert env.out.getvalue() == "plan-check job: every changed file is in the plan (2 files)\n"
    env.host.land_module.assert_not_called()
    assert env.writes == []
    assert not any(event[0] == "mkdir" for event in env.events)


def test_plan_unions_valid_lines_skipping_bad_lines(env):
    # "w" is only on the first good line, so a plan built from the last good line alone would lack it.
    env.files[PLAN] = '{"files": ["w", "x"]}\nnot json\n{"files": ["y", "x"]}\n{"files": [3]}\n[]\n'
    assert env.module.plan_check(env.t, "job") == 0
    plan = env.host.plan_findings.call_args.args[1]
    assert "w" in plan
    env.host.plan_findings.assert_called_once_with(["x"], {"w", "x", "y"}, "/tree")


def test_duplicate_rows_are_filed_once(env):
    env.host.plan_findings.return_value = [X, dict(X)]
    assert env.module.plan_check(env.t, "job") == 1
    env.land.append_findings.assert_called_once()
    items = env.land.append_findings.call_args.args[2]([])
    assert [(item["id"], item["kind"], item["where"]) for item in items] == [("job#1", "unplanned-file", "x")]

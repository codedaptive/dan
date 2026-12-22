# codechi:test zit
"""Stage admission and service restart boundaries with independent in-memory process and file state."""
import json
import plistlib
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation.history import validate_due
from dan.landing.validation.queue import buildq_restart_step, request_buildq_restart
from dan.landing.validation.runner import cmd_validate_run
from dan.landing.validation.stages import running_batch_wos, stage_admit
from dan.model.process import Result
from dan.landing.validation import queue as validation_queue
from dan.landing.validation import stages as validation_stages
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs


@pytest.fixture
def ports():
    p = validation_inputs(now=lambda: "now", line_buffered_stdout=Mock())
    p.buildq_dir = lambda: p.root / "run/queue"
    p.proc.programs["land"] = lambda request: (10, Result(0))
    p.reservations = lambda run: SimpleNamespace(held=lambda host, now: None)
    return p


def test_admission_prunes_dead_holds_and_cleans_up_on_error(ports):
    stages = ports.root / "run/restart/stages"
    ports.files.ensure_folder(stages)
    pid = ports.proc.spawn_detached(["land"])
    for name, team, owner in [("foreign", "other", pid), ("dead", "ours", 900)]:
        ports.files.write_text(stages / f"{name}.json", json.dumps(dict(pid=owner, team=team, wos=["one"])))
    with pytest.raises(RuntimeError, match="interrupted"):
        with stage_admit(ports, "Stage 2", "check of one", holds=("ours", ["one"])):
            assert not ports.files.exists(stages / "dead.json")
            assert json.loads(ports.files.read_text(stages / "42-0.json")) == dict(
                stage="Stage 2", name="check of one", pid=42, started="now", team="ours", wos=["one"])
            token = ports.files.lock(stages.parent / ".lock", timeout=0)
            assert token is not None
            ports.files.unlock(token)
            raise RuntimeError("interrupted")
    assert list(ports.files.glob(stages, "*.json")) == [stages / "foreign.json"]


def test_admission_refuses_overlap_only_while_process_lives(ports, capsys):
    stages = ports.root / "run/restart/stages"
    ports.files.ensure_folder(stages)
    pid = ports.proc.spawn_detached(["land"])
    record = dict(stage="Stage 2", name="check of a, b", pid=pid, started="earlier", team="ours", wos=["a", "b"])
    ports.files.write_text(stages / "busy.json", json.dumps(record))
    with pytest.raises(SystemExit) as refused, stage_admit(ports, "Stage 2", "check of b", holds=("ours", ["b"])):
        pytest.fail("overlapping work was admitted")
    assert refused.value.code == 5
    assert f"b: a land of it is already running (pid {pid}," in capsys.readouterr().err
    ports.clock.sleep(10)
    with stage_admit(ports, "Stage 2", "check of b", holds=("ours", ["b"])):
        assert not ports.files.exists(stages / "busy.json")


def test_running_batches_ignore_partial_records_and_other_teams(ports):
    stages = ports.root / "run/restart/stages"
    ports.files.ensure_folder(stages)
    pid = ports.proc.spawn_detached(["land"])
    ports.files.write_text(stages / "writing.json", "{")
    for name, extra in [("a, b", {"team": "ours"}), ("c", {}), ("d", {"team": "other"})]:
        row = dict(pid=pid, name="integration step of " + name, **extra)
        ports.files.write_text(stages / f"{name}.json", json.dumps(row))
    assert running_batch_wos(ports, "ours") == {"a", "b", "c"}
    ports.clock.sleep(10)
    assert running_batch_wos(ports, "ours") == set()


@pytest.mark.parametrize("exit_code", [0, 2])
def test_buildq_consumes_request_once_and_only_for_matching_queue(ports, exit_code):
    agents = ports.home / "Library/LaunchAgents"
    ports.files.ensure_folder(agents)
    qdir = ports.buildq_dir()
    for label, queue in [("ours", qdir), ("foreign", qdir.parent / "other")]:
        plist = dict(Label=label, ProgramArguments=[str(ports.root / "bin/codeteam-buildq")],
                     EnvironmentVariables={"CODETEAM_QUEUE_DIR": str(queue)})
        ports.files.write(agents / f"{label}.plist", plistlib.dumps(plist))
    changed = ["bin/codeteam-buildq", "lib/dan/buildq/runner/main.py", "lib/dan/buildq/queue.py"]
    request_buildq_restart(ports, qdir, "1234567890abcd", changed)
    marker = qdir.parent / "restart/buildq.json"
    assert json.loads(ports.files.read_text(marker)) == dict(requested="now", requested_ts=ports.clock.now(),
                                                             tip="1234567890abcd", files=changed)
    assert not ports.files.exists(marker.with_suffix(".tmp"))
    team = SimpleNamespace(c=lambda key, default: default, m={}, notify=Mock())
    ports.proc.programs["launchctl"] = lambda request: (0, Result(exit_code))
    assert buildq_restart_step(ports, team)
    assert not ports.files.exists(marker)
    assert not buildq_restart_step(ports, team)
    argv = ["launchctl", "kickstart", "-k", "gui/501/ours"]
    assert [child.invocation.argv for child in ports.proc.processes.values()] == [tuple(argv)]
    message = (f"Could not restart ours at 1234567890: Command {argv!r} returned non-zero exit status 2.; "
               "restart it by hand") if exit_code else "Restarted ours for main 1234567890"
    team.notify.assert_called_once_with("orc", "NOTE", message)


@pytest.mark.parametrize("state,history,manifest,expected_last,expected_due,condition", [
    pytest.param(None, [], {}, "none", "due", None, id="missing-state-due"),
    pytest.param({"pid": 123, "state": "polling", "since": "earlier"},
                 [{"commit": "previous123456", "result": "fail"}], {"validate": "make validate"},
                 "previous12 fail", "not due", None, id="polling-not-due"),
    pytest.param({"pid": 123, "state": "waiting on lock", "commit": "abcdef0123456789", "since": "earlier"},
                 [{"commit": "oldcommit12345", "result": "fail"}, {"commit": "abcdef0123456789", "result_ids": ["proof"], "exit": 0}],
                 {}, "abcdef0123 pass", "not due", None, id="waiting-last-pass"),
    pytest.param({"pid": 123, "state": "validating", "commit": "abcdef0123456789", "since": "earlier"},
                 [{"commit": "previous123456", "result_ids": ["proof"], "exit": 2}], {}, "previous12 fail", "due", None, id="validating-last-fail"),
    pytest.param(None, [], {}, "none", "not due", "halted", id="halted"),
    pytest.param(None, [], {}, "none", "not due", "no-tier", id="no-tier"),
    pytest.param(None, [], {}, "none", "not due", "reserved-host", id="reserved-host"),
])
def test_runner_refusal_reports_status(ports, capsys, state, history, manifest, expected_last, expected_due, condition):
    tier = {"host": "remote", "path": "/clone", "suite": "check"}
    team = SimpleNamespace(dir=ports.root, root=ports.root, repo=ports.root / "repo", v55=True,
                           lab=True, m=manifest, cfg={} if condition == "no-tier" else {"validate": tier},
                           c=lambda key, default: default, notify=Mock(), manifest=ports.root / "team.toml")
    if condition == "halted":
        ports.files.ensure_folder(team.root / "team")
        ports.files.write_text(team.root / "team/HALTED", "")
    if condition == "reserved-host":
        ports.reservations = lambda run: SimpleNamespace(held=lambda host, now: {
            "host": "remote", "by": "other", "reason": "timed run", "since": now, "until": now + 1800,
        } if host == "remote" else None)
    ports.proc.programs["git"] = lambda request: (0, Result(0, stdout=b"abcdef0123456789\n"))
    if state:
        ports.files.write_text(team.dir / "validate-run.state.json", json.dumps(state))
    if history:
        ports.files.write_text(team.dir / "validation-results.jsonl", "".join(json.dumps(row) + "\n" for row in history))
    held = ports.files.lock(team.dir / "validate-run.lock")
    result = cmd_validate_run(ports, team, SimpleNamespace(once=True))
    ports.files.unlock(held)
    lines = capsys.readouterr().out.splitlines()
    assert result is None
    assert len(lines) == 3
    if state:
        for token in ("123", state["state"], "earlier"):
            assert token in lines[0]
        if "commit" in state:
            assert state["commit"][:10] in lines[0]
    else:
        assert "unknown" in lines[0] and "state not recorded" in lines[0]
    assert expected_last in lines[1]
    assert f"tip abcdef0123: {expected_due}" in lines[2]
    assert not [p for p in ports.proc.processes.values() if p.invocation.argv[0] != "git"]
    path = team.dir / "validation-results.jsonl"
    assert ([json.loads(line) for line in ports.files.read_text(path).splitlines()] if ports.files.exists(path) else []) == history


def test_runner_polling_changes_state_once(ports, capsys):
    manifest = {"validate": "make validate"}
    team = SimpleNamespace(dir=ports.root, root=ports.root, repo=ports.root / "repo", v55=True,
                           lab=True, m=manifest, cfg={}, c=lambda key, default: default,
                           notify=Mock(), manifest=ports.root / "team.toml")
    snapshots = []
    started = datetime.fromtimestamp(ports.clock.now()).astimezone().isoformat(timespec="seconds")
    sleep = ports.clock.sleep

    def stop_after_three(seconds):
        path = team.dir / "validate-run.state.json"
        snapshots.append(json.loads(ports.files.read_text(path)) if ports.files.exists(path) else None)
        sleep(seconds)
        if len(snapshots) == 3:
            ports.files.ensure_folder(team.dir / "restart")
            ports.files.write_text(team.dir / "restart/validate-run.json", json.dumps({"tip": "restart12345", "requested_ts": 1}))

    ports.clock.sleep = stop_after_three
    assert cmd_validate_run(ports, team, SimpleNamespace(once=False)) is None
    lines = [line for line in capsys.readouterr().out.splitlines() if "validation runner:" in line]
    assert len(lines) == 1
    assert "polling" in lines[0]
    assert snapshots == [{"pid": ports.pid, "state": "polling", "since": started}] * 3
    assert not ports.files.exists(team.dir / "validation-results.jsonl")


def test_runner_reports_validation_state_changes(ports, capsys):
    tier = {"host": "remote", "path": "/clone", "suite": "check"}
    team = SimpleNamespace(dir=ports.root, root=ports.root, repo=ports.root / "repo", v55=True,
                           lab=True, m={}, cfg={"validate": tier}, c=lambda key, default: default,
                           notify=Mock(), manifest=ports.root / "team.toml")
    ports.child_env = lambda **kwargs: kwargs
    observed = []
    started = datetime.fromtimestamp(ports.clock.now()).astimezone().isoformat(timespec="seconds")
    lock = ports.files.lock

    def observe_lock(path, **kwargs):
        if path.name == "validate.lock":
            state = team.dir / "validate-run.state.json"
            observed.append(json.loads(ports.files.read_text(state)) if ports.files.exists(state) else None)
        return lock(path, **kwargs)

    def git(request):
        if "push" in request.argv:
            state = team.dir / "validate-run.state.json"
            observed.append(json.loads(ports.files.read_text(state)) if ports.files.exists(state) else None)
            return 0, Result(1, stderr=b"push failed")
        return 0, Result(0, stdout=b"abcdef0123456789\n")

    ports.files.lock = observe_lock
    ports.proc.programs["git"] = git
    row = cmd_validate_run(ports, team, SimpleNamespace(once=True))
    lines = capsys.readouterr().out.splitlines()
    assert row["commit"] == "abcdef0123456789"
    assert any("waiting on lock" in line and "abcdef0123" in line for line in lines)
    assert any("validating" in line and "abcdef0123" in line for line in lines)
    assert any("Stage 6 validation" in line and "abcdef0123" in line and row["result"] in line for line in lines)
    assert observed[0] == {"pid": ports.pid, "state": "waiting on lock", "commit": "abcdef0123456789", "since": started}
    assert observed[1] == {"pid": ports.pid, "state": "validating", "commit": "abcdef0123456789", "since": started}


@pytest.mark.parametrize("old_state,completed", [
    ("validating", False), ("polling", False), pytest.param("validating", True, id="already-passed"),
])
def test_runner_recovers_prior_state(ports, capsys, old_state, completed):
    manifest = {"validate": "make validate"}
    team = SimpleNamespace(dir=ports.root, root=ports.root, repo=ports.root / "repo", v55=True,
                           lab=True, m=manifest, cfg={}, c=lambda key, default: default,
                           notify=Mock(), manifest=ports.root / "team.toml")
    state = {"pid": 123, "state": old_state, "since": "earlier"}
    if old_state == "validating":
        state["commit"] = "abcdef0123456789"
    path = team.dir / "validation-results.jsonl"
    if completed:
        state["since"] = "2026-12-21T10:00:00+00:00"
        passed = {"commit": "abcdef0123456789", "time": "2026-12-21T10:01:00+00:00", "result": "pass", "tests": []}
        ports.files.write_text(path, json.dumps(passed) + "\n")
    ports.files.write_text(team.dir / "validate-run.state.json", json.dumps(state))
    started = datetime.fromtimestamp(ports.clock.now()).astimezone().isoformat(timespec="seconds")
    assert cmd_validate_run(ports, team, SimpleNamespace(once=True)) is None
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()] if ports.files.exists(path) else []
    if completed:
        assert rows == [passed]
    elif old_state == "validating":
        assert len(rows) == 1
        row = rows[0]
        assert row["commit"] == "abcdef0123456789"
        assert row["result"] == "interrupted"
        assert "123" in row["detail"] and "earlier" in row["detail"]
        assert row["tests"] == [] and row["time"] == started
        assert validate_due(rows, "abcdef0123456789", ports.clock.now(), 3600)
    else:
        assert not rows
        assert "polling" in capsys.readouterr().out


@pytest.mark.parametrize("result", ["error", "toolchain", "broken", "unproven", "no checks"])
def test_retry_boundary(ports, result):
    rows = [dict(commit="tip", result=result, time="1970-01-01T00:00:00+00:00")]
    ports.clock.sleep(59)
    assert not validate_due(rows, "tip", ports.clock.now(), 60)
    ports.clock.sleep(1)
    assert validate_due(rows, "tip", ports.clock.now(), 60) == (result in ("error", "toolchain"))


@pytest.mark.parametrize("manifest,starts", [
    pytest.param({"validate": "make validate"}, False, id="top-level-validate"),
    pytest.param({}, True, id="no-validate"),
    pytest.param({"land": {"validate": {"host": "remote", "path": "/clone", "suite": "check"}}},
                 True, id="land-validate-table"),
])
def test_validate_run_manifest_switch(ports, manifest, starts):
    tier = {"host": "remote", "path": "/clone", "suite": "check"}
    team = SimpleNamespace(dir=ports.root, root=ports.root, repo=ports.root / "repo", v55=True,
                           lab=True, m=manifest, cfg=manifest.get("land", {"validate": tier}),
                           c=lambda key, default: default, notify=Mock(), manifest=ports.root / "team.toml")
    ports.child_env = lambda **kwargs: kwargs
    ports.proc.programs["/bin/sh"] = lambda request: (0, Result(0))
    ports.proc.programs["git"] = lambda request: (0, Result(1, stderr=b"push failed")) if "push" in request.argv else (0, Result(0, stdout=b"commit\n"))

    result = cmd_validate_run(ports, team, SimpleNamespace(once=True))
    if starts:
        assert result["commit"] == "commit"
        assert ports.files.exists(team.dir / "validation-results.jsonl")
    else:
        assert result is None
        assert not ports.proc.processes
        assert not ports.files.exists(team.dir / "validation-results.jsonl")
        team.notify.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation_queue, 'now')
    isolate(monkeypatch, validation_stages, 'now')

# codechi:test zit
"""Stage admission and service restart boundaries with independent in-memory process and file state."""
import json
import plistlib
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
    team = SimpleNamespace(m={"seats": {"orchestrator": "Orc-Dan2x"}}, notify=Mock())
    ports.proc.programs["launchctl"] = lambda request: (0, Result(exit_code))
    assert buildq_restart_step(ports, team)
    assert not ports.files.exists(marker)
    assert not buildq_restart_step(ports, team)
    argv = ["launchctl", "kickstart", "-k", "gui/501/ours"]
    assert [child.invocation.argv for child in ports.proc.processes.values()] == [tuple(argv)]
    message = (f"Could not restart ours at 1234567890: Command {argv!r} returned non-zero exit status 2.; "
               "restart it by hand") if exit_code else "Restarted ours for main 1234567890"
    team.notify.assert_called_once_with("Orc-Dan2x", "NOTE", message)


def test_runner_loses_nonblocking_lock_without_starting_a_job(ports, capsys):
    team = SimpleNamespace(dir=ports.root)
    held = ports.files.lock(team.dir / "validate-run.lock")
    assert cmd_validate_run(ports, team, SimpleNamespace(once=True)) is None
    assert capsys.readouterr().out == "a validation runner is already running\n"
    assert not ports.proc.processes
    ports.files.unlock(held)


@pytest.mark.parametrize("result,stopped", [
    pytest.param("error", False, id="error"), pytest.param("toolchain", False, id="toolchain"),
    pytest.param("broken", False, id="broken"), pytest.param("unproven", False, id="unproven"),
    pytest.param("queue fault", False, id="queue fault"), pytest.param("queue fault", True, id="stopped"),
])
def test_retry_boundary(ports, result, stopped):
    rows = [dict(commit="tip", result=result, time="1970-01-01T00:00:00+00:00")]
    if stopped:
        rows[0]["slot_stopped"] = True
    ports.clock.sleep(59)
    assert not validate_due(rows, "tip", ports.clock.now(), 60)
    ports.clock.sleep(1)
    assert validate_due(rows, "tip", ports.clock.now(), 60) == (result in ("error", "toolchain", "queue fault"))


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation_queue, 'now')
    isolate(monkeypatch, validation_stages, 'now')

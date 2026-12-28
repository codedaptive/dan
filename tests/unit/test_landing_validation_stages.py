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
from dan.landing.validation.stages import stage_admit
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


@pytest.mark.parametrize("state", ["dead", "zombie"])
def test_admission_prunes_dead_runs_and_cleans_up_on_error(ports, monkeypatch, state):
    stages = ports.root / "run/restart/stages"
    ports.files.ensure_folder(stages)
    pid = ports.proc.spawn_detached(["land"])
    dead = 900
    if state == "zombie":
        dead = ports.proc.spawn_detached(["land"])
        alive = ports.proc.pid_alive
        assert alive(dead)
        monkeypatch.setattr(ports.proc, "pid_alive", lambda other, **kwargs: other != dead and alive(other, **kwargs))
    for name, owner in [("live", pid), ("dead", dead)]:
        ports.files.write_text(stages / f"{name}.json", json.dumps(dict(pid=owner)))
    with pytest.raises(RuntimeError, match="interrupted"):
        with stage_admit(ports, "Stage 6", "validation at C"):
            assert not ports.files.exists(stages / "dead.json")
            assert json.loads(ports.files.read_text(stages / "42-0.json")) == dict(
                stage="Stage 6", name="validation at C", pid=42, started="now")
            token = ports.files.lock(stages.parent / ".lock", timeout=0)
            assert token is not None
            ports.files.unlock(token)
            raise RuntimeError("interrupted")
    assert list(ports.files.glob(stages, "*.json")) == [stages / "live.json"]


@pytest.mark.parametrize("exit_code, uid", [
    pytest.param(0, 501, id="success"),
    pytest.param(2, 501, id="failure"),
    pytest.param(0, None, id="no-uid"),
])
def test_buildq_consumes_request_once_and_only_for_matching_queue(ports, exit_code, uid):
    ports.uid = uid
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
    if uid is None:
        assert not ports.proc.processes
        message = "launchd is unavailable here, so ours was not restarted for main 1234567890; restart it by hand"
    else:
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

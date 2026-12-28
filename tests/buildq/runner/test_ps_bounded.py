# codechi:test zut
import pytest

from dan.buildq.process_table import process_table
from dan.buildq.ps_command import ps_command
from dan.model.errors import ProcessError
from dan.model.process import Result


@pytest.mark.parametrize("options, expected", [
    pytest.param({"missing": "missing"}, "missing", id="missing-answer"),
    pytest.param({"missing": "missing", "unknown": "unknown"}, "unknown", id="distinct-unknown"),
])
def test_ps_command_timeout(ports, options, expected):
    calls = []
    ports.proc.programs["ps"] = lambda call: (calls.append(call.argv) or 6, Result(0, b"cargo build"))
    started = ports.clock.now()
    assert ps_command(ports.proc, 123, **options) == expected
    assert ports.clock.now() - started == 5.0
    assert calls == [("ps", "-ww", "-o", "command=", "-p", "123")]


def test_process_table_timeout(ports):
    calls = []
    ports.proc.programs["ps"] = lambda call: (calls.append(call.argv) or 6, Result(0, b"123 1 0:01.00\n"))
    started = ports.clock.now()
    assert process_table(ports.proc) == {}
    assert ports.clock.now() - started == 5.0
    assert calls == [("ps", "-A", "-o", "pid=,ppid=,time=")]


def test_ps_guard_survivor(ports, tmp_path, monkeypatch):
    from dan.buildq.slot.ps_guard import PsGuard

    calls = []
    alive = [True]

    def run(argv, **kwargs):
        calls.append(argv)
        if len(calls) == 1:
            raise ProcessError("child 321 survived SIGKILL", pid=321)
        return Result(0, b"cargo build\n")

    monkeypatch.setattr(ports.proc, "run", run)
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid: pid == 321 and alive[0])
    path = tmp_path / "ps-survivor.pid"
    guard = PsGuard(ports.proc, ports.files, path)
    with pytest.raises(ProcessError):
        guard.run(["ps"])
    assert ps_command(guard, 123, unknown="unknown") == "unknown"
    restarted = PsGuard(ports.proc, ports.files, path)
    assert ps_command(restarted, 123, unknown="unknown") == "unknown"
    assert len(calls) == 1
    alive[0] = False
    assert ps_command(restarted, 123, unknown="unknown") == "cargo build"
    assert len(calls) == 2


@pytest.mark.parametrize("duration, state, reason", [
    pytest.param(6, "running", None, id="timeout-unknown"),
    pytest.param(0, "done", "the ccdan slot process ended without recording the tool's exit "
                 "(killed by SIGKILL, or its pid was reused)", id="nonzero-gone"),
])
def test_reconcile_slot_ps_unknown(world, runner, ports, duration, state, reason):
    ports.proc.programs["submitter"] = lambda call: (60, Result(0))
    pid = ports.proc.start_job(["submitter"], stream=False)
    world.put("T", kind="slot", state="running", tool="cargo", pid=pid, started=ports.clock.now())
    runner.jobs = {"T": world.read("T")}
    ports.proc.programs["ps"] = lambda call: (duration, Result(1))
    runner.reconcile()
    saved = world.read("T")
    assert saved["state"] == state
    assert saved.get("exit_reason") == reason
    if state == "running":
        ports.proc.programs["ps"] = lambda call: (0, Result(1))
        runner.reconcile()
        saved = world.read("T")
        assert saved["state"] == "done"
        assert saved["exit_reason"] == ("the ccdan slot process ended without recording the tool's exit "
                                        "(killed by SIGKILL, or its pid was reused)")


@pytest.mark.parametrize("method, state, fault, expected_calls", [
    pytest.param("descendants", "running", None, [(123,)], id="descendants-timeout"),
    pytest.param("kill_tree", "broken", "wall-time", [(201, 9), (202, 9)], id="slot-kid-kill-timeout"),
])
def test_enforce_slot_deadline_timeout(world, runner, ports, monkeypatch, method, state, fault, expected_calls):
    calls = []

    def timed_out(*args):
        calls.append(args)
        raise ProcessError("ps timed out", timeout=10)

    world.put("T", kind="slot", state="running", tool="cargo", pid=123, started=0)
    runner.jobs = {"T": world.read("T")}
    monkeypatch.setattr(ports.proc, "descendants", lambda pid: [201, 202])
    monkeypatch.setattr(ports.proc, method, timed_out)
    runner.enforce_slot_deadline(runner.jobs["T"], 10000)
    saved = world.read("T")
    assert saved["state"] == state
    assert saved.get("fault") == fault
    assert calls == expected_calls


@pytest.mark.parametrize("method", [pytest.param("kill_tree", id="term-timeout")])
def test_enforce_hang_timeout(world, runner, ports, monkeypatch, method):
    calls = []

    def timed_out(pid, sig):
        calls.append((pid, sig))
        raise ProcessError("ps timed out", timeout=10)

    world.put("T", kind="run", state="running", pid=123, started=0,
              env={"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "1"})
    runner.jobs = {"T": world.read("T")}
    monkeypatch.setattr(ports.proc, method, timed_out)
    for now in (0, 10, 20):
        runner.enforce_hang(runner.jobs["T"], now, {123: 0.0})
    assert calls == [(123, 15)]
    assert world.read("T")["stopped"] == 20
    runner.enforce_hang(runner.jobs["T"], 30, {123: 0.0})
    assert calls == [(123, 15), (123, 9)]

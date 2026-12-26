# codechi:test zit
import json

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_slot import run_slot
from dan.model.exit_fields import exit_fields
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("reap,wait_fault,marked,position,unrecorded,expected,calls", [
    pytest.param(None, False, False, None, False, 3, 1, id="ordinary-exit"),
    pytest.param("queued", False, False, None, False, 7, 2, id="reaped-then-restarted"),
    pytest.param("running", False, False, None, False, 7, 2, id="reaped-state-running"),
    pytest.param("queued", True, False, None, False, 75, 1, id="requeue-wait-fault"),
    pytest.param("queued", False, True, 3, False, 7, 1, id="always-reaped-queued"),
    pytest.param("running", False, True, 3, False, 7, 1, id="always-reaped-regranted"),
    pytest.param("wall-time", False, True, None, False, 7, 1, id="always-wall-time-stop"),
    pytest.param("wall-time", False, False, None, False, -9, 1, id="gated-wall-time-stop"),
    pytest.param("queued", False, False, 3, False, 7, 2, id="requeue-queue-full"),
    pytest.param("queued", True, False, None, True, 75, 1, id="requeue-fault-unrecorded"),
    pytest.param("queued", True, False, None, "locked", 75, 1, id="requeue-fault-lock-wait"),
    pytest.param("queued", False, True, None, "locked", 7, 1, id="always-reaped-lock-wait"),
])
def test_run_slot(ports, world, tmp_path, capsys, reap, wait_fault, marked, position, unrecorded, expected, calls):
    path = world.q / "slot.json"
    counter = tmp_path / "runs"
    world.put("slot", kind="slot", state="running", tool="ccjin", command=["ccjin", "prove"], requeued=1,
              **({"always": True} if marked else {}))
    world.write(world.beat, {"beat": ports.clock.now() - 120 if wait_fault else ports.clock.now()})
    ports.env[env_name("CODETEAM_BUILDQ_TICK")] = "0.1"
    signals = ForwardSignals(ports)
    invocations = []
    requeued_job = []

    def run(p, s, tool, args, log=None):
        invocations.append((p, s, tool, args, log))
        if marked or reap == "wall-time":
            with counter.open("a") as output:
                output.write("run\n")
        if reap == "wall-time":
            reason = "tool fault wall-time: ran past its wall time of 60 min"
            world.write(path, world.read("slot") | {"state": "broken", "reason": reason, "fault": "wall-time",
                                                    **exit_fields(-9, reason)})
            return -9
        if reap and len(invocations) == 1:
            world.write(path, world.read("slot") | {"state": reap, "requeued": 2, "position": position})
            if unrecorded == "locked":
                requeued_job.append(world.read("slot"))
                ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
                lock = ports.files.lock(world.q / ".lock")
                ports.clock.call_later(10, lambda: ports.files.unlock(lock))
            elif unrecorded:
                ports.files.read_only.add(world.q)
            if reap == "queued" and not wait_fault and unrecorded != "locked":
                ports.clock.call_later(0.1, lambda: world.write(path, world.read("slot") | {"state": "running"}))
            return -9
        return 7 if reap else 3

    assert run_slot(ports, signals, path, run, "ccjin", ["prove"]) == expected
    if marked or reap == "wall-time":
        assert counter.read_text().splitlines() == ["run"]
    assert invocations == [(ports, signals, "ccjin", ["prove"], world.q / "slot.log")] * calls
    saved = json.loads(ports.files.read_text(path))
    if reap == "wall-time":
        assert (saved["state"], saved["fault"], saved["exit"], saved["exit_reason"]) == (
            "broken", "wall-time", -9, "killed by SIGKILL")
        assert saved["reason"].startswith("tool fault wall-time")
    if marked:
        stderr = capsys.readouterr().err
        lines = stderr.splitlines()
        assert len(lines) == 1
        assert lines[0].startswith("ccdan slot: ")
        assert "ARGV started" in lines[0]
        if reap == "wall-time":
            assert "wall time" in lines[0]
        assert "The build queue is full" not in stderr
        if unrecorded == "locked":
            assert "could not be settled" in lines[0]
            assert saved == requeued_job[0]
            assert ports.files.exists(fault_log_path(ports.home))
            faults = ports.files.read_text(fault_log_path(ports.home)).splitlines()
            assert len(faults) == 1
            assert json.loads(faults[0])["reason"].startswith("lock-wait: gave up waiting for Q/.lock")
        else:
            assert saved["state"] not in ("queued", "running")
    elif reap == "wall-time":
        assert not any(line.startswith("ccdan slot: ") for line in capsys.readouterr().err.splitlines())
    elif wait_fault:
        lines = capsys.readouterr().err.splitlines()
        if unrecorded == "locked":
            assert ports.clock.monotonic() == pytest.approx(5.1)
            assert saved == requeued_job[0]
            faults = ports.files.read_text(fault_log_path(ports.home)).splitlines()
            assert len(faults) == 1
            assert json.loads(faults[0])["reason"].startswith("lock-wait: gave up waiting for Q/.lock")
        elif unrecorded:
            assert saved["state"] == "queued"
            assert len(lines) == 2
            assert all(line.startswith("ccdan slot: ") for line in lines)
            assert "tool fault requeue-wait" in lines[0]
            assert "could not record the fault" in lines[-1]
        else:
            assert saved["state"] == "broken"
            assert saved["reason"].startswith("tool fault requeue-wait:")
            assert saved["fault"] == "requeue-wait"
            assert saved["exit"] == "unknown"
            assert saved["exit_reason"] == saved["reason"]
            assert len(lines) == 1
            assert lines[0].startswith("ccdan slot: tool fault requeue-wait")
    else:
        assert (saved["state"], saved["exit"]) == ("done", expected)
        if position:
            stderr = capsys.readouterr().err
            assert "The build queue is full" in stderr
            assert "A build share is free. Starting." in stderr

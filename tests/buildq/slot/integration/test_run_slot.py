# codechi:test zit
import json

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_slot import run_slot


@pytest.mark.parametrize("reap,wait_fault,expected,calls", [
    pytest.param(None, False, 3, 1, id="ordinary-exit"),
    pytest.param("queued", False, 7, 2, id="reaped-then-restarted"),
    pytest.param("running", False, 7, 2, id="reaped-and-restarted-same-tick"),
    pytest.param("queued", True, 75, 1, id="requeue-wait-fault"),
])
def test_run_slot(ports, world, capsys, reap, wait_fault, expected, calls):
    path = world.q / "slot.json"
    world.put("slot", kind="slot", state="running", tool="ccjin", command=["ccjin", "prove"], requeued=1)
    world.write(world.beat, {"beat": ports.clock.now() - 120 if wait_fault else ports.clock.now()})
    ports.env["CODETEAM_BUILDQ_TICK"] = "0.1"
    signals = ForwardSignals(ports)
    invocations = []

    def run(p, s, tool, args, log=None):
        invocations.append((p, s, tool, args, log))
        if reap and len(invocations) == 1:
            world.write(path, world.read("slot") | {"state": reap, "requeued": 2})
            if reap == "queued" and not wait_fault:
                ports.clock.call_later(0.1, lambda: world.write(path, world.read("slot") | {"state": "running"}))
            return -9
        return 7 if reap else 3

    assert run_slot(ports, signals, path, run, "ccjin", ["prove"]) == expected
    assert invocations == [(ports, signals, "ccjin", ["prove"], world.q / "slot.log")] * calls
    saved = json.loads(ports.files.read_text(path))
    if wait_fault:
        assert saved["state"] == "broken"
        assert saved["reason"].startswith("tool fault requeue-wait:")
        assert saved["fault"] == "requeue-wait"
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert "tool fault requeue-wait" in lines[0]
    else:
        assert (saved["state"], saved["exit"]) == ("done", expected)

# codechi:test zit
import json

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.held_run import held_run
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("exits,record_exit,repeat,jin", [
    pytest.param([3], 3, False, None, id="exit-3"),
    pytest.param([-15], 143, False, None, id="sigterm"),
    pytest.param([5, 5], 5, True, None, id="repeat-work-remains"),
    pytest.param([4], 4, True, 2, id="repeat-jin2-exit-four"),
])
def test_held_run(ports, world, tmp_path, exits, record_exit, repeat, jin):
    record = tmp_path / "held.json"
    if jin is not None:
        manifest = ports.home / "example.toml"
        ports.files.write_text(manifest, f"[land]\njin = {jin}\n")
        ports.env.update({env_name("CODETEAM_MANIFEST"): str(manifest),
                          env_name("CODETEAM_QUEUE_DIR"): str(world.q)})
        world.put("T", kind="slot", state="running", pid=ports.pid, worktree=str(ports.cwd))
    calls = []

    def run(call):
        calls.append(call.argv)
        return 1, Result(exits[len(calls) - 1] if len(calls) <= len(exits) else 99)

    ports.proc.programs["ccjin"] = run
    options = {"repeat": True} if repeat else {}
    assert held_run(ports, ForwardSignals(ports), "T", str(record), "ccjin", ["prove"], **options) == exits[-1]
    assert calls == [("ccjin", "prove")] * len(exits)
    assert json.loads(ports.files.read_text(record)) == {
        "ticket": "T", "inherited": True, "submitted": None,
        "started": 1_800_000_000, "finished": 1_800_000_000 + len(exits),
        "waited_s": 0, "ran_s": len(exits), "exit": record_exit,
    }
    if jin == 2:
        reason = "ccjin prove exited 4: Jin's setup needs creator"
        job = world.read("T")
        assert (job["state"], job["exit"], job["reason"]) == ("broken", 4, reason)
        lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
        assert len(lines) == 1 and reason in lines[0]

# codechi:test zit
import json
from pathlib import Path

import pytest

from dan.buildq.slot.forward_signals import ForwardSignals
from dan.model.process import Result


@pytest.mark.parametrize("name,args,first,expected,retry", [
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 7, True, id="prove-requeues"),
    pytest.param("ccjin", ["prove"], 0, 0, False, id="prove-success"),
    pytest.param("cargo", ["build"], 4, 4, False, id="cargo-exit-four"),
])
def test_run_slot_job(ports, world, name, args, first, expected, retry):
    from dan.buildq.slot.run_slot_job import run_slot_job

    ports.cwd = Path("/work/team-x/project")
    ports.git.init(str(ports.cwd))
    ports.env["CODETEAM_BUILDQ_TICK"] = "0.1"
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    job_file = world.q / "original.json"
    world.put("original", kind="slot", state="running", tool=name, command=[name, *args],
              worktree=str(ports.cwd), pid=ports.pid)
    calls = []
    index_calls = []
    observed = []
    tool = f"/tools/{name}"

    def run(call):
        calls.append(list(call.argv))
        return 0, Result(first if len(calls) == 1 else 7)

    def grant():
        paths = [p for p in world.files.glob(world.q, "*.json") if p != job_file]
        assert len(paths) == 1
        row = json.loads(world.files.read_text(paths[0]))
        observed.append(row.copy())
        world.write(paths[0], row | {"state": "running"})

    class Index:
        def ready(self, folder):
            index_calls.append(folder)
            assert world.read("original")["state"] == "done"
            assert world.read("original")["exit"] == 4
            assert world.files.glob(world.q, "*.json") == [job_file]
            if len(index_calls) == 2:
                ports.clock.call_later(0.1, grant)
                return True
            return False

    ports.ting_index = Index()
    ports.proc.programs[tool] = run
    assert run_slot_job(ports, ForwardSignals(ports), job_file, tool, args) == expected
    original = world.read("original")
    assert (original["state"], original["exit"]) == ("done", first)
    assert calls == [[tool, *args]] * (2 if retry else 1)
    if retry:
        assert index_calls == ["/work/team-x/project", "/work/team-x/project"]
        assert len(observed) == 1
        assert observed[0]["state"] == "queued"
        assert observed[0]["front"] is True
        assert observed[0]["command"] == [name, *args]
        assert observed[0]["worktree"] == "/work/team-x/project"
        assert len(world.files.glob(world.q, "*.json")) == 2
        retried = world.read(observed[0]["ticket"])
        assert (retried["state"], retried["exit"]) == ("done", 7)
    else:
        assert not index_calls
        assert world.files.glob(world.q, "*.json") == [job_file]

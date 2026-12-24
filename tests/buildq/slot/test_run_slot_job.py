# codechi:test zut
from pathlib import Path

import pytest

from dan.buildq.slot.forward_signals import ForwardSignals
from dan.model.process import Result


@pytest.mark.parametrize("name,args,first,second,expected,retry", [
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 0, 0, True, id="prove-requeues"),
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 4, 4, True, id="prove-exits-four-twice"),
    pytest.param("ccjin", ["prove"], 0, 0, 0, False, id="prove-success"),
    pytest.param("cargo", ["build"], 4, 0, 4, False, id="cargo-exit-four"),
])
def test_run_slot_job(ports, world, name, args, first, second, expected, retry):
    from dan.buildq.slot.run_slot_job import run_slot_job

    ports.cwd = Path("/work/team-x/project")
    ports.git.init(str(ports.cwd))
    ports.env["CODETEAM_BUILDQ_TICK"] = "0.1"
    reports = []
    ports.report = reports.append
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
        if len(calls) == 2:
            row = world.read("original")
            assert row["state"] == "running" and not row.get("ting_wait")
            assert world.files.glob(world.q, "*.json") == [job_file]
        return 0, Result(first if len(calls) == 1 else second)

    def grant():
        row = world.read("original")
        observed.append(row.copy())
        assert row["state"] == "queued" and not row.get("ting_wait")
        assert world.files.glob(world.q, "*.json") == [job_file]
        world.write(job_file, row | {"state": "running", "started": ports.clock.now()})

    class Index:
        def ready(self, folder):
            index_calls.append(folder)
            row = world.read("original")
            assert row["state"] == "queued" and row["front"] is True
            assert row["started"] is None and row["ting_wait"] is True
            assert row.get("exit") != 4
            assert world.files.glob(world.q, "*.json") == [job_file]
            if len(index_calls) == 2:
                ports.clock.call_later(0.1, grant)
                return True
            return False

    ports.ting_index = Index()
    ports.proc.programs[tool] = run
    assert run_slot_job(ports, ForwardSignals(ports), job_file, tool, args) == expected
    original = world.read("original")
    assert (original["state"], original["exit"]) == ("done", expected)
    assert calls == [[tool, *args]] * (2 if retry else 1)
    assert world.files.glob(world.q, "*.json") == [job_file]
    assert [line for line in reports if "Ting's index" not in line] == []
    if retry:
        assert index_calls == ["/work/team-x/project", "/work/team-x/project"]
        assert len(observed) == 1
        assert observed[0]["front"] is True
        assert observed[0]["command"] == [name, *args]
        assert observed[0]["worktree"] == "/work/team-x/project"
    else:
        assert not index_calls


@pytest.mark.parametrize("scenario", [
    pytest.param("requeue-stalls", id="requeue-stalls"),
    pytest.param("ting-wait-clear-stalls", id="ting-wait-clear-stalls"),
    pytest.param("final-settle-stalls", id="final-settle-stalls"),
    pytest.param("queue-fails-in-retry", id="queue-fails-in-retry"),
])
def test_run_slot_job_retry_failure(ports, world, scenario):
    from dan.buildq.slot.run_slot_job import run_slot_job

    ports.cwd = Path("/work/team-x/project")
    ports.git.init(str(ports.cwd))
    ports.env.update(CODETEAM_BUILDQ_LOCK_WAIT="0.1", CODETEAM_BUILDQ_STALE="0")
    reports = []
    ports.report = reports.append
    world.files.lock(world.q / ".runner.lock")
    job_file = world.q / "original.json"
    world.put("original", kind="slot", state="running", tool="ccjin", pid=ports.pid)

    def hold():
        token = world.files.lock(world.q / ".lock")
        ports.clock.call_later(1 if scenario == "final-settle-stalls" else 0.15,
                               lambda: world.files.unlock(token))

    def run(call):
        if scenario == "requeue-stalls":
            hold()
        return 0, Result(4)

    class Index:
        def ready(self, folder):
            if scenario in ("ting-wait-clear-stalls", "final-settle-stalls"):
                hold()
            return True

    ports.ting_index = Index()
    ports.proc.programs["/tools/ccjin"] = run
    assert run_slot_job(ports, ForwardSignals(ports), job_file, "/tools/ccjin", ["prove"]) == 4
    row = world.read("original")
    if scenario == "final-settle-stalls":
        assert (row["state"], row["ting_wait"], row["pid"]) == ("queued", True, ports.pid)
        assert ports.clock.monotonic() < 1
    else:
        assert (row["state"], row["exit"]) == ("done", 4)
    reason = "quiet" if scenario == "queue-fails-in-retry" else "Q/.lock"
    assert sum(reason in report for report in reports) == (2 if scenario == "final-settle-stalls" else 1)

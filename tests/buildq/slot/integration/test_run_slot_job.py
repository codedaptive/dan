# codechi:test zit
import json
from pathlib import Path

import pytest

from dan.buildq.slot.forward_signals import ForwardSignals
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("name,args,first,second,expected,retry,index_mode,jin,has_worktree", [
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 0, 0, True, "ready", None, True, id="prove-requeues"),
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 4, 4, True, "ready", None, True, id="prove-exits-four-twice"),
    pytest.param("ccjin", ["prove", "--level", "zut", "--json"], 4, 0, 4, False, "ready", None, True,
                 id="json-exit-four-not-retried"),
    pytest.param("ccjin", ["prove"], 0, 0, 0, False, "ready", None, True, id="prove-success"),
    pytest.param("ccjin", ["prove"], 5, 0, 0, False, "ready", None, True, id="prove-five-repeat-success"),
    pytest.param("ccjin", ["prove"], 5, 5, 5, False, "ready", None, True, id="prove-five-repeat-remains"),
    pytest.param("cargo", ["build"], 4, 0, 4, False, "ready", None, True, id="cargo-exit-four"),
    pytest.param("ccjin", ["prove"], 4, 0, 0, True, "never", None, True, id="index-deadline"),
    pytest.param("ccjin", ["prove"], 4, 4, 4, True, "never", None, True, id="index-deadline-exits-four-twice"),
    pytest.param("ccjin", ["prove"], 4, 0, 0, True, "hangs", None, True, id="ccting-hangs"),
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 0, 4, False, "ready", 2, True, id="jin2-exit-four"),
    pytest.param("ccjin", ["prove", "--level", "zut", "--json"], 4, 0, 4, False, "ready", 2, True,
                 id="jin2-json-exit-four"),
    pytest.param("ccjin", ["plan"], 4, 0, 4, False, "ready", 2, True, id="jin2-non-prove-exit-four"),
    pytest.param("ccjin", ["prove"], 4, 0, 4, False, "ready", 2, False, id="jin2-no-worktree-exit-four"),
    pytest.param("ccjin", ["prove", "--level", "zut"], 4, 0, 0, True, "ready", 1, True, id="jin1-prove-requeues"),
])
def test_run_slot_job(ports, world, name, args, first, second, expected, retry, index_mode, jin, has_worktree):
    from dan.buildq.slot.run_slot_job import run_slot_job

    ports.cwd = Path("/work/team-x/project")
    ports.git.init(str(ports.cwd))
    ports.env[env_name("CODETEAM_BUILDQ_TICK")] = "0.1"
    if jin is not None:
        manifest = ports.home / "example.toml"
        ports.files.write_text(manifest, f"[land]\njin = {jin}\n")
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    reports = []
    ports.report = reports.append
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    through_entry = (jin == 1 and first == 4 and retry) or (first == 5 and name == "ccjin") or (
        first == 4 and "--json" in args and jin is None)
    events = []
    if through_entry:
        from dan.buildq.slot.client import command

        class SharedSync:
            def before_slot(self, cwd, env):
                events.append(("sync", cwd))
                env.pop("TEST_SYNC_HANDOFF")
                return True

        ports.ting_sync = lambda operation_id, env: SharedSync()
        ports.env.update({"ZONE_CCJIN": "/tools/ccjin", "TEST_SYNC_HANDOFF": "completed",
                          "KEEP_CHILD_VALUE": "kept", env_name("CODETEAM_QUEUE_DIR"): str(world.q)})
        ports.proc.programs["/tools/ccjin"] = lambda call: (
            events.append(("plan", dict(call.env))) or 0, Result(0))

        def initial_grant():
            path, = world.files.glob(world.q, "*.json")
            world.write(path, world.read(path.stem) | {"state": "running", "started": 1000.0,
                                                        "lane": "team", "lane_reason": "no stored time"})

        ports.clock.call_later(0.1, initial_grant)
        argv = command(ports, name, args)
        job_file = Path(argv[2])
        assert argv[3:] == ["/tools/ccjin", *args]
        ports.proc.env = dict(ports.env)
    else:
        job_file = world.q / "original.json"
        world.put("original", kind="slot", state="running", tool=name, command=[name, *args],
                  worktree=str(ports.cwd) if has_worktree else None, pid=ports.pid, started=1000.0,
                  lane="team", lane_reason="no stored time")
    calls = []
    index_calls = []
    observed = []
    tool = f"/tools/{name}"

    def run(call):
        calls.append(list(call.argv))
        if through_entry:
            events.append(("prove", dict(call.env)))
        if len(calls) == 2:
            row = world.read(job_file.stem)
            assert row["state"] == "running" and not row.get("ting_wait")
            assert world.files.glob(world.q, "*.json") == [job_file]
        return 0, Result(first if len(calls) == 1 else second)

    def grant():
        row = world.read(job_file.stem)
        observed.append(row.copy())
        assert row["state"] == "queued" and not row.get("ting_wait")
        assert world.files.glob(world.q, "*.json") == [job_file]
        world.write(job_file, row | {"state": "running", "started": ports.clock.now()})

    class Index:
        def ready(self, folder):
            index_calls.append(folder)
            row = world.read(job_file.stem)
            assert row["state"] == "queued" and row["front"] is True
            assert row["started"] is None and row["ting_wait"] is True and row["first_started"] == 1000.0
            assert row.get("exit") != 4
            assert world.files.glob(world.q, "*.json") == [job_file]
            if index_mode == "ready" and len(index_calls) == 2:
                ports.clock.call_later(0.1, grant)
                return True
            return False

    ports.ting_index = Index()
    if index_mode != "ready":
        ports.env[env_name("CODETEAM_BUILDQ_TING_WAIT")] = "60" if index_mode == "hangs" else "12"
        ports.env[env_name("CODETEAM_BUILDQ_STALE")] = "200"

        def grant_when_ready():
            if not world.read(job_file.stem).get("ting_wait"):
                grant()
            else:
                ports.clock.call_later(1, grant_when_ready)

        def guard():
            pytest.fail("Ting wait exceeded the bounded test deadline")

        ports.clock.call_later(1, grant_when_ready)
        ports.clock.call_later(130, guard)
    if index_mode == "hangs":
        from dan.buildq.slot.ting_index import TingIndex

        ports.ting_index = TingIndex(ports.proc, "ccting")
        ports.proc.programs["ccting"] = lambda call: (1000, Result(75))
    ports.proc.programs[tool] = run
    assert run_slot_job(ports, ForwardSignals(ports), job_file, tool, args) == expected
    original = world.read(job_file.stem)
    if jin == 2 and args[0] == "prove":
        assert (original["state"], original["exit"]) == ("broken", 4)
        assert original["reason"] == "ccjin prove exited 4: Jin's setup needs creator"
        lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
        assert len(lines) == 1 and "ccjin prove exited 4: Jin's setup needs creator" in lines[0]
        assert json.loads(lines[0])["tool"] == "ccjin"
        assert json.loads(lines[0])["folder"] == str(ports.cwd)
    else:
        assert (original["state"], original["exit"]) == ("done", expected)
        if jin == 2:
            assert original.get("reason") != "ccjin prove exited 4: Jin's setup needs creator"
            path = fault_log_path(ports.home)
            assert not ports.files.exists(path) or not ports.files.read_text(path)
    assert calls == [[tool, *args]] * (2 if retry or first == 5 else 1)
    if through_entry:
        assert [event[0] for event in events] == ["sync", "plan"] + ["prove"] * len(calls)
        assert events[0][1] == ports.cwd
        for _, child_env in events[1:]:
            assert "TEST_SYNC_HANDOFF" not in child_env
            assert child_env["KEEP_CHILD_VALUE"] == "kept"
    assert world.files.glob(world.q, "*.json") == [job_file]
    if retry:
        assert any(line.startswith("ccdan slot: waiting for Ting's index") for line in reports)
    remains = [line for line in reports if "Work remains in" in line]
    assert len(remains) == int(first == 5 and second == 5)
    other_reports = [line for line in reports if "Ting's index" not in line and line not in remains]
    if jin == 2:
        assert reports == ["ccdan slot: ccjin prove exited 4: Jin's setup needs creator"]
    elif index_mode == "ready":
        assert other_reports == []
    else:
        assert len(other_reports) == 1
        assert other_reports[0].startswith("tool fault ting-wait: ")
        assert "/work/team-x/project" in other_reports[0]
        if index_mode == "never":
            assert 12 <= ports.clock.monotonic() <= 25
        else:
            assert 60 <= ports.clock.monotonic() <= 100
    if retry:
        if index_mode == "ready":
            assert index_calls == ["/work/team-x/project", "/work/team-x/project"]
        assert len(observed) == 1
        assert "lane" not in observed[0] and "lane_reason" not in observed[0]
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
    ports.env.update({env_name("CODETEAM_BUILDQ_STALE"): "0", env_name("CODETEAM_BUILDQ_LOCK_WAIT"): "0.1"})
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
    if scenario == "final-settle-stalls":
        assert any(report.startswith("ccdan slot: could not record the build's exit in ") for report in reports)
        assert ports.files.exists(fault_log_path(ports.home))
        faults = ports.files.read_text(fault_log_path(ports.home)).splitlines()
        assert len(faults) == 1
        assert json.loads(faults[0])["reason"].startswith("lock-wait: gave up waiting for Q/.lock")
    else:
        assert any(report.startswith("ccdan slot: the ccjin retry of ") for report in reports)

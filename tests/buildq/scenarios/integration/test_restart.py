# codechi:test zit
"""Process adoption, settlement, pruning and crash windows across runner restarts."""
import pytest
from dan.buildq.runner.runner import Runner
from dan.paths.env_name import env_name
from dan.testing.buildq import child


def test_adopt_after_restart(world, runner, ports):
    ports.env[env_name("CODETEAM_BUILD_BUDGET")] = "1"
    for i in range(3):
        world.put(f"J{i+1}", submitted=1000+i)
    runner.tick()
    assert world.running() == ["J1"]
    first = world.read("J1")
    replacement = Runner(ports, world.q, world.conf)
    replacement.tick()
    assert world.read("J1")["env"] == first["env"] == {"FOO": "bar"}
    for ticket in ("J1", "J2", "J3"):
        assert world.running() == [ticket]
        world.finish(ticket)
        replacement.tick()
        row = world.read(ticket)
        assert (row["state"], row["exit"], row["result"], row["env"]) == ("done", 0, "PASS", {})
        assert world.files.exists(row["record"])
        assert len(world.marks[ticket]) == 1
    assert world.read("J1")["pid"] == first["pid"]


def test_tick_watches_adopted_child_after_settle(world, runner, ports, monkeypatch):
    pid = child(ports.proc, 0, duration=60)
    world.put("T", state="running", pid=pid, started=ports.clock.now(), cost=1,
              env={"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "1"})
    kills = []
    monkeypatch.setattr(ports.proc, "kill_tree", lambda target, sig: kills.append((target, sig)))
    monkeypatch.setattr(ports.proc, "cpu_seconds", lambda target: 0.0)
    replacement = Runner(ports, world.q, world.conf)
    assert replacement.tick() is True
    ports.clock.sleep(10)
    world.write(world.q / "T.json", world.read("T") | {
        "state": "done", "exit": 0, "reason": "completed", "finished": ports.clock.now(), "env": {}})
    replacement.watches.pop("T")
    assert replacement.tick() is True
    ports.clock.sleep(15)
    assert replacement.tick() is True
    assert kills == []
    ports.clock.sleep(5)
    assert replacement.tick() is True
    assert kills == [(pid, 15)]
    saved = world.read("T")
    assert (saved["state"], saved["exit"], saved["reason"]) == ("done", 0, "completed")
    ports.clock.sleep(40)
    assert replacement.tick() is False


@pytest.mark.parametrize("pid,record", [(None, None), (999, None), (999, "fresh"), (999, "old")])
def test_missing_child(world, runner, ports, pid, record):
    row = world.put("NP", state="running", started=900, pid=pid,
                    record_mtime=ports.clock.now() + (1 if record == "old" else -1))
    if record:
        world.write(row["record"], {"result": "FAIL", "exit": 1})
    for _ in range(2):
        runner.tick()
        saved = world.read("NP")
        if record == "fresh":
            assert (saved["state"], saved["result"], saved["exit"]) == ("done", "FAIL", 1)
        else:
            assert saved["state"] == "broken" and saved["reason"]
            if pid:
                assert saved["reason"] == "process gone without a fresh record"
        assert not world.marks


def test_slots_and_launch_failure(world, runner, ports):
    live = child(ports.proc, 0, 60)
    world.put("SD", kind="slot", pid=999)
    world.put("SL", kind="slot", pid=live, tool="test-child", env={"FOO": "bar"})
    world.put("SR", kind="slot", state="running", pid=998)
    world.put("B", tool="nonexistent")
    runner.tick()
    assert world.files.exists(world.beat)
    assert world.read("SD")["state"] == "broken" and world.read("SD")["reason"]
    assert world.read("SL")["state"] == "running" and world.read("SL")["env"] == {"FOO": "bar"}
    gone = world.read("SR")
    assert gone["state"] == "done" and gone["exit"] == "unknown" and "the ccdan slot process ended" in gone["exit_reason"]
    failed = world.read("B")
    assert failed["state"] == "broken" and failed["reason"] and failed["env"] == {}


@pytest.mark.parametrize("state", ["running", "done"])
def test_missing_environment_untouched(world, runner, state):
    row = world.put("N", state=state, finished=1)
    del row["env"]
    path = world.q / "N.json"
    world.write(path, row)
    before = world.files.read_bytes(path)
    runner.tick()
    assert world.files.exists(world.beat)
    assert world.files.read_bytes(path) == before


@pytest.mark.parametrize("age,kept", [(7200, False), (60, True)])
def test_retention(world, runner, ports, age, kept):
    world.files.write_atomic(world.conf, "retention_hours=1")
    world.put("T", state="done", finished=ports.clock.now()-age, env={})
    world.files.write_atomic(world.q / "T.log", "output")
    runner.tick()
    assert world.files.exists(world.beat)
    assert all(world.files.exists(world.q / f"T.{ext}") is kept for ext in ("json", "log"))


@pytest.mark.parametrize("adopted", [True, False])
@pytest.mark.parametrize("case", ["old", "restamped", "nested", "wait", "silent"])
def test_answers_and_silent_exit(world, runner, ports, adopted, case):
    row = world.put("T")
    if case != "silent":
        world.write(row["record"], {"result": "PASS", "exit": 0, "cpu_seconds": 1, "seconds": 1})
    runner.tick()
    if adopted:
        runner = Runner(ports, world.q, world.conf)
    ports.clock.sleep(1)
    if case == "restamped":
        world.finish("T")
    if case != "silent":
        prefix = {"nested": "some test output\n",
                  "wait": "zone-test: a run is already going in this worktree; waiting for its result\n"}.get(case, "")
        world.files.append(world.q / "T.log", prefix + "zone-test: PASS at 12:00 already recorded; not run again\n")
    ports.clock.sleep(60)
    runner.tick()
    saved = world.read("T")
    if case in ("nested", "silent"):
        assert saved["state"] == "broken" and not saved.get("answered")
        assert saved["reason"] == "process gone without a fresh record"
    else:
        assert saved["state"] == "done" and saved["result"] == "PASS" and saved["answered"]
        assert saved["exit"] == 0
    assert not world.files.exists(world.history)


def test_exit_survives_pid_reuse(runner, ports):
    pid = child(ports.proc, 7)
    runner.children["first"] = pid
    assert runner.ended({"ticket": "first"}) == (True, 7)
    # Settlement stalled after wait reaped the first child. The OS can reuse that pid.
    del ports.proc.processes[pid]
    runner.children["second"] = child(ports.proc, 0, duration=2)
    assert runner.children["second"] == pid
    assert runner.ended({"ticket": "second"}) == (False, None)
    assert runner.ended({"ticket": "first"}) == (True, 7)
    runner.forget_child("first")
    ports.clock.sleep(2)
    assert runner.ended({"ticket": "second"}) == (True, 0)

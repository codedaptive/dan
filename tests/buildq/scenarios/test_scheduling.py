# codechi:test zit
"""The scheduling, queue format and takeover scenarios formerly driven by buildq-sched."""
import json

import pytest
from dan.buildq.runner.main import main
from dan.testing.buildq import child, locked


def test_run_lifecycle(world, runner, ports):
    world.put("T1")
    runner.tick()
    assert world.read("T1")["env"] == {"FOO": "bar"}
    world.finish("T1")
    runner.tick()
    row = world.read("T1")
    assert set("ticket kind class key command worktree env team session submitted started finished pid state record cost "
               "estimated_start warm_lock test_flags tool record_mtime exit result reason fallback position".split()) <= row.keys()
    assert row["env"] == {} and row["started"] is not None and row["position"] is None
    assert (row["state"], row["exit"], row["result"], row["record_mtime"]) == ("done", 0, "PASS", None)
    assert not world.files.glob(world.q, "*.tmp")
    assert [json.loads(world.files.read_text(p)) for p in world.files.glob(world.q, "*.json")] == [row]
    call, = world.marks["T1"]
    assert call.env["FOO"] == "bar" and call.env["CODETEAM_SLOT_HELD"] == "1"
    assert call.env["CODETEAM_BUILDQ_TICKET"] == "T1" and call.nice == 10
    assert ports.proc.processes[row["pid"]].invocation == call and call.cwd == row["worktree"]
    heartbeat = json.loads(world.files.read_text(world.beat))
    assert {"pid", "beat", "budget", "used", "swap", "swap_max", "swap_hold"} <= heartbeat.keys()
    assert not {"load", "load_max", "load_hold"} & heartbeat.keys()
    assert abs(ports.clock.now() - heartbeat["beat"]) < 60
    assert not world.files.exists(world.q / "queue-runner.json")
    assert all(world.files.info(p).mode == 0o600 for p in world.files.glob(world.q, "*"))


@pytest.mark.parametrize("budget,front", [
    (1, False), (2, False), pytest.param(1, True, id="front-before-older"),
    pytest.param(1, "team-front", id="team-front-before-older"),
])
def test_class_order(world, runner, ports, budget, front):
    ports.env["CODETEAM_BUILD_BUDGET"] = str(budget)
    if front == "team-front":
        manifest = world.q.parent / "job.toml"
        ports.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
        ports.files.write_text(world.conf, "ccjin_slots = 1\n")
        env = {"CODETEAM_MANIFEST": str(manifest)}
        world.put("older", team="", worktree="/work/team-a/older", env=env, submitted=ports.clock.now())
        world.put("retry", team="", worktree="/work/team-b/retry", env=env,
                  submitted=ports.clock.now() + 1, front=True)
        runner.tick()
        assert (world.read("retry")["state"], world.read("older")["state"]) == ("running", "queued")
        return
    if front:
        world.put("older", submitted=1000)
        world.put("retry", submitted=1001, front=True)
        runner.tick()
        assert (world.read("retry")["state"], world.read("older")["state"]) == ("running", "queued")
        return
    world.put("D1")
    if budget == 2:
        world.put("D2")
        world.put("D3")
    runner.tick()
    if budget == 2:
        assert world.running() == ["D1", "D2"] and world.read("D3")["state"] == "queued"
        world.put("F1", "full", team="team-b")
    else:
        world.put("P1", "post")
        world.put("D2")
    runner.tick()
    if budget == 1:
        assert world.read("P1")["state"] == "running" and world.read("D2")["state"] == "queued"
        world.finish("P1")
    else:
        assert world.read("F1")["state"] == "running"
        world.finish("D2")
        world.finish("F1")
    ports.clock.sleep(1)
    world.finish("D1")
    runner.tick()
    if budget == 1:
        assert world.read("D2")["started"] >= world.read("D1")["finished"]
    else:
        assert world.read("F1")["started"] <= min(world.read(t)["finished"] for t in ["D1", "D2"])
        assert world.read("D3")["started"] > world.read("F1")["started"]


@pytest.mark.parametrize("budget,config,cls,count,limit", [
    ("6", "[classes.post]\nguaranteed=1\nceiling=2", "post", 3, 2),
    ("5", "budget=3", "dev", 5, 3),
    (None, "", "dev", 7, 6),
    (None, 'classes=3\nbudget="x"\nload_max=[1]', "dev", 7, 6),
    (None, "budget=" + "1"*400 + "\nload_max=10", "dev", 1, 1),
    ("1", "[classes.dev]\nguaranteed=" + "1"*400, "dev", 2, 1),
], ids=["ceiling", "configured", "default", "bad-types", "big-budget", "big-class"])
def test_budget(world, ports, budget, config, cls, count, limit):
    if budget:
        ports.env["CODETEAM_BUILD_BUDGET"] = budget
    world.files.write_atomic(world.conf, config)
    world.write(world.q / "BAD.json", {"ticket": "BAD"})
    for i in range(count):
        world.put(f"D{i+1}", cls, submitted=1000+i)
    assert main(ports, ["--once"]) == 0
    assert world.running() == [f"D{i+1}" for i in range(limit)]
    if count > limit:
        assert world.read(f"D{count}")["state"] == "queued"
    assert world.read("BAD") == {"ticket": "BAD"}
    hb = json.loads(world.files.read_text(world.beat))
    assert "load_max" not in hb
    assert hb["budget"] == (3 if config == "budget=3" else int(budget or 6))


def test_round_robin(world, ports, runner):
    ports.env["CODETEAM_BUILD_BUDGET"] = "2"
    for i, ticket in enumerate(["A1", "B1", "A2", "A3", "B2"]):
        world.put(ticket, team="team-" + ticket[0], submitted=1000+i)
        if i < 2:
            runner.tick()
            ports.clock.sleep(.1)
    runner.tick()
    assert world.running() == ["A1", "B1"]
    assert [world.read(t)["position"] for t in ("A2", "B2", "A3")] == [1, 2, 3]
    ports.env["CODETEAM_BUILD_BUDGET"] = "4"
    runner.tick()
    assert world.running() == ["A1", "A2", "B1", "B2"]
    assert world.read("A3")["state"] == "queued"


@pytest.mark.parametrize("key,cpu,cls,cost", [
    ("med", [50, 60, 10, 20, 30, 40, 50], "dev", 3), ("low", [2], "dev", 1),
    ("high", [90], "dev", 6), ("", [20], "dev", 2), ("none", [], "dev", 1), ("full", [], "full", 4)])
def test_pricing(world, runner, key, cpu, cls, cost):
    for value in cpu:
        world.files.append(world.history, json.dumps(dict(hkey=key or "suite build", cpu_seconds=value,
                                                         wall_seconds=10, finished=1)) + "\n")
    world.put("M1", cls, key=key, command=["build"])
    runner.tick()
    assert world.read("M1")["cost"] == pytest.approx(cost, abs=1e-9)


def test_estimate_refreshed(world, runner, ports):
    ports.env["CODETEAM_BUILD_BUDGET"] = "1"
    world.put("E1", key="k-est1")
    runner.tick()
    world.put("E2")
    runner.tick()
    row = world.read("E2")
    assert row["state"] == "queued" and row["position"] == 1 and row["estimated_start"] is None
    world.files.append(world.history, '{"hkey":"k-est1","cpu_seconds":2,"wall_seconds":5,"finished":1}\n')
    runner.tick()
    assert world.read("E2")["estimated_start"] == pytest.approx(world.read("E1")["started"] + 5, abs=.5)


@pytest.mark.parametrize("ting_wait,expected", [(True, "queued"), (False, "running")], ids=["index-wait", "ready"])
def test_index_wait_scheduling(world, runner, ports, ting_wait, expected):
    fields = {"ting_wait": True} if ting_wait else {}
    world.put("T1", kind="slot", tool="ccjin", command=["ccjin", "prove"], front=True,
              pid=child(ports.proc, 0, 60), **fields)
    runner.tick()
    assert world.read("T1")["state"] == expected


@pytest.mark.parametrize("hold", ["swap", "warm"])
def test_transient_hold(world, runner, ports, hold):
    load, lock = world.q / ".load", world.q / ".warm"
    ports.env["CODETEAM_BUILDQ_LOAD_FILE"] = str(load)
    world.files.write_atomic(load, "1 0.95" if hold == "swap" else "1 0.1")
    world.put("W1", warm_lock=str(lock) if hold == "warm" else None)
    with locked(world.files, lock):
        runner.tick()
        row = world.read("W1")
        assert row["state"] == "queued" and row["hold"] == hold and row["position"] == 1
        assert json.loads(world.files.read_text(world.beat))["swap_hold"] == (hold == "swap")
    world.files.write_atomic(load, "1 0.1")
    runner.tick()
    assert world.read("W1")["state"] == "running" and world.read("W1")["hold"] is None
    assert not json.loads(world.files.read_text(world.beat))["swap_hold"]


def test_standby(world, ports, capsys):
    world.files.remove_tree(world.q)
    assert main(ports, ["--once"]) == 0
    assert world.files.info(world.q).mode == 0o700
    assert not any(p.invocation.argv[0] == "tmutil" for p in ports.proc.processes.values())
    first = world.files.read_bytes(world.beat)
    token = world.files.lock(world.q / ".runner.lock")
    ports.pid += 1
    assert main(ports, ["--once"]) == 0
    assert capsys.readouterr() == ("", "") and world.files.read_bytes(world.beat) == first

    def release():
        assert world.files.read_bytes(world.beat) == first
        world.files.unlock(token)
    ports.clock.call_later(1, release)
    before = ports.clock.monotonic()
    assert main(ports, ["--standby", "--once"]) == 0
    assert ports.clock.monotonic() >= before + 1
    assert json.loads(world.files.read_text(world.beat))["pid"] == ports.pid


def test_many_finished(world, ports):
    for i in range(50):
        world.put(f"F{i}", state="done", finished=ports.clock.now(), env={})
    world.put("Q1")
    world.put("Q2", team="team-b")
    assert main(ports, ["--once"]) == 0
    assert world.running() == ["Q1", "Q2"]
    assert sum(world.read(f"F{i}")["state"] == "done" for i in range(50)) == 50

# codechi:test zit
import json

from dataclasses import replace

import pytest
from dan.buildq.runner import runner_start
from dan.buildq.runner.ccjin_admits import ccjin_admits
from dan.buildq.runner.constants import SHARES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.runner import Runner
from dan.model.queue import Config
from dan.testing.buildq import job


@pytest.fixture
def setup_runner(ports, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    runner = Runner(ports, q, tmp_path / "queue.toml")
    starts = []
    monkeypatch.setattr(runner_start, "warm_held", lambda files, path: path == "held")

    def spawn(self, job):
        starts.append(json.loads(ports.files.read_text(q / (job["ticket"] + ".json"))))
        return 12345

    monkeypatch.setattr(Runner, "spawn", spawn)
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)

    def setup(jobs, swap=0.0):
        for j in jobs:
            ports.files.write_atomic(q / (j["ticket"] + ".json"), json.dumps(j))
        runner.jobs = {j["ticket"]: j for j in jobs}
        return runner, cfg, Guard(swap=swap, swap_max=0.9), starts

    return setup


def teamless(ticket, worktree, **fields):
    """A job with no team field, whose team is read from its worktree path."""
    found = job(ticket, worktree=worktree, **fields)
    del found["team"]
    return found


def full_moot(n=8):
    return [job("m" + str(i), state="running") for i in range(n)]


SAME_PORT = {"worktree": "/tmp/test-worktree", "key": "one pkg/rust/x"}
POST = {"class": "post"}
FULL = {"kind": "slot", "tool": "ccjin", "command": ["ccjin", "prove", "--level", "zit", "--full", "--because", "x"]}
PLAIN = {"kind": "slot", "tool": "ccjin", "command": ["ccjin", "prove", "--level", "zut"]}
START_ROWS = {
    "idle-team-starts-over-full-budget": (full_moot() + [job("mq"), job("t", "team-tessera")], 0.0, [("t", "team")]),
    "guarantee-in-first-running-write": ([job("t", "team-tessera")], 0.0, [("t", "team")]),
    "running-team-gets-no-second-guaranteed-start": (
        full_moot(7) + [job("tr", "team-tessera", state="running"), job("tq", "team-tessera")], 0.0, []),
    "idle-team-reserves-nothing-from-shared-pool": (
        [job("m" + str(i), submitted=i) for i in range(10)], 0.0,
        [("m0", "team")] + [("m" + str(i), None) for i in range(1, 8)]),
    "warm-held-team-job-waits": ([job("t", "team-tessera", warm_lock="held")], 0.0, []),
    "unpriced-team-job-waits": ([job("t", "team-tessera", cost=None)], 0.0, []),
    "port-busy-team-job-waits": ([job("m", state="running", **SAME_PORT), job("t", "team-tessera", **SAME_PORT)],
                                 0.0, []),
    "whole-tree-job-waits-in-a-busy-worktree": (
        [job("m", state="running", worktree="/tmp/shared-worktree"),
         job("t", "team-tessera", worktree="/tmp/shared-worktree")], 0.0, []),
    "swap-held-team-job-waits": ([job("t", "team-tessera")], 0.95, []),
    "worktree-fallback-starts-over-budget": (
        full_moot() + [teamless("t", "/tmp/x/team-tessera/wo/a")], 0.0, [("t", "team")]),
    "worktree-fallback-with-running-team-waits": (
        full_moot(7) + [teamless("tr", "/tmp/x/team-tessera/wo/a", state="running"),
                        teamless("tq", "/tmp/x/team-tessera/wo/b")], 0.0, []),
    "two-teams-start-in-submission-order": (
        full_moot() + [job("late", "team-b", submitted=9), job("early", "team-a", submitted=2)], 0.0,
        [("early", "team"), ("late", "team")]),
    "team-guarantee-precedes-class-guarantee": (
        full_moot() + [job("land", None, **{"class": "land"}), job("team", "team-a", submitted=9)], 0.0,
        [("team", "team"), ("land", None)]),
    "team-guarantee-ignores-class-ceiling": (
        [job("p1", state="running", **POST), job("p2", state="running", **POST), job("t", "team-tessera", **POST)],
        0.0, [("t", "team")]),
    "class-loop-start-has-no-guarantee": ([job("m", state="running"), job("next")], 0.0, [("next", None)]),
    "cargo-slot-build-not-quick": (
        full_moot() + [job("q", kind="slot", tool="cargo", command=["cargo", "build"])], 0.0, []),
    "cargo-slot-check-not-quick": (
        full_moot() + [job("q", kind="slot", tool="cargo", command=["cargo", "check"])], 0.0, []),
    "quick-lane-run-three-history": (full_moot() + [job("q")], 0.0, [("q", "quick")]),
    "quick-lane-run-two-history": (full_moot() + [job("q")], 0.0, []),
    "quick-lane-run-median-sixty": (full_moot() + [job("q")], 0.0, []),
    "quick-lane-four-running": (
        full_moot() + [job("quick" + str(i), state="running", guarantee="quick") for i in range(4)]
        + [job("q")], 0.0, []),
    "quick-lane-pool-excludes-quick": (
        [job("quick" + str(i), state="running", guarantee="quick") for i in range(8)] + [job("q")],
        0.0, [("q", None)]),
    "quick-lane-oldest-first": (
        full_moot() + [job("quick" + str(i), state="running", guarantee="quick") for i in range(3)]
        + [job("a-late", submitted=9), job("z-early", submitted=2)], 0.0, [("z-early", "quick")]),
    "jin-slots-full-plain-prove-waits": (
        [job("p1", state="running", **PLAIN), job("p2", state="running", **PLAIN),
         job("p3", "team-b", **PLAIN)], 0.0, []),
    "long-lane-full-prove-beside-full-jin-slots": (
        [job("p1", state="running", **PLAIN), job("p2", state="running", **PLAIN),
         job("f", "team-a", **FULL)], 0.0, [("f", "long")]),
    "long-lane-plain-prove-gets-jin-slot": (
        [job("f", state="running", guarantee="long", **FULL), job("p1", state="running", **PLAIN),
         job("p2", "team-b", **PLAIN)], 0.0, [("p2", None)]),
    "long-lane-one-at-a-time": (
        [job("f1", state="running", guarantee="long", **FULL), job("f2", "team-b", **FULL)], 0.0, []),
    "share-leaves-out-full-proves": (
        [job("f", state="running", guarantee="long", **FULL), job("p1", state="running", **PLAIN, **{"class": "land"}),
         job("f2", "team-b", **FULL), job("p2", "team-c", **PLAIN, **{"class": "land"})], 0.0, [("p2", None)]),
    "long-lane-oldest-first": (
        [job("late", "team-a", submitted=9, **FULL), job("early", "team-b", submitted=2, **FULL)],
        0.0, [("early", "long")]),
}

HISTORY = {
    "quick-lane-run-three-history": {"q": [20, 30, 90]},
    "quick-lane-run-two-history": {"q": [20, 30]},
    "quick-lane-run-median-sixty": {"q": [20, 60, 90]},
    "quick-lane-four-running": {"q": [20, 30, 40]},
    "quick-lane-oldest-first": {"a-late": [20, 30, 40], "z-early": [20, 30, 40]},
}


# The cost of every running job after the decision, for rows that check the budget's accounting: eight moot jobs of
# cost 1 hold the whole budget of 8, and the idle team's start over it adds its own 1.
RUNNING_COST = {"idle-team-starts-over-full-budget": 9}


@pytest.mark.parametrize("row", START_ROWS)
def test_start_jobs(ports, setup_runner, row):
    jobs, swap, expected = START_ROWS[row]
    queued = [j["ticket"] for j in jobs if j["state"] == "queued"]
    runner, cfg, guard, starts = setup_runner(jobs, swap)
    if row in HISTORY:
        rows = [{"hkey": "k-" + ticket, "class": "dev", "cpu_seconds": wall, "wall_seconds": wall, "finished": i}
                for ticket, walls in HISTORY[row].items() for i, wall in enumerate(walls)]
        ports.files.write_atomic(runner.q.parent / "queue-history.jsonl", "".join(json.dumps(r) + "\n" for r in rows))
    runner.start_jobs(cfg, guard)
    absent = object()
    want = [(ticket, absent if guarantee is None else guarantee) for ticket, guarantee in expected]
    run_want = [(ticket, guarantee) for ticket, guarantee in want if runner.jobs[ticket]["kind"] != "slot"]
    assert [(s["ticket"], s.get("guarantee", absent)) for s in starts] == run_want
    assert all(s["state"] == "running" for s in starts)
    started = dict(want)
    for ticket in queued:
        assert runner.jobs[ticket]["state"] == ("running" if ticket in started else "queued"), ticket
    for ticket, guarantee in started.items():
        assert runner.jobs[ticket].get("guarantee", absent) == guarantee, ticket
        assert json.loads(ports.files.read_text(runner.q / f"{ticket}.json")).get("guarantee", absent) == guarantee, ticket
    if row in ("long-lane-plain-prove-gets-jin-slot", "share-leaves-out-full-proves"):
        saved = json.loads(ports.files.read_text(runner.q / "p2.json"))
        assert (saved["lane"], saved["lane_reason"]) == ("team", "no stored time")
    if row in RUNNING_COST:
        assert sum(j["cost"] for j in runner.jobs.values() if j["state"] == "running") == RUNNING_COST[row]


def test_heartbeat_contains_literal_team_counts_and_existing_fields(ports, setup_runner):
    jobs = [job("m", state="running"), job("mw", warm_lock="held"),
            job("t", None, worktree="/tmp/x/team-tessera/wo"),
            job("unknown", None, worktree="/tmp/x/other"), job("done", "team-old", "done")]
    runner, cfg, guard, _ = setup_runner(jobs)
    runner.write_heartbeat(cfg, guard, list(runner.jobs.values()))
    beat = json.loads(ports.files.read_text(runner.q.parent / "queue-runner.json"))
    assert beat.get("teams") == {"moot": {"running": 1, "waiting": 1},
                                 "tessera": {"running": 0, "waiting": 1},
                                 "-": {"running": 0, "waiting": 1}}
    assert beat["pid"] == ports.pid
    assert isinstance(beat["beat"], (int, float))
    assert {k: beat[k] for k in ("budget", "used", "swap", "swap_max", "swap_hold")} == {
        "budget": 8, "used": 1, "swap": 0.0, "swap_max": 0.9, "swap_hold": False}


@pytest.mark.parametrize("setting,limit", [("", 2), ("ccjin_slots = 1", 1), ("ccjin_slots = 0", 2)])
def test_jin_slots_shared_by_proofs_and_slot_clients(setup_runner, ports, tmp_path, setting, limit):
    from dan.buildq.runner.load_config import load_config

    manifest = tmp_path / "jin-team.toml"
    ports.files.write_text(manifest, "[land]\njin = 2")
    jobs = [job("running", state="running", jin2=True),
            job("slot", "team-a", kind="slot", tool="ccjin"),
            job("proof", "team-b", env={"CODETEAM_MANIFEST": str(manifest)}),
            job("other", "team-c")]
    runner, _, guard, starts = setup_runner(jobs)
    ports.files.write_text(runner.conf, setting)
    runner.start_jobs(load_config(ports, runner.conf), guard)
    assert sum(j["state"] == "running" for t, j in runner.jobs.items() if t != "other") == limit
    assert runner.jobs["other"]["state"] == "running"


@pytest.mark.parametrize("cls,running,waiting,slots,share,expected", [
    pytest.param("land", ["land"] * 6, ["dev"], 8, 2, False, id="land-reserves-dev-share"),
    pytest.param("dev", ["land"] * 6, ["dev"], 8, 2, True, id="dev-takes-reserved-share"),
    pytest.param("land", ["land"] * 8, ["dev"], 8, 2, False, id="full-refuses-land"),
    pytest.param("dev", ["land"] * 8, ["dev"], 8, 2, False, id="full-refuses-dev"),
    pytest.param("land", ["land"] * 6, ["land"], 8, 2, True, id="idle-dev-lends-share"),
    pytest.param("dev", ["dev"] * 2, ["land"], 8, 2, False, id="dev-reserves-land-share"),
    pytest.param("land", ["dev"] * 2, ["land"], 8, 2, True, id="land-takes-reserved-share"),
    pytest.param("land", ["land"] * 7, [], 8, 2, True, id="idle-dev-lends-last-slot"),
    pytest.param("land", [], ["dev"], 2, 2, True, id="clamped-share-keeps-a-land-slot"),
    pytest.param("dev", ["land"], ["dev"], 2, 2, True, id="clamped-share-admits-dev"),
    pytest.param("dev", [], ["land"], 1, 2, True, id="one-slot-admits-dev"),
    pytest.param("land", [], ["dev"], 1, 2, True, id="one-slot-admits-land"),
    pytest.param("post", ["full"] * 6, ["dev"], 8, 2, False, id="other-classes-share-land-side"),
    pytest.param("land", ["land"] * 7, ["dev"], 8, -1, True, id="negative-share-clamped-to-zero"),
])
def test_ccjin_admits(cls, running, waiting, slots, share, expected):
    assert ccjin_admits(cls, running, waiting, slots, share) is expected


CCJIN_SHARE_START_ROWS = {
    "land-fills-its-share-dev-starts-to-its-share": (10, 4, {"land": 6, "dev": 2}),
    "dev-idle-land-takes-every-slot": (10, 0, {"land": 8, "dev": 0}),
    "land-idle-dev-takes-every-slot": (0, 10, {"land": 0, "dev": 8}),
}


@pytest.mark.parametrize("row", CCJIN_SHARE_START_ROWS)
def test_ccjin_share_starts(setup_runner, row):
    land, dev, expected = CCJIN_SHARE_START_ROWS[row]
    classes = ["land"] * land + ["dev"] * dev
    jobs = [job(f"slot-{i}", "team-a", kind="slot", tool="ccjin", submitted=i + 1, **{"class": cls})
            for i, cls in enumerate(classes)]
    runner, cfg, guard, _ = setup_runner(jobs)
    runner.start_jobs(replace(cfg, ccjin_slots=8), guard)
    assert {cls: sum(j["state"] == "running" and j["class"] == cls for j in runner.jobs.values())
            for cls in ("land", "dev")} == expected

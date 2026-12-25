# codechi:test zit
import json

from dataclasses import replace

import pytest
from dan.buildq.runner import runner_start
from dan.buildq.runner.constants import SHARES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.runner import Runner
from dan.model.queue import Config
from dan.paths.env_name import env_name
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


def _ccjin_jobs(land, dev):
    classes = ["land"] * land + ["dev"] * dev
    return [job(f"slot-{i}", "team-a", kind="slot", tool="ccjin", submitted=i + 1, **{"class": cls})
            for i, cls in enumerate(classes)]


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
    "team-guarantee-bypasses-jin-share": (
        [job("a", "team-a", state="running", kind="slot", tool="ccjin"),
         job("b", "team-b", submitted=1, kind="slot", tool="ccjin"),
         job("c", "team-c", submitted=2, kind="slot", tool="ccjin", **POST)], 0.0, [("b", "team")]),
    "quick-lane-bypasses-jin-share": (
        [job("a", "team-a", state="running", kind="slot", tool="ccjin"),
         job("c", "team-c", state="running"),
         job("q", "team-a", submitted=1, env={env_name("CODETEAM_MANIFEST"): "~/jin-team.toml"}),
         job("p", "team-c", submitted=2, kind="slot", tool="ccjin", **POST)], 0.0, [("q", "quick")]),
    "budget-held-dev-jin-leaves-its-share": (
        [job("m", "team-a", state="running", cost=8),
         job("l", "team-b", state="running", kind="slot", tool="ccjin", **{"class": "land"}),
         job("d", "team-a", kind="slot", tool="ccjin"),
         job("p", "team-b", kind="slot", tool="ccjin", **POST)], 0.0, [("p", None)]),
    "ceiling-held-post-jin-leaves-its-share": (
        [job("d1", "team-a", state="running", kind="slot", tool="ccjin"),
         job("d2", "team-b", state="running", kind="slot", tool="ccjin"),
         job("p1", "team-c", state="running", **POST), job("p2", "team-c", state="running", **POST),
         job("q", "team-c", kind="slot", tool="ccjin", **POST),
         job("d", "team-a", kind="slot", tool="ccjin")], 0.0, [("d", None)]),
    "land-fills-its-share-dev-starts-to-its-share": (
        _ccjin_jobs(10, 4), 0.0,
        [("slot-0", "team"), ("slot-1", None), ("slot-2", None), ("slot-3", None),
         ("slot-4", None), ("slot-5", None), ("slot-10", None), ("slot-11", None)]),
    "dev-idle-land-takes-every-slot": (
        _ccjin_jobs(10, 0), 0.0,
        [("slot-0", "team"), ("slot-1", None), ("slot-2", None), ("slot-3", None),
         ("slot-4", None), ("slot-5", None), ("slot-6", None), ("slot-7", None)]),
    "land-idle-dev-takes-every-slot": (
        _ccjin_jobs(0, 10), 0.0,
        [("slot-0", "team"), ("slot-1", None), ("slot-2", None), ("slot-3", None),
         ("slot-4", None), ("slot-5", None), ("slot-6", None), ("slot-7", None)]),
}

HISTORY = {
    "quick-lane-bypasses-jin-share": {"q": [20, 30, 40]},
    "quick-lane-run-three-history": {"q": [20, 30, 90]},
    "quick-lane-run-two-history": {"q": [20, 30]},
    "quick-lane-run-median-sixty": {"q": [20, 60, 90]},
    "quick-lane-four-running": {"q": [20, 30, 40]},
    "quick-lane-oldest-first": {"a-late": [20, 30, 40], "z-early": [20, 30, 40]},
}

RUNNING_COST = {"idle-team-starts-over-full-budget": 9}
RUNNING_BY_CLASS = {
    "land-fills-its-share-dev-starts-to-its-share": {"land": 6, "dev": 2},
    "dev-idle-land-takes-every-slot": {"land": 8, "dev": 0},
    "land-idle-dev-takes-every-slot": {"land": 0, "dev": 8},
}
CFG_OVERRIDE = {row: {"ccjin_slots": 8} for row in RUNNING_BY_CLASS} | {
    "team-guarantee-bypasses-jin-share": {"ccjin_slots": 2},
    "quick-lane-bypasses-jin-share": {"ccjin_slots": 2},
    "budget-held-dev-jin-leaves-its-share": {"ccjin_slots": 2},
    "ceiling-held-post-jin-leaves-its-share": {"ccjin_slots": 3},
}


@pytest.mark.parametrize("row", START_ROWS)
def test_start_jobs(ports, setup_runner, row):
    jobs, swap, expected = START_ROWS[row]
    queued = [j["ticket"] for j in jobs if j["state"] == "queued"]
    runner, cfg, guard, starts = setup_runner(jobs, swap)
    if row == "quick-lane-bypasses-jin-share":
        ports.files.write_text(ports.expand("~/jin-team.toml"), "[land]\njin = 2")
    cfg = replace(cfg, **CFG_OVERRIDE.get(row, {}))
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
    if row in RUNNING_BY_CLASS:
        assert {cls: sum(j["state"] == "running" and j["class"] == cls for j in runner.jobs.values())
                for cls in ("land", "dev")} == RUNNING_BY_CLASS[row]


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
            job("proof", "team-b", env={env_name("CODETEAM_MANIFEST"): str(manifest)}),
            job("other", "team-c")]
    runner, _, guard, starts = setup_runner(jobs)
    ports.files.write_text(runner.conf, setting)
    runner.start_jobs(load_config(ports, runner.conf), guard)
    assert sum(j["state"] == "running" for t, j in runner.jobs.items() if t != "other") == limit
    assert runner.jobs["other"]["state"] == "running"

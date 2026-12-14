import json
import time

import pytest

from dan.model.queue import Config


def job(ticket, team="team-moot", state="queued", submitted=1, **fields):
    return {"ticket": ticket, "team": team, "state": state, "kind": "run", "class": "dev",
            "key": "k-" + ticket, "command": [], "submitted": submitted, "cost": 1,
            "tool": "unused", "record": None, "env": {}, "worktree": f"/tmp/wt-{ticket}", **fields}


def first_then(first, after):
    seen = set()

    def probe(key):
        if key in seen:
            return after
        seen.add(key)
        return first

    return probe


@pytest.mark.parametrize("steps,probe_factory", [
    pytest.param([([job("a", warm_lock="held")], 0.0, [("a", "warm", None, "held")])],
                 lambda: (first_then(True, False), None), id="warm-race"),
    pytest.param([([job("a", worktree="tree"), job("r", state="running", worktree="tree")],
                   0.0, [("a", "tree", "r", "python")])],
                 lambda: (None, lambda j, probe=first_then("python", "other"):
                          "python" if j["ticket"] == "r" else probe(j["ticket"])), id="port-race"),
    pytest.param([
        ([job("a"), job("b")], 0.95, [("a", "swap", None, 0.95), ("b", "swap", None, 0.95)]),
    ], None, id="first-decision"),
    pytest.param([
        ([job("a")], 0.95, [("a", "swap", None, 0.95)]),
        ([job("a")], 0.95, []),
    ], None, id="unchanged"),
    pytest.param([
        ([job("a")], 0.95, [("a", "swap", None, 0.95)]),
        ([job("a")], 0.97, []),
    ], None, id="value-only-change"),
    pytest.param([
        ([job("a", worktree="tree", port="python"),
          job("r1", state="running", worktree="tree", port="python")], 0.0, [("a", "tree", "r1", "python")]),
        ([job("a", worktree="tree", port="python"),
          job("r2", state="running", worktree="tree", port="python")], 0.0, [("a", "tree", "r2", "python")]),
    ], None, id="new-holder"),
    pytest.param([
        ([job("a")], 0.95, [("a", "swap", None, 0.95)]),
        ([job("a", state="running")], 0.95, []),
        ([job("a")], 0.95, [("a", "swap", None, 0.95)]),
    ], None, id="ticket-returns"),
    pytest.param([
        ([job("a", worktree="tree", port="python"),
          job("r1", state="running", worktree="tree", port="python"),
          job("bad", **{"class": "bogus"})], 0.0, [("a", "tree", "r1", "python")]),
    ], None, id="bogus-class"),
])
def test_log_holds(buildq, tmp_path, capsys, steps, probe_factory):
    runner = buildq.Runner(tmp_path / "queue", tmp_path / "queue.toml")
    cfg = Config(budget=8, shares=buildq.SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    warm, port = probe_factory() if probe_factory else (None, None)
    warm = warm or (lambda path: path == "held")
    port = port or (lambda j: j.get("port"))
    log = tmp_path / "buildq-holds.log"
    seen = 0
    for jobs, swap, expected in steps:
        runner.jobs = {j["ticket"]: j for j in jobs}
        runner.log_holds(cfg, buildq.Guard(swap, 0.9), warm, port)
        contents = log.read_text() if log.exists() else ""
        all_lines = contents.splitlines()
        lines = [json.loads(line) for line in all_lines[seen:]]
        seen = len(all_lines)
        assert [(line["ticket"], line["hold"], line["behind"], line["value"]) for line in lines] == expected
        assert capsys.readouterr().err == ""
        for line in lines:
            assert line["event"] == "hold"
            assert isinstance(line["time"], (int, float))
            assert line["hkey"] == {"a": "k-a", "b": "k-b"}[line["ticket"]]
            assert line["worktree"] == {j["ticket"]: j["worktree"] for j in jobs}[line["ticket"]]


def test_log_holds_restart(buildq, tmp_path, capsys):
    q, conf = tmp_path / "queue", tmp_path / "queue.toml"
    cfg = Config(budget=8, shares=buildq.SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    log = q.parent / "buildq-holds.log"
    snapshots = []
    for _ in range(2):
        runner = buildq.Runner(q, conf)
        runner.jobs = {"a": job("a")}
        runner.log_holds(cfg, buildq.Guard(0.95, 0.9), lambda _: False, lambda _: None)
        snapshots.append(log.read_text().splitlines() if log.exists() else [])
    assert len(snapshots[0]) == 1
    assert len(snapshots[1]) == 2
    assert snapshots[1][0] == snapshots[0][0]
    assert [json.loads(line)["ticket"] for line in snapshots[1]] == ["a", "a"]
    assert capsys.readouterr().err == ""


def test_log_holds_retention(buildq, tmp_path, capsys):
    q, conf = tmp_path / "queue", tmp_path / "queue.toml"
    cfg = Config(budget=8, shares=buildq.SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    log = q.parent / "buildq-holds.log"
    now = time.time()
    old = {"event": "hold", "time": now - 25 * 3600, "ticket": "old", "hkey": "k-old",
           "worktree": "/tmp/wt-old", "hold": "swap", "behind": None, "value": 0.95}
    kept = {"event": "hold", "time": now - 25 * 3600, "ticket": "kept", "hkey": "k-kept",
            "worktree": "/tmp/wt-kept", "hold": "swap", "behind": None, "value": 0.95}
    recent = {"event": "hold", "time": now - 23 * 3600, "ticket": "recent", "hkey": "k-recent",
              "worktree": "/tmp/wt-recent", "hold": "swap", "behind": None, "value": 0.95}
    log.write_text("".join(json.dumps(line) + "\n" for line in (old, kept, recent)))
    runner = buildq.Runner(q, conf)
    runner.jobs = {"a": job("a"), "kept": job("kept", state="done", finished=now)}
    runner.log_holds(cfg, buildq.Guard(0.95, 0.9), lambda _: False, lambda _: None)
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    assert [line["ticket"] for line in lines] == ["kept", "recent", "a"]
    assert lines[:2] == [kept, recent]
    assert capsys.readouterr().err == ""

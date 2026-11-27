import json

import pytest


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
    cfg = buildq.Config(budget=8, shares=buildq.SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    warm, port = probe_factory() if probe_factory else (None, None)
    warm = warm or (lambda path: path == "held")
    port = port or (lambda j: j.get("port"))
    for jobs, swap, expected in steps:
        runner.jobs = {j["ticket"]: j for j in jobs}
        runner.log_holds(cfg, buildq.Guard(swap, 0.9), warm, port)
        lines = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
        assert [(line["ticket"], line["hold"], line["behind"], line["value"]) for line in lines] == expected
        for line in lines:
            assert line["event"] == "hold"
            assert isinstance(line["time"], (int, float))
            assert line["hkey"] == {"a": "k-a", "b": "k-b"}[line["ticket"]]
            assert line["worktree"] == {j["ticket"]: j["worktree"] for j in jobs}[line["ticket"]]

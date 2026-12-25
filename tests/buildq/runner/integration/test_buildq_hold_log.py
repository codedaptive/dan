# codechi:test zit
import json

import pytest
from dan.buildq.runner.constants import SHARES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.runner import Runner
from dan.model.queue import Config
from dan.testing.buildq import job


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
    pytest.param([
        ([job("a", kind="slot", tool="ccjin", command=["ccjin", "prove"])],
         0.95, [("a", "lane", None, None)]),
    ], None, id="lane-hold-line"),
    pytest.param([
        ([job("a", kind="slot", tool="ccjin", command=["ccjin", "prove"], submitted=1),
          job("b", submitted=2), job("r", state="running", cost=8)],
         0.0, [("a", "lane", None, None), ("b", "budget", None, {"used": 8, "cost": 1, "budget": 8})]),
    ], None, id="regular-not-behind-lane"),
    pytest.param([
        ([job("r", state="running", kind="slot", tool="ccjin", **{"class": "land"}),
          job("a", kind="slot", tool="ccjin"),
          job("b", kind="slot", tool="ccjin", **{"class": "post"})],
         0.0, [("b", "share", None, {"slots": 2, "running": 1})]),
    ], None, id="share-hold-line"),
    pytest.param([
        ([job("a", team="team-a", kind="slot", tool="ccjin", command=["ccjin", "prove"],
              lane_reason="team slot busy"),
          job("r", team="team-a", state="running", lane="team", kind="slot", tool="ccjin",
              command=["ccjin", "prove"])], 0.0, [("a", "lane", "r", "team slot busy")]),
    ], None, id="lane-behind-team-holder"),
])
def test_log_holds(ports, tmp_path, capsys, steps, probe_factory):
    runner = Runner(ports, tmp_path / "queue", tmp_path / "queue.toml")
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    warm, port = probe_factory() if probe_factory else (None, None)
    warm = warm or (lambda path: path == "held")
    port = port or (lambda j: j.get("port"))
    log = tmp_path / "buildq-holds.log"
    seen = 0
    for jobs, swap, expected in steps:
        runner.jobs = {j["ticket"]: j for j in jobs}
        runner.log_holds(cfg, Guard(swap, 0.9), warm, port)
        contents = ports.files.read_text(log) if ports.files.exists(log) else ""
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


def test_log_holds_restart(ports, tmp_path, capsys):
    q, conf = tmp_path / "queue", tmp_path / "queue.toml"
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    log = q.parent / "buildq-holds.log"
    snapshots = []
    for _ in range(2):
        runner = Runner(ports, q, conf)
        runner.jobs = {"a": job("a")}
        runner.log_holds(cfg, Guard(0.95, 0.9), lambda _: False, lambda _: None)
        snapshots.append(ports.files.read_text(log).splitlines() if ports.files.exists(log) else [])
    assert len(snapshots[0]) == 1
    assert len(snapshots[1]) == 2
    assert snapshots[1][0] == snapshots[0][0]
    assert [json.loads(line)["ticket"] for line in snapshots[1]] == ["a", "a"]
    assert capsys.readouterr().err == ""


def test_log_holds_retention(ports, tmp_path, capsys):
    q, conf = tmp_path / "queue", tmp_path / "queue.toml"
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    log = q.parent / "buildq-holds.log"
    now = ports.clock.now()
    old = {"event": "hold", "time": now - 25 * 3600, "ticket": "old", "hkey": "k-old",
           "worktree": "/tmp/wt-old", "hold": "swap", "behind": None, "value": 0.95}
    kept = {"event": "hold", "time": now - 25 * 3600, "ticket": "kept", "hkey": "k-kept",
            "worktree": "/tmp/wt-kept", "hold": "swap", "behind": None, "value": 0.95}
    recent = {"event": "hold", "time": now - 23 * 3600, "ticket": "recent", "hkey": "k-recent",
              "worktree": "/tmp/wt-recent", "hold": "swap", "behind": None, "value": 0.95}
    ports.files.write_atomic(log, "".join(json.dumps(line) + "\n" for line in (old, kept, recent)))
    runner = Runner(ports, q, conf)
    runner.jobs = {"a": job("a"), "kept": job("kept", state="done", finished=now)}
    runner.log_holds(cfg, Guard(0.95, 0.9), lambda _: False, lambda _: None)
    lines = [json.loads(line) for line in ports.files.read_text(log).splitlines()]
    assert [line["ticket"] for line in lines] == ["kept", "recent", "a"]
    assert lines[:2] == [kept, recent]
    assert capsys.readouterr().err == ""

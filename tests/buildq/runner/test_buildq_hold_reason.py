# codechi:test zit
import pytest
from dan.buildq.runner.constants import CLASSES, SHARES
from dan.buildq.runner.guard import Guard
from dan.model.queue import Config
from dan.testing.buildq import job


@pytest.mark.parametrize("target,jobs,heads,swap,expected", [
    pytest.param(job("q"), [], [], 0.0, None, id="no-head"),
    pytest.param(job("q", cost=None, warm_lock="held"), [], [], 0.95,
                 ("swap", None, 0.95), id="swap"),
    pytest.param(job("q", cost=None, warm_lock="held"), [], [], 0.0,
                 ("unpriced", None, None), id="unpriced"),
    pytest.param(job("q", warm_lock="held", worktree="tree"),
                 [job("r", state="running", worktree="tree")], [], 0.0,
                 ("warm", None, "held"), id="warm"),
    pytest.param(job("q", worktree="tree", port="python"),
                 [job("r", state="running", worktree="tree", port="python")], [], 0.0,
                 ("tree", "r", "python"), id="tree-same-port"),
    pytest.param(job("q", worktree="tree", port="python"),
                 [job("r", state="running", worktree="tree", port="*")], [], 0.0,
                 ("tree", "r", "python"), id="tree-whole-worktree"),
    pytest.param(job("q"),
                 [job("r", state="running", cost=6),
                  job("quick", state="running", cost=99, guarantee="quick"),
                  job("land", cost=2, **{"class": "land"})],
                 [job("q"), job("land", cost=2, **{"class": "land"})], 0.0,
                 ("budget", None, {"used": 6, "cost": 1, "budget": 8}), id="budget-reservation"),
    pytest.param(job("q", **{"class": "post"}),
                 [job("r1", state="running", **{"class": "post"}),
                  job("r2", state="running", **{"class": "post"})],
                 [job("q", **{"class": "post"})], 0.0,
                 ("ceiling", None, {"running": 2, "ceiling": 2}), id="ceiling"),
    pytest.param(job("q", cost=7, submitted=2),
                 [job("r", state="running", cost=7), job("head", cost=2)],
                 [job("head", cost=2)], 0.0,
                 ("budget", "head", {"used": 7, "cost": 2, "budget": 8}), id="behind-head"),
])
def test_hold_reason(ports, target, jobs, heads, swap, expected):
    from dan.buildq.runner.hold_reason import hold_reason

    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    by_class = {cls: next((h for h in heads if h["class"] == cls), None) for cls in CLASSES}
    assert hold_reason(ports.rules, target, [target, *jobs], by_class, cfg, Guard(swap, 0.9),
                       lambda path: path == "held", lambda j: j.get("port")) == expected

# codechi:test zut
import pytest

from dan.buildq.runner.jin_lanes import JinLanes
from dan.buildq.runner.lane_hold import lane_hold
from dan.buildq.runner.lane_order import lane_order
from dan.testing.buildq import job


@pytest.mark.parametrize("data,expected", [
    pytest.param({"jin_pool_slots": 2, "pool_cutoff_min": 7.5}, (2, 7.5), id="configured"),
    pytest.param({}, (4, 5.0), id="missing-keys"),
])
def test_jin_lanes_from_table(data, expected):
    lanes = JinLanes.from_table(data)
    assert (lanes.pool_slots, lanes.cutoff_min) == expected


@pytest.mark.parametrize("items,pool_slots,expected", [
    pytest.param([("R", "team-a", "running", "team", 100, 10, 1),
                  ("Q", "team-a", "queued", None, None, 10, 1)], 4, {"Q": 700}, id="team-slot-frees"),
    pytest.param([("R", "team-a", "running", "team", 100, 10, 1),
                  ("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q", "team-a", "queued", None, None, 1, 1)], 1, {"Q": 220}, id="pool-frees-first"),
    pytest.param([("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q", "team-a", "queued", None, None, 10, 1)], 4, {"Q": None}, id="long-skips-pool"),
    pytest.param([("R", "team-a", "running", "team", 100, 10, 1),
                  ("Q1", "team-a", "queued", None, None, 10, 1),
                  ("Q2", "team-a", "queued", None, None, 10, 2)], 4, {"Q1": 700, "Q2": 1300}, id="team-chain"),
    pytest.param([("R", "team-a", "running", "team", 100, None, 1),
                  ("Q", "team-a", "queued", None, None, 10, 1)], 4, {"Q": None}, id="running-no-estimate"),
    pytest.param([("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q1", "team-c", "queued", None, None, 1, 1),
                  ("Q2", "team-d", "queued", None, None, 1, 2)], 1, {"Q1": None, "Q2": None}, id="pool-chain"),
    pytest.param([("R", "team-a", "running", "team", 100, None, 1),
                  ("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q", "team-a", "queued", None, None, 1, 1)], 1, {"Q": 220}, id="team-unknown-pool-full"),
    pytest.param([("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q1", "team-a", "queued", None, None, 1, 1),
                  ("Q2", "team-a", "queued", None, None, 1, 2)], 1, {"Q1": None, "Q2": 220},
                 id="free-team-then-unknown"),
    pytest.param([("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q", "team-a", "queued", None, None, 1, 1),
                  ("S", "team-a", "done", None, 0, 1, 1)], 1, {"Q": None}, id="overran-skips-pool"),
    pytest.param([("R", "team-a", "running", "team", 100, 10, 1),
                  ("Q", "team-a", "queued", None, None, 1, 1)], 4, {"Q": None}, id="pool-has-room"),
    pytest.param([("P", "team-b", "running", "pool", 100, 2, 1),
                  ("Q1", "team-c", "queued", None, None, 1, 1),
                  ("Q2", "team-d", "queued", None, None, 1, 2)], 2, {"Q1": None, "Q2": None},
                 id="pool-room-then-full"),
])
def test_lane_starts(items, pool_slots, expected):
    jobs = [job(ticket, team=team, state=state, lane=lane, started=started, jin_estimate_min=estimate,
                submitted=submitted, kind="slot", tool="ccjin", command=["ccjin", "prove"],
                **({"finished": 400, "worktree": "/tmp/wt-Q"} if ticket == "S" else {}))
            for ticket, team, state, lane, started, estimate, submitted in items]
    assert JinLanes(pool_slots=pool_slots, cutoff_min=5).starts(lane_order(jobs), jobs) == expected


@pytest.mark.parametrize("holder_lane,reason,expected", [
    pytest.param("team", "team slot busy", ("lane", "H", "team slot busy"), id="holder"),
    pytest.param("pool", "team slot busy", ("lane", None, "team slot busy"), id="pool-not-holder"),
    pytest.param(None, None, ("lane", None, None), id="no-reason"),
])
def test_lane_hold(holder_lane, reason, expected):
    queued = job("Q", team="team-a", kind="slot", tool="ccjin", command=["ccjin", "prove"], lane_reason=reason)
    jobs = [queued]
    if holder_lane:
        jobs.append(job("H", team="team-a", state="running", kind="slot", tool="ccjin",
                        command=["ccjin", "prove"], lane=holder_lane))
    assert lane_hold(queued, jobs) == expected

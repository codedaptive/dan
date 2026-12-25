# codechi:test zit
import json

import pytest
from dan.adapters.files import LocalFiles
from dan.buildq.runner.constants import SHARES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.jin_lanes import JinLanes
from dan.buildq.runner.runner import Runner
from dan.model.queue import Config
from dan.testing.buildq import job


@pytest.mark.parametrize(
    "slots, pool_slots, cutoff, front, expected",
    [
        pytest.param(12, 1, 3, False, {
            "a-wait": ("queued", None, "team slot busy"),
            "b-short": ("running", "pool", "estimate 2 min under cutoff"),
            "b-long": ("running", "team", "estimate 20 min over cutoff"),
        }, id="reserved-and-pool"),
        pytest.param(1, 1, 3, False, {
            "a-wait": ("queued", None, None),
            "b-short": ("queued", None, None),
            "b-long": ("queued", None, None),
        }, id="total-cap"),
        pytest.param(12, 1, 1, False, {
            "a-wait": ("queued", None, "team slot busy"),
            "b-short": ("running", "team", "estimate 2 min over cutoff"),
            "b-long": ("queued", None, "team slot busy"),
        }, id="configured-cutoff"),
        pytest.param(12, 0, 3, False, {
            "a-wait": ("queued", None, "team slot busy"),
            "b-short": ("running", "team", "estimate 2 min under cutoff"),
            "b-long": ("queued", None, "team slot busy"),
        }, id="configured-pool"),
        pytest.param(12, 0, 3, True, {
            "a-wait": ("queued", None, "team slot busy"),
            "b-short": ("queued", None, "pool and team slot busy"),
            "b-long": ("running", "team", "estimate 20 min over cutoff"),
        }, id="front-before-older"),
    ],
)
def test_jin_lanes(ports, tmp_path, slots, pool_slots, cutoff, front, expected):
    ports.files = LocalFiles()
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    runner = Runner(ports, q, tmp_path / "queue.toml")
    runner.jin_lanes = JinLanes.from_table({"jin_pool_slots": pool_slots, "pool_cutoff_min": cutoff})
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24,
                 slot_cost=1, ccjin_slots=slots)
    common = {"kind": "slot", "tool": "ccjin", "command": ["ccjin", "prove", "--level", "zut"]}
    jobs = [
        job("a-running", "team-a", state="running", worktree="/x/team-a/wo/z/r1",
            jin_estimate_min=30.0, lane="team", started=1, **common),
        job("a-wait", "team-a", submitted=2, worktree="/x/team-a/wo/z/r2",
            jin_estimate_min=30.0, **common),
        job("b-short", "team-b", submitted=3, worktree="/x/team-b/wo/z/r2",
            jin_estimate_min=2.0, **common),
        job("b-long", "team-b", submitted=4, worktree="/x/team-b/wo/z/r3",
            jin_estimate_min=20.0, front=front, **common),
    ]
    for item in jobs:
        ports.files.write_atomic(q / f"{item['ticket']}.json", json.dumps(item))
    runner.jobs = {item["ticket"]: item for item in jobs}

    runner.start_jobs(cfg, Guard(swap=0.0, swap_max=0.9))

    for ticket, (state, lane, reason) in expected.items():
        saved = json.loads(ports.files.read_text(q / f"{ticket}.json"))
        assert saved["state"] == state, ticket
        if lane is not None:
            assert saved.get("lane") == lane, ticket
        if reason is not None:
            assert saved.get("lane_reason") == reason, ticket


def test_tick_loads_jin_lanes_from_queue_toml(ports, tmp_path):
    ports.files = LocalFiles()
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    ports.files.write_atomic(tmp_path / "queue.toml", "jin_pool_slots = 1\npool_cutoff_min = 3\n")
    runner = Runner(ports, q, tmp_path / "queue.toml")

    runner.tick()

    assert (runner.jin_lanes.pool_slots, runner.jin_lanes.cutoff_min) == (1, 3)

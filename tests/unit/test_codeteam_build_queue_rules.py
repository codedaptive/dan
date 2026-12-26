# codechi:test zut
from dataclasses import fields
from functools import partial

import pytest

from dan.buildq import admission, artifacts, capacity, process_table, prune, settlement, targets
from dan.buildq.dependencies import Rules
from dan.buildq.job_port import job_port
from dan.buildq.rules import queue_rules
from dan.paths import worktree
from dan.timefmt import hang


EXPECTED = {
    "settled_env": settlement.settled_env,
    "clean_settled_env": settlement.clean_settled_env,
    "class_pick": admission.class_pick,
    "pool_admits": admission.pool_admits,
    "tree_busy": worktree.tree_busy,
    "team_slot": admission.team_slot,
    "team_counts": admission.team_counts,
    "startable": worktree.startable,
    "job_port": job_port,
    "settings": hang.settings,
    "watch": hang.HangWatch,
    "tree_cpu": process_table.tree_cpu,
    "free_gib": capacity.disk_free_gib,
    "runner_down_note": settlement.runner_down_note,
    "order_trees": artifacts.order_trees,
    "sweep_stale_targets": targets.sweep_stale_targets,
    "prune_reused_trees": prune.prune_reused_trees,
    "pool_totals": admission.pool_totals,
    "busy_teams": admission.busy_teams,
}


@pytest.mark.parametrize("field, expected", EXPECTED.items(), ids=EXPECTED.keys())
def test_queue_rules(field, expected):
    assert {f.name for f in fields(Rules)} == EXPECTED.keys()
    rules = queue_rules()
    assert isinstance(rules, Rules)
    actual = getattr(rules, field)
    if field == "job_port":
        assert isinstance(actual, partial)
        assert actual.func is expected
        assert actual.args == ()
        assert actual.keywords == {"cache": {}}
    else:
        assert actual is expected

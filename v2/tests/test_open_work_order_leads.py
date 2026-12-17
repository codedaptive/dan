# codechi:test rit
"""Select active leads from session evidence, normalized worktree paths and activity."""
from pathlib import Path
from unittest.mock import patch

import pytest
from dan.patrol.lead_state import open_work_order_leads

NOW = 1_000_000.0
T = object()
TREE = Path("/wo/alpha/one")


@pytest.fixture
def live_helpers(patrol_inputs):
    ports = patrol_inputs(TREE)
    with patch.object(ports.ledger, "landing_holds", return_value=False) as holds, \
            patch.object(ports.ledger, "someone_inside", return_value=False) as inside, \
            patch.object(ports.ledger, "last_activity", return_value=NOW - 180) as activity:
        yield ports, holds, inside, activity


def record(tree, **fields):
    return {"wo": "wo-one", "zone": "alpha", "tree": str(tree), **fields}


def test_recent_activity_counts_as_live(live_helpers):
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE)], set(), NOW, {}) == ["wo-one"]


def test_someone_inside_counts_despite_old_activity(live_helpers):
    _, inside, activity = live_helpers[1:]
    inside.return_value = True
    activity.return_value = NOW - 7200
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE)], set(), NOW, {}) == ["wo-one"]


def test_other_lane_is_excluded_without_activity_checks(live_helpers):
    holds, inside, activity = live_helpers[1:]
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE, zone="beta")], set(), NOW, {}) == []
    holds.assert_not_called()
    inside.assert_not_called()
    activity.assert_not_called()


def test_queued_for_landing_is_excluded(live_helpers):
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE, queued=True)], set(), NOW, {}) == []


def test_held_work_order_is_excluded(live_helpers):
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE, held=True)], set(), NOW, {}) == []


@pytest.mark.parametrize("name", ["docs-update", "revert-update"])
def test_live_docs_and_revert_work_orders_count(live_helpers, name):
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE, wo=name)], set(), NOW, {}) == [name]


def test_missing_tree_is_excluded(live_helpers):
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record("/wo/alpha/missing")], set(), NOW, {}) == []


def test_skipped_resolved_tree_is_excluded(live_helpers):
    records = [record("/wo/alpha/other/../one")]
    assert open_work_order_leads(live_helpers[0], T, "alpha", records, {Path("/wo/alpha/one")}, NOW, {}) == []


def test_landing_holds_excludes_tree(live_helpers):
    live_helpers[1].return_value = True
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE)], set(), NOW, {}) == []


def test_old_unoccupied_tree_is_excluded(live_helpers):
    live_helpers[3].return_value = NOW - 7200
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE)], set(), NOW, {}) == []


def test_activity_at_dead_threshold_is_not_recent(live_helpers):
    live_helpers[3].return_value = NOW - 3600
    assert open_work_order_leads(live_helpers[0], T, "alpha", [record(TREE)], set(), NOW, {}) == []


def test_two_records_for_same_tree_count_once(live_helpers):
    records = [record(TREE, wo="first"), record("/wo/alpha/other/../one", wo="second")]
    assert open_work_order_leads(live_helpers[0], T, "alpha", records, set(), NOW, {}) == ["first"]

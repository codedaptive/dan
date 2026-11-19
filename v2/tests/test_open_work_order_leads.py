"""Unit tests for live work-order lead selection (D590)."""
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.open_work_order_leads import open_work_order_leads  # noqa: E402
from codeteam2.team import v1  # noqa: E402

NOW = 1_000_000.0
T = object()


@pytest.fixture
def live_helpers():
    with patch.object(v1, "PATROL_DEAD_MIN", 60), \
            patch.object(v1, "_landing_holds", return_value=False) as holds, \
            patch.object(v1, "_someone_inside", return_value=False) as inside, \
            patch.object(v1, "_last_activity", return_value=NOW - 180) as activity:
        yield holds, inside, activity


def record(tree, **fields):
    return {"wo": "wo-one", "zone": "alpha", "tree": str(tree), **fields}


def test_recent_activity_counts_as_live(tmp_path, live_helpers):
    assert open_work_order_leads(T, "alpha", [record(tmp_path)], set(), NOW) == ["wo-one"]


def test_someone_inside_counts_despite_old_activity(tmp_path, live_helpers):
    _, inside, activity = live_helpers
    inside.return_value = True
    activity.return_value = NOW - 7200
    assert open_work_order_leads(T, "alpha", [record(tmp_path)], set(), NOW) == ["wo-one"]


def test_other_lane_is_excluded_without_activity_checks(tmp_path, live_helpers):
    holds, inside, activity = live_helpers
    assert open_work_order_leads(T, "alpha", [record(tmp_path, zone="beta")], set(), NOW) == []
    holds.assert_not_called()
    inside.assert_not_called()
    activity.assert_not_called()


def test_queued_for_landing_is_excluded(tmp_path, live_helpers):
    assert open_work_order_leads(T, "alpha", [record(tmp_path, queued=True)], set(), NOW) == []


def test_held_work_order_is_excluded(tmp_path, live_helpers):
    assert open_work_order_leads(T, "alpha", [record(tmp_path, held=True)], set(), NOW) == []


@pytest.mark.parametrize("name", ["docs-update", "revert-update"])
def test_docs_and_revert_work_orders_are_excluded(tmp_path, live_helpers, name):
    assert open_work_order_leads(T, "alpha", [record(tmp_path, wo=name)], set(), NOW) == []


def test_missing_tree_is_excluded(tmp_path, live_helpers):
    assert open_work_order_leads(T, "alpha", [record(tmp_path / "missing")], set(), NOW) == []


def test_skipped_resolved_tree_is_excluded(tmp_path, live_helpers):
    tree = tmp_path / "tree"
    tree.mkdir()
    assert open_work_order_leads(T, "alpha", [record(tree / ".." / "tree")], {tree.resolve()}, NOW) == []


def test_landing_holds_excludes_tree(tmp_path, live_helpers):
    live_helpers[0].return_value = True
    assert open_work_order_leads(T, "alpha", [record(tmp_path)], set(), NOW) == []


def test_old_unoccupied_tree_is_excluded(tmp_path, live_helpers):
    live_helpers[2].return_value = NOW - 7200
    assert open_work_order_leads(T, "alpha", [record(tmp_path)], set(), NOW) == []


def test_activity_at_dead_threshold_is_not_recent(tmp_path, live_helpers):
    live_helpers[2].return_value = NOW - 3600
    assert open_work_order_leads(T, "alpha", [record(tmp_path)], set(), NOW) == []


def test_two_records_for_same_tree_count_once(tmp_path, live_helpers):
    records = [record(tmp_path, wo="first"), record(tmp_path / ".", wo="second")]
    assert open_work_order_leads(T, "alpha", records, set(), NOW) == ["first"]

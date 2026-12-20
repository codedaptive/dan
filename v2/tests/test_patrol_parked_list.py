# codechi:test zut
import pytest

from dan.model.patrol import WAKES
from dan.patrol.parked_list import parked_list


@pytest.mark.parametrize(
    "records,last,expected",
    [
        pytest.param(
            [
                {"wo": "ting-sync", "zone": "edges", "tree": "tree-ting", "held": {
                    "at": "2026-12-18T09:30:00+01:00", "because": "waits for ting-sync-stop"}},
                {"wo": "ordinary", "zone": "loop", "tree": "tree-ordinary", "queued": True},
                {"wo": "alpha", "zone": "core", "tree": "tree-alpha", "held": {
                    "at": "2026-12-17T14:05:42-05:00", "because": "waits for review"}},
            ],
            None,
            "HELD ON PURPOSE: alpha (core, since 2026-12-17 14:05): waits for review; "
            "ting-sync (edges, since 2026-12-18 09:30): waits for ting-sync-stop",
            id="due-and-listed",
        ),
        pytest.param(
            [{"wo": "ting-sync", "zone": "edges", "tree": "tree-ting", "held": {
                "at": "2026-12-18T09:30:00+01:00", "because": "waits for ting-sync-stop"}}],
            200000.0 - 86400,
            "HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): waits for ting-sync-stop",
            id="due-after-a-day",
        ),
        pytest.param(
            [{"wo": "ting-sync", "zone": "edges", "tree": "tree-ting", "held": {
                "at": "2026-12-18T09:30:00+01:00", "because": "waits for ting-sync-stop"}}],
            200000.0 - 3600,
            None,
            id="not-due-yet",
        ),
        pytest.param(
            [{"wo": "ordinary", "zone": "loop", "tree": "tree-ordinary", "queued": True}],
            None,
            None,
            id="nothing-held",
        ),
        pytest.param(
            [{"wo": "repo-hold", "zone": "loop", "tree": "tree-repo", "held": {
                "at": "2026-12-18T09:30:00+01:00", "because": "repo-ignored-files; waits for jin-edges-land"}}],
            None,
            "HELD ON PURPOSE: repo-hold (loop, since 2026-12-18 09:30): "
            "repo-ignored-files; waits for jin-edges-land",
            id="names-its-event",
        ),
    ],
)
def test_parked_list(records, last, expected):
    result = parked_list(records, last, 200000.0)
    assert result == expected
    if result is not None:
        assert all(wake not in result for wake in WAKES)

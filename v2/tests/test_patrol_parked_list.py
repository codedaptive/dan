# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.patrol import WAKES
from dan.patrol.parked_lines import parked_lines
from dan.patrol.parked_list import parked_list
from dan.scheduler.patrol_wakes import patrol_wakes


@pytest.mark.parametrize(
    "records,last,covered,expected",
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
            None,
            "HELD ON PURPOSE: alpha (core, since 2026-12-17 14:05): waits for review; "
            "ting-sync (edges, since 2026-12-18 09:30): waits for ting-sync-stop",
            id="due-and-listed",
        ),
        pytest.param(
            [{"wo": "ting-sync", "zone": "edges", "tree": "tree-ting", "held": {
                "at": "2026-12-18T09:30:00+01:00", "because": "waits for ting-sync-stop"}}],
            200000.0 - 86400,
            None,
            "HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): waits for ting-sync-stop",
            id="due-after-a-day",
        ),
        pytest.param(
            [{"wo": "ting-sync", "zone": "edges", "tree": "tree-ting", "held": {
                "at": "2026-12-18T09:30:00+01:00", "because": "waits for ting-sync-stop"}}],
            200000.0 - 3600,
            None,
            None,
            id="not-due-yet",
        ),
        pytest.param(
            [{"wo": "ordinary", "zone": "loop", "tree": "tree-ordinary", "queued": True}],
            None,
            None,
            None,
            id="nothing-held",
        ),
        pytest.param(
            [{"wo": "repo-hold", "zone": "loop", "tree": "tree-repo", "held": {
                "at": "2026-12-18T09:30:00+01:00", "because": "repo-ignored-files; waits for jin-edges-land"}}],
            None,
            None,
            "HELD ON PURPOSE: repo-hold (loop, since 2026-12-18 09:30): "
            "repo-ignored-files; waits for jin-edges-land",
            id="names-its-event",
        ),
        pytest.param(
            [{"wo": "ting-sync", "zone": "edges", "tree": "tree-ting", "held": {
                "at": "2026-12-18T09:30:00+01:00",
                "because": "waits for STALLED WAIT fix; DEAD LEAD in edges"}}],
            None,
            None,
            "HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): "
            "waits for stalled wait fix; dead lead in edges",
            id="held-wake-words",
        ),
        pytest.param(
            [{"wo": "z", "zone": "core", "held": {"at": "2026-12-18T09:30", "because": "review"}},
             {"wo": "x", "zone": "loop"},
             {"wo": "a", "zone": "core", "held": {"at": "2026-12-17T14:05", "because": "waiting"}}],
            None, lambda rec: rec["wo"] == "x",
            "HELD ON PURPOSE: a (core, since 2026-12-17 14:05): waiting; "
            "x (loop): covered, kept; z (core, since 2026-12-18 09:30): review",
            id="covered-sorted-with-held",
        ),
        pytest.param(
            [{"wo": "x", "zone": "loop", "held": {"at": "2026-12-18T09:30", "because": "review"}}],
            None, lambda rec: True,
            "HELD ON PURPOSE: x (loop, since 2026-12-18 09:30): review",
            id="held-takes-precedence",
        ),
        pytest.param(
            [{"wo": "x", "zone": "loop", "queued": True}], None, lambda rec: True, None,
            id="queued-not-covered",
        ),
    ],
)
def test_parked_list(records, last, covered, expected):
    result = parked_list(records, last, 200000.0, covered=covered)
    assert result == expected
    if result is not None:
        assert all(wake not in result for wake in WAKES)
        assert patrol_wakes([result])[0] == []
        assert "DEAD LEAD" not in result


@pytest.mark.parametrize("stamp,records,expected,expected_stamp", [
    pytest.param(
        None,
        [{"wo": "ting-sync", "zone": "edges", "held": {
            "at": "2026-12-18T09:30:00+01:00", "because": "waits for review"}}],
        ["HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): waits for review"],
        {"at": 200000.0, "lines": [
            "HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): waits for review"]},
        id="due",
    ),
    pytest.param(
        '{"at": 196400.0, "lines": ["previous line"]}',
        [{"wo": "ting-sync", "zone": "edges", "held": {
            "at": "2026-12-18T09:30:00+01:00", "because": "waits for review"}}],
        [], {"at": 196400.0, "lines": ["previous line"]},
        id="within-a-day",
    ),
    pytest.param(
        None, [{"wo": "ordinary", "zone": "loop", "queued": True}], [], None,
        id="nothing-held",
    ),
    pytest.param(
        "[1, 2]",
        [{"wo": "ting-sync", "zone": "edges", "held": {
            "at": "2026-12-18T09:30:00+01:00", "because": "waits for review"}}],
        ["HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): waits for review"],
        {"at": 200000.0, "lines": [
            "HELD ON PURPOSE: ting-sync (edges, since 2026-12-18 09:30): waits for review"]},
        id="non-dict-stamp",
    ),
])
def test_parked_lines(stamp, records, expected, expected_stamp):
    now = 200000.0
    clock = FakeClock(now)
    team_dir = Path("/team")
    files = FakeFiles(team_dir, clock=clock)
    path = team_dir / "parked.json"
    if stamp is not None:
        files.write_text(path, stamp)

    assert parked_lines(files, clock, team_dir, records, now) == expected
    if expected_stamp is None:
        assert not files.exists(path)
    else:
        assert json.loads(files.read_text(path)) == expected_stamp
        if stamp is not None and expected == []:
            assert files.read_text(path) == stamp

"""Patrol sends waiting-review requests at the specified repeat ages; a reviewer with no session is not sent one."""
import datetime as dt

from codeteam2 import scheduler
from dan.fakes.mailstore import FakeMailStore
from dan.testing.patrol_records import write_review

from conftest import integration_module, review_patrol_team

pytestmark = integration_module


def test_patrol_review_requests(tmp_path, bind_patrol):
    team = review_patrol_team(tmp_path)
    requested = 2_000_000_000.0
    bind_patrol(team)
    write_review(team.ports.files, team.t.root / "land", "rework", {"Kong": "pending"},
                 dt.datetime.fromtimestamp(requested, dt.timezone.utc).isoformat())
    cases = [
        (2.5, 2), (3.5, None), (4.5, 4), (6, None), (8.5, 8), (12, None),
        (16.5, 16), (24, None), (32.5, 32), (40, None), (64, None),
    ]
    store = FakeMailStore(team.ports.clock)
    rt = object.__new__(scheduler.Runtime)
    rt.team, rt.store, rt.log = team, store, lambda *args: None
    st, observed, previous_count = {}, [], 0
    for age, hours in cases:
        rt.patrol({}, st, requested + age * 3600)
        rows = store.recent(target="kong")
        observed.append((age, [
            (row["kind"], row["target"], row["recipient"], row["ride"], row["body"])
            for row in rows[previous_count:]
        ]))
        previous_count = len(rows)

    for (age, hours), (observed_age, messages) in zip(cases, observed):
        expected = [] if hours is None else [(
            "REQUEST", "kong", "Kong", 0,
            f"REVIEWS WAITING: 1 for Kong, oldest rework {hours} h; list: codeteam-land /m/team.toml queue --waiting-on Kong",
        )]
        assert messages == expected, f"review age {observed_age} h"


def test_patrol_review_requests_missing_session(tmp_path, bind_patrol):
    team = review_patrol_team(tmp_path)
    bind_patrol(team)
    write_review(team.ports.files, team.t.root / "land", "rework", {"Kong": "pending", "Perkins": "pending"},
                 "2026-11-20T10:00:00+00:00")
    now = dt.datetime.fromisoformat("2026-11-20T12:30:00+00:00").timestamp()
    logs = []
    store = FakeMailStore(team.ports.clock)
    rt = object.__new__(scheduler.Runtime)
    rt.team, rt.store, rt.log = team, store, logs.append
    st = {}
    rt.patrol({}, st, now)
    assert st["_patrol"]["review_requests"] == {
        "Kong": {"wo": "rework", "requested": "2026-11-20T10:00:00+00:00", "step": 0},
        "Perkins": {"wo": "rework", "requested": "2026-11-20T10:00:00+00:00", "step": 0},
    }
    assert "patrol: no session for reviewer Perkins; waiting reviews not sent" in logs
    assert not any(line.startswith("patrol review requests skipped") for line in logs)
    assert not [row for row in store.recent() if "perkins" in (row["target"].lower(), row["recipient"].lower())]
    assert [(row["kind"], row["target"], row["recipient"], row["ride"], row["body"])
            for row in store.recent(target="kong")] == [(
        "REQUEST", "kong", "Kong", 0,
        "REVIEWS WAITING: 1 for Kong, oldest rework 2 h; list: codeteam-land /m/team.toml queue --waiting-on Kong",
    )]

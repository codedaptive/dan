"""Patrol sends waiting-review requests at the specified repeat ages."""
import datetime as dt
import json

from codeteam2 import scheduler
from conftest import DiskTeam, integration_module, real_store

pytestmark = integration_module


def test_patrol_review_requests(tmp_path, monkeypatch):
    team = DiskTeam(tmp_path, ["kong"])
    team.patrol_min = 30
    team.manifest = team.t.manifest = "/m/team.toml"
    team.t.m = {}
    team.session("kong").display = "Kong"
    reviews = team.t.root / "land" / "reviews"
    reviews.mkdir(parents=True)
    requested = 2_000_000_000.0
    (reviews / "rework.json").write_text(json.dumps({
        "stage": 3, "wo": "rework", "zone": "eventlog", "reviewers": {"Kong": "pending"},
        "requested": dt.datetime.fromtimestamp(requested, dt.timezone.utc).isoformat(), "state": "pending",
    }))
    monkeypatch.setattr(scheduler.runtime_patrol.patrol_mod, "findings", lambda *args: [])
    cases = [
        (2.5, 2), (3.5, None), (4.5, 4), (6, None), (8.5, 8), (12, None),
        (16.5, 16), (24, None), (32.5, 32), (40, None), (64, None),
    ]
    with real_store() as store:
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
                f"REVIEWS WAITING: 1 for Kong, oldest rework {hours} h; list: codeteam-land /m/team.toml queue",
            )]
            assert messages == expected, f"review age {observed_age} h"

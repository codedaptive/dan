"""Patrol summarizes waiting Stage 3 reviews by reviewer."""
import datetime as dt

import pytest

from codeteam2 import patrol
from conftest import integration_module, write_held_order, write_review

pytestmark = integration_module


@pytest.mark.parametrize("reviews, held_records, expected", [
    pytest.param([], [], [], id="empty"),
    pytest.param([("fresh", 1, {"Kong": "pending"}, 3, "pending")], [], [], id="recent"),
    pytest.param([("done", 5, {"Kong": "pass"}, 3, "land")], [], [], id="answered"),
    pytest.param([("backlog", 9, {"Kong": "pending"}, None, "pending")], [], [], id="no-stage"),
    pytest.param([("rework", 3, {"Kong": "pending"}, 3, "pending")], [], [
        "REVIEWS WAITING: 1 for Kong, oldest rework 3 h; list: codeteam-land /m/team.toml queue --waiting-on Kong",
    ], id="one"),
    pytest.param([("rework", 3, {"Kong": "pending"}, 3, "pending")], [{
        "wo": "rework", "zone": "eventlog", "tree": "/t/rework",
        "held": {"because": "waits for R-12", "at": "2026-11-20T10:00:00+00:00"},
    }], [
        "REVIEWS WAITING: 1 for Kong, oldest rework 3 h, held: waits for R-12; "
        "list: codeteam-land /m/team.toml queue --waiting-on Kong",
    ], id="held"),
    pytest.param([
        ("d", 2.5, {"Kong": "pass", "Perkins": "pending"}, 3, "pending"),
        ("a", 3, {"Kong": "pending"}, 3, "pending"),
        ("b", 5, {"Kong": "pending"}, 3, "pending"),
        ("c", 9.5, {"Kong": "pending"}, 3, "pending"),
    ], [], [
        "REVIEWS WAITING: 3 for Kong, oldest c 9 h; list: codeteam-land /m/team.toml queue --waiting-on Kong",
        "REVIEWS WAITING: 1 for Perkins, oldest d 2 h; list: codeteam-land /m/team.toml queue --waiting-on Perkins",
    ], id="several"),
])
def test_waiting_reviews(tmp_path, reviews, held_records, expected):
    land = tmp_path / "land"
    (land / "reviews").mkdir(parents=True)
    for row in held_records:
        write_held_order(land, row)
    now = 2_000_000_000.0
    for wo, age, reviewers, stage, state in reviews:
        write_review(land, wo, reviewers, dt.datetime.fromtimestamp(now - age * 3600, dt.timezone.utc).isoformat(),
                     stage=stage, state=state)

    lines = patrol.waiting_reviews(land, now, manifest="/m/team.toml")
    assert all(not any(w in line for w in patrol.WAKES) for line in lines)
    assert lines == expected

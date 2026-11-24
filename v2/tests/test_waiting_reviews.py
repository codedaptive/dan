"""Patrol summarizes waiting Stage 3 reviews by reviewer."""
import datetime as dt
import json

import pytest

from codeteam2 import patrol


@pytest.mark.parametrize("reviews, expected", [
    pytest.param([], [], id="empty"),
    pytest.param([("fresh", 1, {"Kong": "pending"}, 3, "pending")], [], id="recent"),
    pytest.param([("done", 5, {"Kong": "pass"}, 3, "land")], [], id="answered"),
    pytest.param([("backlog", 9, {"Kong": "pending"}, None, "pending")], [], id="no-stage"),
    pytest.param([("rework", 3, {"Kong": "pending"}, 3, "pending")], [
        "REVIEWS WAITING: 1 for Kong, oldest rework 3 h; list: codeteam-land /m/team.toml queue",
    ], id="one"),
    pytest.param([
        ("d", 2.5, {"Kong": "pass", "Perkins": "pending"}, 3, "pending"),
        ("a", 3, {"Kong": "pending"}, 3, "pending"),
        ("b", 5, {"Kong": "pending"}, 3, "pending"),
        ("c", 9.5, {"Kong": "pending"}, 3, "pending"),
    ], [
        "REVIEWS WAITING: 3 for Kong, oldest c 9 h; list: codeteam-land /m/team.toml queue",
        "REVIEWS WAITING: 1 for Perkins, oldest d 2 h; list: codeteam-land /m/team.toml queue",
    ], id="several"),
])
def test_waiting_reviews(tmp_path, reviews, expected):
    land = tmp_path / "land"
    (land / "reviews").mkdir(parents=True)
    now = 2_000_000_000.0
    for wo, age, reviewers, stage, state in reviews:
        requested = dt.datetime.fromtimestamp(now - age * 3600, dt.timezone.utc).isoformat()
        row = {"wo": wo, "zone": "eventlog", "reviewers": reviewers, "requested": requested, "state": state}
        if stage is not None:
            row["stage"] = stage
        (land / "reviews" / f"{wo}.json").write_text(json.dumps(row))

    assert patrol.waiting_reviews(land, now, manifest="/m/team.toml") == expected

"""Patrol reports Stage 3 reviews pending over two hours (Bob, Q-53 (a), creator #3848)."""
import datetime as dt
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402


@pytest.mark.parametrize(
    "wo, age, state, reviewers, stage, length, includes, excludes, wakes, stable",
    [
        pytest.param("rework", 3, "pending", {"Kong": "pending"}, 3, 1,
                     "eventlog: REVIEW WAITING rework, asked of Kong", None, True, False, id="pending"),
        pytest.param("fresh", 1, "pending", {"Kong": "pending"}, 3, 0,
                     None, None, False, False, id="recent"),
        pytest.param("done", 5, "land", {"Kong": "pass"}, 3, 0,
                     None, None, False, False, id="answered"),
        pytest.param("two", 3, "pending", {"Kong": "pass", "Perkins": "pending"}, 3, None,
                     "asked of Perkins at", "Kong", False, False, id="pending_reviewer"),
        pytest.param("backlog-x", 9, "pending", {"Kong": "pending"}, None, 0,
                     None, None, False, False, id="backlog"),
        pytest.param("rework", 3, "pending", {"Kong": "pending"}, 3, None,
                     None, None, False, True, id="same_next_patrol"),
    ],
)
def test_waiting_reviews(tmp_path, wo, age, state, reviewers, stage, length, includes, excludes, wakes, stable):
    land = tmp_path / "land"
    (land / "reviews").mkdir(parents=True)
    now = time.time()
    asked = dt.datetime.fromtimestamp(now - age * 3600).astimezone().isoformat(timespec="seconds")
    row = {"stage": stage, "wo": wo, "zone": "eventlog", "reviewers": reviewers,
           "requested": asked, "state": state}
    (land / "reviews" / f"{wo}.json").write_text(json.dumps(row))
    out = patrol.waiting_reviews(land, now)
    if length == 0:
        assert out == []
    elif length is not None:
        assert len(out) == length
    if includes is not None:
        assert includes in out[0]
    if excludes is not None:
        assert excludes not in out[0]
    if wakes:
        assert any(w in out[0] for w in patrol.WAKES)
    if stable:
        assert patrol.waiting_reviews(land, now + 600) == out

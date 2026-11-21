"""start_held (work order start-agent-check): the next start waits while another session's start has not shown its
first turn, for at most START_STAGGER_S. Unit tests: the pure function only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.start_held import START_STAGGER_S, start_held  # noqa: E402

NOW = 1_000_000.0


def test_the_bounded_wait_is_thirty_seconds():
    assert START_STAGGER_S == 30


@pytest.mark.parametrize("st, expected", [
    pytest.param({}, None, id="empty"),
    pytest.param({"a": {}}, None, id="no-record-start"),
    pytest.param({"a": {"starting_at": NOW - 10, "first_turn_seen": False}}, "a", id="other-start"),
    pytest.param({"a": {"starting_at": NOW - 10}}, "a", id="missing-first-turn"),
    pytest.param({"b": {"starting_at": NOW - 10, "first_turn_seen": False}}, None, id="own-start"),
    pytest.param({"a": {"starting_at": NOW - 10, "first_turn_seen": True}}, None, id="first-turn-shown"),
    pytest.param({"a": {"starting_at": NOW - 29.5}}, "a", id="before-bound"),
    pytest.param({"a": {"starting_at": NOW - 30}}, None, id="at-bound"),
    pytest.param({"a": {"starting_at": NOW - 600}}, None, id="after-bound"),
    pytest.param({"a": {"starting_at": NOW + 2}}, "a", id="later-in-tick"),
    pytest.param({"a": {"starting_at": None, "first_turn_seen": False}}, None, id="none-start"),
    pytest.param({"a": {"starting_at": 0, "first_turn_seen": False}}, None, id="zero-start"),
    pytest.param({"a": {"starting_at": NOW - 20}, "c": {"starting_at": NOW - 5},
                  "d": {"starting_at": NOW - 12}, "e": {"starting_at": NOW - 1, "first_turn_seen": True}},
                 "c", id="newest"),
])
def test_start_held(st, expected):
    actual = start_held(st, "b", NOW)
    if expected is None:
        assert actual is None
    else:
        assert actual == expected

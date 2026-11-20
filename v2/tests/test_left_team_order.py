import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.left_team_order import left_team_order  # noqa: E402


def test_current_team_is_selected_by_identity_not_equality():
    first = {"name": "same", "state": "up"}
    current = {"name": "same", "state": "up"}
    result = left_team_order([first, current], current)
    assert len(result) == 2
    assert result[0] is current
    assert result[1] is first


def test_other_eligible_teams_keep_their_relative_order():
    teams = [
        {"name": "one", "state": "up"},
        {"name": "two", "state": "down", "sessions": ["s"]},
        {"name": "current", "state": "up"},
        {"name": "three", "state": "up"},
    ]
    assert left_team_order(teams, teams[2]) == [
        {"name": "current", "state": "up"},
        {"name": "one", "state": "up"},
        {"name": "two", "state": "down", "sessions": ["s"]},
        {"name": "three", "state": "up"},
    ]


def test_down_team_without_sessions_is_dropped():
    assert left_team_order([
        {"name": "empty", "state": "down", "sessions": []},
        {"name": "missing", "state": "down"},
        {"name": "active", "state": "down", "sessions": ["s"]},
    ], None) == [{"name": "active", "state": "down", "sessions": ["s"]}]


def test_halted_team_with_sessions_is_dropped_even_when_current():
    halted = {"name": "halted", "state": "HALTED", "sessions": ["s"]}
    assert left_team_order([halted, {"name": "up", "state": "up"}], halted) == [
        {"name": "up", "state": "up"},
    ]


@pytest.mark.parametrize("current", [None, {"name": "other", "state": "up"}])
def test_no_current_team_in_list_keeps_order(current):
    assert left_team_order([
        {"name": "first", "state": "up"},
        {"name": "second", "state": "up"},
    ], current) == [
        {"name": "first", "state": "up"},
        {"name": "second", "state": "up"},
    ]


def test_input_list_is_not_mutated():
    teams = [
        {"name": "first", "state": "up"},
        {"name": "current", "state": "up"},
        {"name": "down", "state": "down"},
    ]
    left_team_order(teams, teams[1])
    assert teams == [
        {"name": "first", "state": "up"},
        {"name": "current", "state": "up"},
        {"name": "down", "state": "down"},
    ]

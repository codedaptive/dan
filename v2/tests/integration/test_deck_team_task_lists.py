"""Tests for team_task_lists (deck/team_task_lists.py) through collect(): a team row's task_lists key."""
from conftest import deck_inputs
from unittest.mock import patch

import pytest

from conftest import integration_only
from dan.testing.deck import NOW, ReadOnlyHerdr
from deck_support import fake_task_lists, task_lists_team


@integration_only
@pytest.mark.parametrize(
    "switch,exceptions,summary,failure,expected",
    [
        pytest.param(True, ["stalled: #3 Ship the panel (5h)"], ["M9 open 1 in progress 2 done 3 stalled 0"], None,
                     {"exceptions": ["stalled: #3 Ship the panel (5h)"],
                      "summary": ["M9 open 1 in progress 2 done 3 stalled 0"]}, id="both"),
        pytest.param(True, ["stalled: #3 Ship the panel (5h)"], [], None,
                     {"exceptions": ["stalled: #3 Ship the panel (5h)"], "summary": []}, id="exceptions-only"),
        pytest.param(True, [], ["M9 open 1 in progress 2 done 3 stalled 0"], None,
                     {"exceptions": [], "summary": ["M9 open 1 in progress 2 done 3 stalled 0"]}, id="summary-only"),
        pytest.param(True, [], [], None, None, id="both-empty"),
        pytest.param(False, ["stalled"], ["M9"], None, None, id="switch-off"),
        pytest.param(None, ["stalled"], ["M9"], None, None, id="switch-absent"),
        pytest.param(True, [], [], "missing", "?", id="module-missing"),
        pytest.param(True, [], [], "exception_lines", "?", id="exceptions-raise"),
        pytest.param(True, [], [], "milestone_lines", "?", id="summary-raises"),
    ],
)
def test_collect_task_lists(tmp_path, monkeypatch, switch, exceptions, summary, failure, expected):
    from dan.deck.collect.snapshot import collect
    from dan.team.team import Team

    teams = task_lists_team(tmp_path, switch)
    calls = fake_task_lists(monkeypatch, exceptions, summary, failure)
    with patch("conftest.volume_reading", return_value=100.0):
        row = collect(deck_inputs(), teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="",
                      queue_dir=tmp_path / "queue", metrics_dir=tmp_path / "metrics",
                      projects_dir=tmp_path / "projects", tasks_dir=tmp_path / "tasks",
                      state_dir=tmp_path / "state")["teams"][0]
    if expected is None:
        assert "task_lists" not in row
    else:
        assert row.get("task_lists") == expected
    if failure == "missing":
        assert "error" not in row
    if not switch:
        assert all(not call.called for call in calls.values())
    elif failure is None:
        for call in calls.values():
            call.assert_called_once()
            team, now = call.call_args.args
            assert isinstance(team, Team)
            assert team.product == "tessa"
            assert now == NOW

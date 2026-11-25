"""Tests for team_task_lists (deck/team_task_lists.py) through collect(): a team row's task_lists key."""
import json
import sys
from types import ModuleType
from unittest.mock import Mock, patch

import pytest

from deck_support import NOW, ReadOnlyHerdr, write_manifest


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
    from codeteam2.deck.collect import collect
    from codeteam2.team import Team

    teams = tmp_path / "teams"
    teams.mkdir()
    manifest = teams / "tessa.toml"
    write_manifest(manifest, "tessa", tmp_path / "team-tessa", tmp_path / "repo")
    if switch is not None:
        with manifest.open("a") as f:
            f.write(f"[v2]\nstatus_lists = {str(switch).lower()}\n")
    (tmp_path / "team-tessa" / "team" / "v2" / "launch").mkdir(parents=True)
    (tmp_path / "team-tessa" / "team" / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {}}))

    package = ModuleType("codeteam2.lists")
    package.__path__ = []
    monkeypatch.setitem(sys.modules, "codeteam2.lists", package)
    calls = {}
    for name, result in (("exception_lines", exceptions), ("milestone_lines", summary)):
        module = ModuleType(f"codeteam2.lists.{name}")
        calls[name] = Mock(return_value=result, side_effect=RuntimeError("unavailable") if failure == name else None)
        setattr(module, name, calls[name])
        missing = failure == "missing" and name == "exception_lines"
        if not missing:
            setattr(package, name, module)
        monkeypatch.setitem(sys.modules, module.__name__, None if missing else module)
    with patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=100.0):
        row = collect(teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="",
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

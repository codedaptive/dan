# codechi:test rit
import pytest

from types import SimpleNamespace

from dan.cli.cmd_lists import cmd_lists
from dan.testing.commands import commands


@pytest.mark.parametrize(
    ("settings", "tasks", "args", "expected"),
    [
        pytest.param('status_lists = true\n', [("fixture-alpha", "1", "work", "in_progress", 5)],
                     [], ("LISTS: ", "fixture-alpha#1", "4 h"), id="default-stale"),
        pytest.param('status_lists = true\nlists_stale_h = 6\n',
                     [("fixture-alpha", "1", "work", "in_progress", 5)], [], (), id="custom-threshold"),
        pytest.param('status_lists = true\n', [("fixture-alpha", "1", "work", "in_progress", 0)],
                     [], (), id="fresh"),
        pytest.param('status_lists = true\n', [("fixture-other", "1", "work", "in_progress", 5)],
                     [], (), id="unused-list"),
        pytest.param('', [("fixture-alpha", "1", "work", "in_progress", 5)],
                     [], (), id="status-lists-off"),
        pytest.param('status_lists = true\nlists_milestone_h = 2\n',
                     [("fixture-milestones", "1", "M5: a", "in_progress", 0),
                      ("fixture-alpha", "2", "[M5] b", "pending", 3)],
                     [], ("LISTS: ", "M5", "2 h"), id="custom-milestone-threshold"),
        pytest.param('status_lists = true\n',
                     [("fixture-milestones", "1", "M3: a", "completed", 0),
                      ("fixture-alpha", "2", "[M3] b", "in_progress", 0)],
                     ["--milestones"], ("M3: 0 open, 1 in progress, 1 done, 0 stalled",),
                     id="milestone-summary"),
        pytest.param('status_lists = true\n', [("fixture-orc", "1", "work", "in_progress", 5)],
                     [], ("LISTS: ", "fixture-orc#1", "4 h"), id="orchestrator-list"),
    ],
)
def test_integration_lists(lists_case, capsys, settings, tasks, args, expected):
    team = lists_case(settings, tasks)

    cmd_lists(commands(), team, None, SimpleNamespace(milestones="--milestones" in args))
    output = capsys.readouterr().out
    if expected:
        assert any(all(part in line for part in expected) for line in output.splitlines())
    else:
        assert output == ""

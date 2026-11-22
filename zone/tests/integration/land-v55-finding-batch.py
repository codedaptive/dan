"""Findings route into per-zone fix-forward and backlog docs records."""
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("finding_support", Path(__file__).with_name("land-v55-finding-support.py"))
support = importlib.util.module_from_spec(spec)
spec.loader.exec_module(support)
team_factory = support.team_factory
_args = support._args
_published = support._published
_backlog_team = support._backlog_team

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="zone integration group only"
)


def test_severity_three_findings_share_daily_order(team_factory):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone"))
    first_calls = list(team.notify.call_args_list)
    paths = list((team.dir / "fix-forward").glob("app-*.json"))
    first_record = json.loads(paths[0].read_text()) if len(paths) == 1 else None
    cl.cmd_finding(team, _args("changetwo"))
    assert len(first_calls) == 1
    recipient, kind, text = first_calls[0].args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changeone#1")
    assert len(paths) == 1
    assert str(paths[0]) in text
    assert first_record["fixes"] == ["changeone#1"]
    assert team.notify.call_args_list == first_calls
    assert json.loads(paths[0].read_text())["fixes"] == ["changeone#1", "changetwo#1"]
    for change in ("changeone", "changetwo"):
        assert [row["id"] for row in json.loads((team.dir / "findings" / f"{change}.json").read_text())] == [f"{change}#1"]


def test_severity_two_finding_sends_separate_order(team_factory):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone"))
    cl.cmd_finding(team, _args("changetwo", severity=2))
    assert len(team.notify.call_args_list) == 2
    recipient, kind, text = team.notify.call_args_list[1].args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changetwo#1")
    assert "squash app --fixes changetwo#1" in text
    paths = list((team.dir / "fix-forward").glob("app-*.json"))
    assert len(paths) == 1
    assert json.loads(paths[0].read_text())["fixes"] == ["changeone#1"]


def test_backlog_severity_three_findings_share_daily_order(team_factory):
    cl, team = _backlog_team(team_factory)
    cl.cmd_finding(team, _args("v54-backlog-A", zone="A"))
    first_calls = list(team.notify.call_args_list)
    paths = list((team.dir / "fix-forward").glob("A-*.json"))
    cl.cmd_finding(team, _args("v54-backlog-A", zone="A"))
    assert len(first_calls) == 1
    recipient, kind, text = first_calls[0].args
    assert (recipient, kind) == ("Coord-A", "REQUEST")
    assert text.startswith("FIX-FORWARD v54-backlog-A#1")
    assert len(paths) == 1
    assert str(paths[0]) in text
    assert "land <wo> --fixes" in text
    assert team.notify.call_args_list == first_calls
    assert json.loads(paths[0].read_text())["fixes"] == ["v54-backlog-A#1", "v54-backlog-A#2"]


def test_backlog_comment_joins_docs_order(team_factory):
    cl, team = _backlog_team(team_factory)
    cl.cmd_finding(team, _args("v54-backlog-A", kind="comment", zone="A"))
    rows = json.loads((team.dir / "findings" / "v54-backlog-A.json").read_text())
    assert [row["id"] for row in rows] == ["v54-backlog-A#1"]
    assert not [call for call in team.notify.call_args_list if call.args[:2] == ("Coord-A", "REQUEST")]
    record = json.loads((team.dir / "fix-forward" / "docs-A.json").read_text())
    assert record["fixes"] == ["v54-backlog-A#1"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

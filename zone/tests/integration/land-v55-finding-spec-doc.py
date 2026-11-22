"""Spec and rule documents get individual fix-forward requests."""
import importlib.util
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


@pytest.mark.parametrize("where", [
    "docs/design/x.md:1", "rules/x.md:1",
    "./docs/design/x.md:1",
    "rules/../docs/design/x.md:1",
])
def test_spec_doc_finding_sends_separate_order(team_factory, where):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone", where=where))
    assert team.notify.call_count == 1
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changeone#1")
    assert "squash app --fixes changeone#1" in text
    assert not list((team.dir / "fix-forward").glob("app-*.json"))


@pytest.mark.parametrize("kind", ["comment", "spec"])
def test_backlog_spec_doc_finding_sends_separate_order(team_factory, kind):
    cl, team = _backlog_team(team_factory)
    cl.cmd_finding(team, _args("v54-backlog-A", severity=3, kind=kind, zone="A", where="docs/design/x.md:1"))
    assert team.notify.call_count == 1
    recipient, notification_kind, text = team.notify.call_args.args
    assert (recipient, notification_kind) == ("Coord-A", "REQUEST")
    assert text.startswith("FIX-FORWARD v54-backlog-A#1")
    assert not (team.dir / "fix-forward" / "docs-A.json").exists()
    assert not list((team.dir / "fix-forward").glob("A-*.json"))


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

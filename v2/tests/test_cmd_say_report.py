# codechi:test zit
from argparse import Namespace
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.cli.cmd_say import cmd_say
from dan.cli.resolve_and_route_away import resolve_and_route_away
from dan.team.team import Team
from dan.testing.commands import SayStore, commands
from dan.testing.team import team_inputs


@pytest.mark.parametrize("case", [
    pytest.param("written", id="written"),
    pytest.param("no-director-folder", id="no-director-folder"),
])
def test_cmd_say_report(tmp_path, case):
    team = Team(*team_inputs(tmp_path, assistants={"Director-Test": {"agent": "director"}}))
    out = []
    ports = commands(env={"CODETEAM_SESSION": "Director-Test", "CODETEAM_MANIFEST": team.manifest},
                     out=out.append, channels=lambda team: SimpleNamespace(assistants={}, managed=lambda ch: False))
    rt = SimpleNamespace(store=SayStore(), herdr=SimpleNamespace(notify=Mock()))
    args = SimpleNamespace(type="REPORT", text=["# Topic", "body"], channel="reports",
                           sender="Director-Test", to="2026-12-25-topic.md")
    director = tmp_path / "design" / "Director-Test"
    reports = director / "ledger" / "reports"
    if case == "written":
        reports.mkdir(parents=True)
    else:
        director.parent.mkdir()
    with nullcontext() if case == "written" else pytest.raises(SystemExit):
        cmd_say(ports, team, rt, args)
    if case == "written":
        report = reports / "2026-12-25-topic.md"
        assert report.read_text(encoding="utf-8") == "# Topic body"
        assert out == [str(report)]
    else:
        assert not director.exists()
        assert out == []
    assert rt.store.deliveries == []
    rt.herdr.notify.assert_not_called()


@pytest.mark.parametrize("kind,expected", [
    pytest.param("REPORT", False, id="report"),
    pytest.param("NOTE", True, id="note-control"),
])
def test_resolve_and_route_away_report(tmp_path, kind, expected):
    ports = commands()
    manifest = tmp_path / "team.toml"
    ports.files.ensure_folder(manifest.parent)
    ports.files.write_text(manifest, "")
    ports.route_away.return_value = True
    args = Namespace(cmd="say", type=kind, manifest=str(manifest))
    argv = ["say", str(manifest), "reports", "Director-Test", kind, "2026-12-25-topic.md", "body"]
    assert resolve_and_route_away(ports, args, tmp_path, argv) is expected
    if kind == "REPORT":
        ports.route_away.assert_not_called()
    else:
        ports.route_away.assert_called_once_with(tmp_path, str(manifest), argv)

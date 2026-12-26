# codechi:test rit
"""Workspace selection and the deck command's handoff to each display."""
import json
from unittest.mock import Mock

import pytest

from dan.deck.pane import pane
from dan.fakes.panes import FakePanes
from dan.team.constants import CODETEAM2
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("no_motion", [False, True])
def test_deck_pane(tmp_path, no_motion):
    panes = FakePanes(loop.clock)
    other = panes.workspace_create(str(tmp_path), "other")
    output = []
    teams = ["moot", "tessera"]
    assert pane(panes, output.append, teams, no_motion) == 0
    deck, = [w for w in panes.workspaces() if w["label"] == "deck"]
    screen, = panes.panes(deck["workspace_id"])
    assert screen["label"] == "deck"
    assert panes.panes(other["workspace"]["workspace_id"]) == [other["root_pane"]]
    command = f"{CODETEAM2} deck moot tessera" + (" --no-motion" if no_motion else "")
    assert panes.runs == [(screen["pane_id"], command)]
    action = panes.last_action
    assert pane(panes, output.append, teams, no_motion) == 0
    assert output == [f"deck already running in pane {screen['pane_id']}"]
    assert panes.last_action == action


@pytest.mark.parametrize("failure", [None, TimeoutError("workspace list"), FileNotFoundError("herdr")])
def test_pane_reports_errors(failure):
    panes = FakePanes(loop.clock, running=False)
    if failure:
        def unavailable():
            raise failure
        panes.workspaces = unavailable
    output = []
    assert pane(panes, output.append, []) == 1
    message, = output
    assert message.startswith("herdr: ") and (str(failure) if failure else "stopped") in message
    assert not panes.runs


@pytest.mark.program
@pytest.mark.parametrize("args", [["--json"], ["--web"], ["--web", "alpha", "--port", "9000", "--no-motion"]])
def test_deck_command(monkeypatch, capsys, args):
    from codeteam2 import deck_app, deck_serve

    monkeypatch.delenv("NO_MOTION", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(deck_app, "deck_ports", fake_deck)
    serve = Mock(return_value=17)
    monkeypatch.setattr(deck_serve, "serve", serve)
    if "--json" in args:
        assert deck_app.main(args) == 0
        snapshot = json.loads(capsys.readouterr().out)
        assert snapshot["teams"] == [] and snapshot["at"] == loop.clock.now()
        serve.assert_not_called()
    else:
        assert deck_app.main(args) == 17
        custom = "--port" in args
        serve.assert_called_once_with(["alpha"] if custom else [], port=9000 if custom else 8770,
                                      interval=2.0, thresholds=None, motion_on=not custom)


@pytest.mark.program
def test_deck_pane_command(monkeypatch):
    import dataclasses

    from codeteam2 import deck_app, machine

    monkeypatch.setattr(deck_app, "NEW_STORED", dataclasses.replace(deck_app.NEW_STORED, session="probe"))
    sessions = []
    panes = FakePanes(loop.clock)
    monkeypatch.setattr(machine, "open_panes", lambda session: sessions.append(session) or panes)
    assert deck_app.main(["--pane"]) == 0
    assert sessions == ["probe"]
    assert [w["label"] for w in panes.workspaces()] == ["deck"]

# codechi:test zit
from pathlib import Path

import pytest

from dan.paths.fault_log import fault_log_path
from dan.scheduler.codex_pane_transport import CodexPaneTransport
from dan.screen import reader
from dan.screen.codex_screen import CodexScreen
from dan.testing.scheduler_codex import seat_harness_stand_in


@pytest.mark.parametrize("old,new", [
    pytest.param("› Ask Codex to do anything", "", id="no-composer"),
    pytest.param("? for shortcuts", "Command Center · enter open", id="command-center"),
    pytest.param("› Ask Codex to do anything", "› An unfinished draft", id="draft"),
    pytest.param("? for shortcuts", "Command Center · enter open · ? for shortcuts", id="command-center-both-markers"),
])
def test_deliver_codex_first_mail_waits_for_composer(scenario, old, new):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    team.state["a"].pop("sid", None)
    team.state["a"]["status"] = herdr.status["a"] = "idle"
    herdr.screen = (Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text().replace(old, new)
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First real mail")
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "queued"
    assert herdr.typed == [] and herdr.keys == []
    assert not rt.files.exists(fault_log_path(rt.ports.child_env()["HOME"]))


@pytest.mark.parametrize("old,new,expected", [
    pytest.param("? for shortcuts", "? for shortcuts", True, id="empty-ready"),
    pytest.param("› Ask Codex to do anything", "› An unfinished draft", False, id="draft"),
    pytest.param("› Ask Codex to do anything", "", False, id="no-composer"),
    pytest.param("? for shortcuts", "Command Center · enter open · ? for shortcuts", False, id="command-center-both-markers"),
])
def test_codex_composer_ready(old, new, expected):
    text = (Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text().replace(old, new)
    assert CodexPaneTransport.composer_ready(CodexScreen(reader), text) is expected

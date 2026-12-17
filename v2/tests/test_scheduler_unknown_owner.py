# codechi:test rit
"""Recover or report an owner that has been unknown for ten minutes."""
from unittest.mock import Mock

import pytest
from dan.testing import scheduler as loop

from loop_support import SCREEN_EMPTY


@pytest.mark.parametrize("case, argv, outcome", [
    pytest.param("current-session", ["/opt/bin/claude", "--session-id", "sid-current"], "adopt", id="current-session"),
    pytest.param("earlier-session", ["claude", "--session-id", "sid-old"], "adopt", id="earlier-session"),
    pytest.param("current-resume", ["claude", "--resume", "sid-current"], "adopt", id="current-resume"),
    pytest.param("earlier-resume", ["claude", "--resume", "sid-old"], "adopt", id="earlier-resume"),
    pytest.param("name", ["claude", "--name", "Coord-extract"], "adopt", id="display-name"),
    pytest.param("other-program", ["other", "--session-id", "sid-current"], "alert", id="other-program"),
    pytest.param("other-seat", ["claude", "--resume", "other", "--name", "Other"], "alert", id="other-seat"),
    pytest.param("no-process", [], "alert", id="no-process"),
    pytest.param("before", ["other"], "alert", id="before-600-seconds"),
    pytest.param("new-episode", ["other"], "alert", id="new-episode"),
    pytest.param("orc", ["other"], "alert", id="orchestrator"),
])
def test_tick_unknown_owner(exit_dialog_setup, monkeypatch, tmp_path, case, argv, outcome):
    setup = exit_dialog_setup
    seat = setup.session
    if case == "orc":
        seat.key = seat.agent = "orc"
        seat.display = "Orc-Fake"
        setup.herdr.status = {"orc": "working"}
    else:
        setup.herdr.status["extract"] = "working"
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.pids[seat.agent] = 4200
    setup.herdr.births[seat.agent] = 1100.0
    process = {"pid": None, "birth": None, "argv": []} if case == "no-process" else {
        "pid": 4200, "birth": 1100.0, "argv": argv}
    setup.herdr.agent_process = Mock(return_value=process)
    clock = [1599.0 if case == "before" else 1600.0]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    inbox = tmp_path / "creator-inbox"
    loop.write(inbox, "")

    def creator(team, args, kind, recipient, text):
        assert team is setup.team and args.sender == "codeteam"
        assert (kind, recipient) == ("NOTE", "creator")
        loop.files.append(inbox, text + "\n")
        return True

    setup.rt.creator_sender = creator
    original = {"pid": 4100, "birth": 1000.0}
    setup.team.save_state({seat.key: {"status": "working", "identity": original, "sid": "sid-current",
                                     "earlier_sids": [{"sid": "sid-old"}],
                                     "unknown_owner": "unknown owner: 4200", "unknown_owner_since": 1000.0}})
    if case == "before":
        setup.rt.tick()
        rec = setup.team.load_state()[seat.key]
        assert rec["identity"] == {"pid": 4100, "birth": 1000.0}
        assert rec["unknown_owner"] == "unknown owner: 4200"
        assert rec["unknown_owner_since"] == 1000.0
        assert setup.herdr.agent_process.call_count == 0
        assert setup.store.pending("orc") == [] and loop.files.read_text(inbox) == ""
        clock[0] = 1600.0
    setup.rt.tick()
    rec = setup.team.load_state()[seat.key]
    assert setup.herdr.agent_process.call_args_list == [((seat.agent,), {})]
    if outcome == "adopt":
        assert rec["identity"] == {"pid": 4200, "birth": 1100.0}
        assert not rec.get("unknown_owner") and not rec.get("unknown_owner_since")
        assert any("adopted" in line and seat.display in line for line in setup.logs)
        assert setup.rt.stop(seat, setup.team.load_state(), "idle") is True
        assert setup.herdr.prompts == [(seat.agent, "/exit")]
        assert setup.store.pending("orc") == [] and loop.files.read_text(inbox) == ""
    else:
        assert rec["identity"] == {"pid": 4100, "birth": 1000.0}
        assert rec["unknown_owner"] == "unknown owner: 4200"
        notes = setup.store.pending("orc")
        assert len(notes) == (0 if case == "orc" else 1)
        if notes:
            assert notes[0]["kind"] == "NOTE" and seat.display in notes[0]["body"]
            assert "unknown owner: 4200" in notes[0]["body"]
        lines = loop.files.read_text(inbox).splitlines()
        assert len(lines) == 1 and seat.display in lines[0]
        clock[0] = 1700.0
        setup.rt.tick()
        assert setup.herdr.agent_process.call_count == 1
        assert setup.store.pending("orc") == notes and loop.files.read_text(inbox).splitlines() == lines
        if case == "new-episode":
            rec = setup.team.load_state()[seat.key]
            rec["unknown_owner_since"] = 1700.0
            setup.team.save_state({seat.key: rec})
            clock[0] = 2300.0
            setup.rt.tick()
            assert setup.herdr.agent_process.call_count == 2
            assert len(setup.store.pending("orc")) == 2
            lines = loop.files.read_text(inbox).splitlines()
            assert len(lines) == 2 and all(seat.display in line for line in lines)

"""Session stops must belong to the process the loop started."""
from types import SimpleNamespace

import pytest

from conftest import Clock, FakeHerdr, SCREEN_EMPTY, SCREEN_TYPED, integration_module
from codeteam2 import scheduler
from codeteam2.cli.cmd_halt import cmd_halt
from codeteam2.cli.cmd_down import cmd_down

pytestmark = integration_module


@pytest.mark.parametrize("reason", ["asked", "sleep", "idle", "swap", "agents"])
@pytest.mark.parametrize(
    ("case", "current_pid", "current_birth", "expected", "owner"),
    [
        pytest.param("match", 4100, 1000.0, True, None, id="match"),
        pytest.param("reused-pid", 4100, 1001.0, False, "unknown owner: 4100", id="reused-pid"),
        pytest.param("new-process", 4101, 1000.0, False, "unknown owner: 4101", id="new-process"),
        pytest.param("old-record", 4100, 1000.0, False, "unknown owner: 4100", id="old-record"),
        pytest.param("no-birth", 4100, 1000.0, False, "unknown owner: 4100", id="no-recorded-birth"),
        pytest.param("no-birth", 4100, None, False, "unknown owner: 4100", id="both-births-missing"),
    ],
)
def test_stop_identity(exit_dialog_setup, monkeypatch, reason, case, current_pid, current_birth, expected, owner):
    setup = exit_dialog_setup
    monkeypatch.setattr(scheduler, "ts", lambda: 1000.0)
    setup.herdr.screen = SCREEN_EMPTY
    if case == "match":
        setup.herdr.status["extract"] = "absent"
        assert setup.rt.start(setup.session, setup.team.load_state())
        setup.herdr.status["extract"] = "working"
        setup.rt.tick()
        st = setup.team.load_state()
    else:
        st = {"extract": {"starting_at": 1000.0, "status": "working"}}
        if case != "old-record":
            st["extract"]["identity"] = {"pid": 4100, "birth": None if case == "no-birth" else 1000.0}
    setup.herdr.pids["extract"] = current_pid
    setup.herdr.births["extract"] = current_birth
    result = setup.rt.stop(setup.session, st, reason)

    assert result is expected
    assert setup.herdr.prompts == ([('extract', '/exit')] if expected else [])
    assert setup.herdr.keys == []
    if not expected:
        assert st["extract"]["unknown_owner"] == owner
        assert any(owner in line for line in setup.logs)


@pytest.mark.parametrize(
    ("case", "birth", "identity"),
    [
        pytest.param("after", 1001.0, {"pid": 4100, "birth": 1001.0}, id="born-after-start"),
        pytest.param("before", 999.0, None, id="born-before-start"),
        pytest.param("adopt", 1060.0, {"pid": 4100, "birth": 1060.0}, id="adopt-within-grace"),
        pytest.param("old-before", 999.0, None, id="old-record-born-before-start"),
        pytest.param("edge", 1120.0, {"pid": 4100, "birth": 1120.0}, id="adopt-at-grace-edge"),
        pytest.param("outside", 1121.0, None, id="outside-grace"),
        pytest.param("no-start", 1060.0, None, id="no-start"),
        pytest.param("log-once", 1060.0, {"pid": 4100, "birth": 1060.0}, id="adoption-logged-once"),
    ],
)
def test_tick_captures_identity(exit_dialog_setup, monkeypatch, case, birth, identity):
    setup = exit_dialog_setup
    monkeypatch.setattr(scheduler, "ts", lambda: 1000.0)
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.status["extract"] = "absent"
    if case in ("adopt", "old-before", "edge", "outside", "log-once"):
        setup.team.save_state({"extract": {"starting_at": 1000.0, "status": "working"}})
    elif case == "no-start":
        setup.team.save_state({"extract": {"status": "working"}})
    else:
        assert setup.rt.start(setup.session, setup.team.load_state())
    setup.herdr.births["extract"] = birth
    setup.herdr.status["extract"] = "working"
    setup.rt.tick()
    st = setup.team.load_state()

    assert st["extract"].get("identity") == identity
    if case in ("before", "outside", "no-start"):
        assert setup.rt.stop(setup.session, st, "idle") is False
        assert setup.herdr.prompts == []
        assert setup.herdr.keys == []
        assert st["extract"]["unknown_owner"] == "unknown owner: 4100"
    elif case == "old-before":
        assert any("left alone" in line for line in setup.logs)
    elif case == "adopt":
        assert any("adopted" in line for line in setup.logs)
        assert setup.rt.stop(setup.session, st, "idle") is True
        assert setup.herdr.prompts == [("extract", "/exit")]
    elif case == "log-once":
        setup.rt.tick()
        setup.rt.tick()
        assert setup.team.load_state()["extract"].get("identity") == {"pid": 4100, "birth": 1060.0}
        assert len([line for line in setup.logs if "adopted" in line]) == 1


@pytest.mark.parametrize("case", [pytest.param("nudge", id="mismatch"), pytest.param("dialog", id="dialog-mismatch")])
def test_cmd_halt_nudge_identity(halt_teams, monkeypatch, capsys, case):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1001.0
    rt.herdr.screen = SCREEN_TYPED
    if case == "dialog":
        rt.herdr.reads = ["Exit and stop tasks"] * 3
    team.save_state({session.key: {"starting_at": 1000.0, "identity": {"pid": 4100, "birth": 1000.0}}})
    clock = Clock()
    monkeypatch.setattr("time.time", clock.now)
    monkeypatch.setattr("time.sleep", clock.sleep)
    monkeypatch.setattr(scheduler, "ts", clock.now)

    with pytest.raises(SystemExit):
        cmd_halt(team, rt, SimpleNamespace(reason="test", wait=6, grace=0))
    assert [text for target, text in rt.herdr.prompts if target == session.agent and text == "/exit"] == []
    assert rt.herdr.keys == []
    output = capsys.readouterr().out
    if case == "nudge":
        assert "not interrupted" in output
    else:
        assert team.load_state()[session.key]["unknown_owner"] == "unknown owner: 4100"
        assert any("unknown owner: 4100" in line and "not answered" in line for line in output.splitlines())


@pytest.mark.parametrize(
    ("birth", "closed"),
    [pytest.param(1001.0, [], id="unknown-owner"), pytest.param(1000.0, ["w1"], id="matched")],
)
def test_cmd_down_close_identity(exit_dialog_setup, monkeypatch, capsys, birth, closed):
    setup = exit_dialog_setup
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.births["extract"] = birth
    setup.team.save_state({"extract": {"starting_at": 1000.0, "identity": {"pid": 4100, "birth": 1000.0}}})
    monkeypatch.setattr("time.sleep", lambda _: None)

    cmd_down(setup.team, setup.rt, SimpleNamespace(close=True))

    assert setup.herdr.workspace_closes == closed
    if not closed:
        output = capsys.readouterr().out
        assert "workspace" in output and "kept" in output and "unknown owner" in output
    else:
        assert setup.herdr.prompts == [("extract", "/exit")]

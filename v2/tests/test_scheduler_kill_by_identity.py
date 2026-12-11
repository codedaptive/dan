"""Session stops must belong to the process the loop started."""
from types import SimpleNamespace

import pytest

from conftest import (Clock, FakeHerdr, NOW, PermissionPromptPane, SCREEN_EMPTY, SCREEN_MAIN_VIEW,
                      SCREEN_PERMISSION, SCREEN_TYPED, integration_module)
from codeteam2 import scheduler
from codeteam2.cli.cmd_halt import cmd_halt
from codeteam2.cli.cmd_down import cmd_down

pytestmark = integration_module


@pytest.mark.parametrize("case, pid, birth, owner", [
    pytest.param("match", 4100, 1000.0, None, id="match"),
    pytest.param("reused-pid", 4100, 1001.0, "unknown owner: 4100", id="reused-pid"),
    pytest.param("new-process", 4101, 1000.0, "unknown owner: 4101", id="new-process"),
    pytest.param("pre-change-unrecorded", 4100, 1000.0, None, id="pre-change-unrecorded"),
    pytest.param("pre-change-compact", 4100, 1000.0, None, id="pre-change-compact"),
    pytest.param("pre-change-left-alone", 4100, 1121.0, None, id="pre-change-left-alone"),
    pytest.param("post-change-unrecorded", 4100, 1000.0, "unknown owner: 4100", id="post-change-unrecorded"),
    pytest.param("no-start-record", 4100, 1000.0, "unknown owner: 4100", id="no-start-record"),
    pytest.param("pre-change-then-restarted", 4100, 1999.0, "unknown owner: 4100", id="pre-change-then-restarted"),
])
def test_deliver_identity(exit_dialog_setup, monkeypatch, case, pid, birth, owner):
    setup = exit_dialog_setup
    monkeypatch.setattr(scheduler, "ts", lambda: 2000.0)
    st = {"extract": {"starting_at": 1000.0, "status": "working"}}
    if case in ("match", "reused-pid", "new-process"):
        st["extract"]["identity"] = {"pid": 4100, "birth": 1000.0}
    elif case == "post-change-unrecorded":
        st["extract"]["identity_owed"] = False
    elif case == "no-start-record":
        del st["extract"]["starting_at"]
    setup.herdr.pids["extract"] = pid
    setup.herdr.births["extract"] = birth
    setup.herdr.screen = (SCREEN_MAIN_VIEW.replace("  ⏺ main", "❯ ⏺ main")
                          if case in ("reused-pid", "new-process") else SCREEN_EMPTY)
    if case in ("pre-change-left-alone", "pre-change-then-restarted"):
        setup.team.save_state(st)
        if case == "pre-change-then-restarted":
            setup.herdr.status["extract"] = "absent"
            assert setup.rt.start(setup.session, st)
            setup.herdr.births["extract"] = birth
        setup.herdr.status["extract"] = "working"
        setup.rt.tick()
        st = setup.team.load_state()

    body = "/compact" if case == "pre-change-compact" else "check this message"
    kind = "RUNTIME" if case == "pre-change-compact" else "REQUEST"
    mids = []
    for _ in range(2 if case == "pre-change-unrecorded" else 1):
        mid = setup.store.add("general", "Orc", kind, "Coord-extract", "extract", body)
        mids.append(mid)
        setup.rt.deliver(setup.session, [mid], st)

    if owner is None:
        assert len(setup.herdr.prompts) == len(mids)
        assert all(target == setup.session.agent and body in text for target, text in setup.herdr.prompts)
        assert all(setup.store.get(mid)["state"] == "delivered" for mid in mids)
        if case.startswith("pre-change"):
            assert "unknown_owner" not in st["extract"]
            assert len([line for line in setup.logs if "no recorded identity" in line]) == len(mids)
    else:
        assert setup.herdr.prompts == []
        assert setup.herdr.keys == []
        assert setup.store.get(mids[0])["state"] == "held"
        assert setup.store.get(mids[0])["note"] == owner
        assert st["extract"]["unknown_owner"] == owner
        assert any(owner in line for line in setup.logs)


@pytest.mark.parametrize("case, birth, keys", [
    pytest.param("match", 1000.0, [("extract", "2")], id="match"),
    pytest.param("reused-pid", 1001.0, [], id="reused-pid"),
    pytest.param("pre-change-unrecorded", 1000.0, [], id="pre-change-refused"),
])
def test_permission_no_identity(exit_dialog_setup, monkeypatch, case, birth, keys):
    setup = exit_dialog_setup
    monkeypatch.setattr(scheduler, "ts", lambda: NOW)
    setup.herdr.births["extract"] = birth
    setup.herdr.pane = PermissionPromptPane(SCREEN_PERMISSION, "close")
    setup.herdr.screen = setup.herdr.pane.screen()
    st = {"extract": {"starting_at": 1000.0, "prompt_since": NOW - 121}}
    if case != "pre-change-unrecorded":
        st["extract"]["identity"] = {"pid": 4100, "birth": 1000.0}

    assert setup.rt.screen_hold(setup.session, st) == "permission prompt"
    assert setup.herdr.keys == keys
    if case != "match":
        assert setup.store.pending("extract") == []
        assert setup.store.pending("orc") == []
        assert st["extract"]["unknown_owner"] == "unknown owner: 4100"
        assert st["extract"]["prompt_since"] == NOW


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


@pytest.mark.parametrize("case, prior, reason, delay", [
    ("refuse", 0, "idle", 30), ("refuse", 1, "idle", 60),
    ("refuse", 2, "idle", 120), ("refuse", 3, "idle", 240),
    ("refuse", 4, "idle", 480), ("refuse", 5, "idle", 600),
    ("refuse", 6, "idle", 600),
    ("wait", 1, "idle", 0), ("wait", 1, "swap", 0),
    ("wait", 1, "sleep", 0), ("wait", 1, "agents", 0),
    ("asked", 1, "asked", 0), ("match", 1, "asked", 0),
])
def test_stop_retry_episode(exit_dialog_setup, monkeypatch, case, prior, reason, delay):
    setup = exit_dialog_setup
    monkeypatch.setattr(scheduler, "ts", lambda: 1000.0)
    monkeypatch.setattr("time.time", lambda: 1000.0)
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.births["extract"] = 1000.0 if case == "match" else 1001.0
    rec = {"status": "idle", "identity": {"pid": 4100, "birth": 1000.0}}
    if prior:
        rec.update(unknown_owner="unknown owner: 4100", unknown_owner_since=900.0,
                   stop_refusals=prior, stop_retry_at=1001.0 if case in ("wait", "asked", "match") else 1000.0)
    st = {"extract": rec}
    calls = []
    identity = setup.herdr.agent_identity
    def counted(agent):
        calls.append(agent)
        return identity(agent)
    monkeypatch.setattr(setup.herdr, "agent_identity", counted)
    result = setup.rt.stop(setup.session, st, reason)
    if case == "wait":
        assert result is False and calls == [] and setup.logs == []
    elif case == "match":
        assert result is True and setup.herdr.prompts == [("extract", "/exit")]
        assert not rec.get("unknown_owner") and not rec.get("unknown_owner_since")
        assert not rec.get("stop_retry_at") and not rec.get("stop_refusals")
    else:
        assert result is False and calls == ["extract"]
        if case == "refuse":
            assert rec.get("stop_retry_at") == 1000.0 + delay
            assert rec.get("stop_refusals") == prior + 1
            assert rec.get("unknown_owner_since") == (900.0 if prior else 1000.0)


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

# codechi:test rit
"""Mail and keys reach a herdr seat only when its process is the one its start recorded."""

from dataclasses import replace

import pytest
from dan.scheduler.capture_identity import capture_identity
from dan.scheduler.run_record import record_end
from dan.scheduler.runtime import Runtime
from dan.scheduler.team_seat_record import TeamSeatRecord
from dan.seat.terminals_transport import TerminalsTransport
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import (
    NOW,
    SCREEN_EMPTY,
    SCREEN_MAIN_VIEW,
    SCREEN_PERMISSION,
    PermissionPromptPane,
)


@pytest.mark.parametrize("case, pid, birth, owner", [
    pytest.param("match", 4100, 1000.0, None, id="match"),
    pytest.param("reused-pid", 4100, 1001.0, "unknown owner: 4100", id="reused-pid"),
    pytest.param("new-process", 4101, 1000.0, "unknown owner: 4101", id="new-process"),
    pytest.param("pre-change-unrecorded", 4100, 1000.0, None, id="pre-change-unrecorded"),
    pytest.param("pre-change-compact", 4100, 1000.0, None, id="pre-change-compact"),
    pytest.param("pre-change-left-alone", 4100, 1121.0, None, id="pre-change-left-alone"),
    pytest.param("post-change-unrecorded", 4100, 1000.0, "unknown owner: 4100", id="post-change-unrecorded"),
    pytest.param("no-start-record", 4100, 1000.0, "unknown owner: 4100", id="no-start-record"),
])
def test_deliver_identity(exit_dialog_setup, monkeypatch, case, pid, birth, owner):
    setup = exit_dialog_setup
    monkeypatch.setattr(loop.clock, "now", lambda: 2000.0)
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
    if case == "pre-change-left-alone":
        capture_identity(setup.rt, {"extract": setup.session}, {"extract": "working"}, st, 2000.0)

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


@pytest.mark.parametrize("ended, state", [
    pytest.param(False, "delivered", id="live-address"),
    pytest.param(True, "held", id="ended-run"),
])
def test_deliver_to_recorded_address(exit_dialog_setup, ended, state):
    setup = exit_dialog_setup
    address = put_seat(setup.rt, setup.session, "extract")
    terminals, inputs = setup.rt.terminals, []
    terminals._input = lambda *sent: inputs.append(sent)
    transport = TerminalsTransport(terminals, TeamSeatRecord(setup.team))
    rt = Runtime(setup.team, replace(setup.rt.ports, transport=transport), log=setup.logs.append)
    st = setup.team.load_state()
    st["extract"].update(starting_at=1000.0, identity=None, identity_owed=True)
    if ended:
        terminals.exit(address, 0)
        record_end(st["extract"], 1001.0, 0)
    setup.team.save_state(st)
    setup.herdr.screen = SCREEN_EMPTY
    mid = setup.store.add("general", "Orc", "REQUEST", "Coord-extract", "extract", "check this message")
    rt.deliver(setup.session, [mid], st)
    assert setup.store.get(mid)["state"] == state
    assert [(to, "check this message" in text) for to, text in inputs] == ([] if ended else [(address, True)])
    assert setup.herdr.prompts == []
    assert st["extract"].get("unknown_owner") is None
    if ended:
        assert setup.store.get(mid)["note"] == "not_found"
        assert rt.tick()[1] == {"extract": "absent"}


@pytest.mark.parametrize("case, birth, keys", [
    pytest.param("match", 1000.0, [("extract", "2")], id="match"),
    pytest.param("reused-pid", 1001.0, [], id="reused-pid"),
    pytest.param("pre-change-unrecorded", 1000.0, [], id="pre-change-refused"),
])
def test_permission_no_identity(exit_dialog_setup, monkeypatch, case, birth, keys):
    setup = exit_dialog_setup
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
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
def test_capture_identity(exit_dialog_setup, case, birth, identity):
    setup = exit_dialog_setup
    rec = {"status": "working"}
    if case != "no-start":
        rec["starting_at"] = 1000.0
    if case in ("after", "before"):
        rec["identity_owed"] = True
    setup.herdr.births["extract"] = birth

    def capture():
        capture_identity(setup.rt, {"extract": setup.session}, {"extract": "working"}, {"extract": rec}, 1000.0)

    capture()
    assert rec.get("identity") == identity
    if case in ("old-before", "outside"):
        assert any("left alone" in line for line in setup.logs)
    elif case == "adopt":
        assert any("adopted" in line for line in setup.logs)
    elif case == "log-once":
        capture()
        capture()
        assert rec["identity"] == {"pid": 4100, "birth": 1060.0}
        assert len([line for line in setup.logs if "adopted" in line]) == 1


@pytest.mark.parametrize("missing", ["pane_id", "process_info"])
@pytest.mark.parametrize("capture", [True, False], ids=["capture", "delivery"])
def test_malformed_identity_aborts_tick(exit_dialog_setup, monkeypatch, missing, capture):
    setup = exit_dialog_setup
    st = {"extract": {"starting_at": 1000.0, "first_turn_seen": True, "identity_owed": capture}}
    if not capture:
        st["extract"]["identity"] = {"pid": 4100, "birth": "1000.000001"}
    mid = setup.store.add("general", "Orc", "REQUEST", "Coord-extract", "extract", "hello")

    def malformed(target):
        assert target == setup.session.agent
        raise KeyError(missing)

    monkeypatch.setattr(setup.herdr, "agent_identity", malformed)
    with pytest.raises(KeyError) as failure:
        if capture:
            capture_identity(setup.rt, {"extract": setup.session}, {"extract": "idle"}, st, 1000.0)
        else:
            setup.rt.deliver(setup.session, [mid], st)
    assert failure.value.args == (missing,)
    assert setup.store.get(mid)["state"] == "queued"
    assert setup.herdr.prompts == setup.herdr.keys == []
    assert "unknown_owner" not in st["extract"]

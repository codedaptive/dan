# codechi:test rit
"""Mail reaches a seat at its recorded address; a herdr seat's process is recorded at its start."""

import pytest
from dan.scheduler.capture_identity import capture_identity
from dan.scheduler.run_record import record_end
from dan.testing.scheduler_put_seat import put_seat

from loop_support import starts_turns


@pytest.mark.parametrize("ended, state", [
    pytest.param(False, "delivered", id="live-address"),
    pytest.param(True, "held", id="ended-run"),
])
def test_deliver_to_recorded_address(exit_dialog_setup, ended, state):
    setup = exit_dialog_setup
    address = put_seat(setup.rt, setup.session, "extract")
    inputs = starts_turns(setup.rt.terminals)
    st = setup.team.load_state()
    st["extract"].update(starting_at=1000.0, identity=None, identity_owed=True)
    if ended:
        setup.rt.terminals.exit(address, 0)
        record_end(st["extract"], 1001.0, 0)
    setup.team.save_state(st)
    mid = setup.store.add("general", "Orc", "REQUEST", "Coord-extract", "extract", "check this message")
    setup.rt.deliver(setup.session, [mid], st)
    assert setup.store.get(mid)["state"] == state
    assert [(to, "check this message" in text) for to, text in inputs] == ([] if ended else [(address, True)])
    assert setup.herdr.prompts == []
    assert st["extract"].get("unknown_owner") is None
    if ended:
        assert setup.store.get(mid)["note"] == "not_found"
        assert setup.rt.tick()[1] == {"extract": "absent"}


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
def test_malformed_identity_aborts_tick(exit_dialog_setup, monkeypatch, missing):
    setup = exit_dialog_setup
    st = {"extract": {"starting_at": 1000.0, "first_turn_seen": True, "identity_owed": True}}

    def malformed(target):
        assert target == setup.session.agent
        raise KeyError(missing)

    monkeypatch.setattr(setup.herdr, "agent_identity", malformed)
    with pytest.raises(KeyError) as failure:
        capture_identity(setup.rt, {"extract": setup.session}, {"extract": "idle"}, st, 1000.0)
    assert failure.value.args == (missing,)
    assert "unknown_owner" not in st["extract"]

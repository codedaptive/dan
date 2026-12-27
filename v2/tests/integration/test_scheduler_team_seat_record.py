# codechi:test zit

import pytest

from dan.scheduler.record_end import record_end
from dan.scheduler.record_start import record_start
from dan.scheduler.team_seat_record import TeamSeatRecord
from dan.team.team import Team


@pytest.mark.parametrize(
    "state,seat,expected",
    [
        pytest.param("live", "demo-orc", "t1", id="live-run"),
        pytest.param("ended", "demo-orc", None, id="ended-run"),
        pytest.param("live", "demo-unknown", None, id="unknown-seat"),
        pytest.param("other", "demo-orc", None, id="other-seat-run"),
        pytest.param("empty", "demo-orc", None, id="no-record"),
    ],
)
def test_team_seat_record_live_address(tmp_path, team_inputs, state, seat, expected):
    team = Team(*team_inputs(tmp_path, product="demo", lanes=["writer"], env={"HOME": str(tmp_path)}))
    sessions = {session.key: session for session in team.sessions()}
    records = team.load_state()
    if state != "empty":
        rec = records.setdefault(sessions["writer" if state == "other" else "orc"].key, {})
        record_start(rec, "t1", 10.0, "mail", None)
        if state == "ended":
            record_end(rec, 20.0, 0)
    team.save_state(records)
    requested = sessions["orc"].agent if seat == "demo-orc" else seat
    assert TeamSeatRecord(team).live_address(requested) == expected

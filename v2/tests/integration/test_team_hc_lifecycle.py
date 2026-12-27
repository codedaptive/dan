# codechi:test rit
import time

import pytest

from dan.contracts.program.hc_session_guard import hc_session_guard
from dan.model.scheduler import START_GRACE_S


@pytest.mark.parametrize("case", ["up", "down", "reboot", "halt"])
def test_team_hc_lifecycle(case, hc_team):
    team, seats, core, session, terminals = hc_team.team, hc_team.seats, hc_team.core, hc_team.session, hc_team.terminals
    command, live, wait_for, started = hc_team.command, hc_team.live, hc_team.wait_for, hc_team.started
    stand_in_prompt, tmp_path = hc_team.stand_in_prompt, hc_team.tmp_path
    assert [seat.key for seat in seats] == ["orc"]
    assert terminals is not None
    command("up")
    wait_for(started)
    if case != "halt":
        assert stand_in_prompt(tmp_path, 1)
    if case == "down":
        command("down")
        wait_for(lambda: not any(t.labels.get("dan.seat") in {seat.agent for seat in seats} for t in live()))
    elif case == "reboot":
        before = {seat.key: team.load_state()[seat.key]["address"] for seat in seats}
        hc_session_guard({"HC_SESSION": session})
        core.stop(session)
        with team.state_lock():
            state = team._read_state()
            for seat in seats:
                state[seat.key]["starting_at"] = time.time() - START_GRACE_S - 1
            team._write_state(state)
        log = team.dir / "codeteam2.log"
        before_log = log.read_text()
        command("up", "--if-was-up", "--resume")
        wait_for(started)
        state = team.load_state()
        lines = [line.split(" ", 2)[-1] for line in log.read_text()[len(before_log):].splitlines()]
        for seat in seats:
            ended = [line for line in lines if line.startswith(f"run end {seat.display} at {before[seat.key]}:")]
            assert len(ended) == 1
            assert "end_reason lost" in ended[0]
            record = state[seat.key]
            assert record["previous_address"] == before[seat.key]
            assert record["end_reason"] is None
            assert terminals.get(record["address"]).state == "live"
    elif case == "halt":
        wait_for(lambda: all(any(t.labels.get("dan.seat") == seat.agent and t.status is not None
                                 and t.status.state == "done" for t in live()) for seat in seats))
        output = command("halt", "--wait", "1", "--grace", "0")
        state = team.load_state()
        assert all(state[seat.key]["stop_reason"] == "killed" for seat in seats)
        assert all(seat.display in output for seat in seats)
        assert "killed" in output
        assert not any(t.labels.get("dan.seat") in {seat.agent for seat in seats} for t in live())

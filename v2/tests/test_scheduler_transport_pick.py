# codechi:test rit
import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.errors import Refused
from dan.scheduler.team_seat_record import TeamSeatRecord
from dan.seat.terminals_transport import TerminalsTransport
from dan.testing.scheduler_put_seat import put_seat
from dan.testing.scheduler_team import FakeTeam
from loop_support import make_runtime, starts_turns


@pytest.mark.parametrize("recorded", [pytest.param(True, id="recorded"), pytest.param(False, id="no-run")])
def test_transport_uses_the_team_record(tmp_path, recorded):
    team, terminals = FakeTeam(tmp_path, ["a"]), FakeTerminals()
    seat = team.session("a")
    terminals.run("decoy", "/work", ["bash"], labels={"dan.team": team.product, "dan.seat": seat.agent})
    sent = starts_turns(terminals)
    transport = TerminalsTransport(terminals, TeamSeatRecord(team))
    if recorded:
        address = put_seat(make_runtime(team, terminals=terminals), seat, "a")
        assert transport.deliver(seat.agent, "[codeteam] hello") is True
        assert sent == [(address, "[codeteam] hello\r")]
        return
    with pytest.raises(Refused) as refused:
        transport.deliver(seat.agent, "[codeteam] hello")
    assert refused.value.code == "not_found"
    assert sent == []

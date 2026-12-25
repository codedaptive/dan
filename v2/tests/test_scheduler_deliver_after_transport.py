import pytest

from dan.fakes.panes import FakePanes
from dan.fakes.terminals import FakeTerminals
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_put_seat import put_seat
from loop_support import make_runtime, starts_turns


@pytest.mark.parametrize("status, expected", [
    pytest.param("blocked", "held", id="refused"),
    pytest.param("idle", "delivered", id="returns"),
])
def test_deliver_after_transport(tmp_path, monkeypatch, team_inputs, status, expected):
    team = Team(*team_inputs(tmp_path, lanes=["a"]))
    seat = team.session("a")
    store, terminals, seen = FakeStore(), FakeTerminals(), []
    starts_turns(terminals)
    runtime = make_runtime(team, log=lambda _: None, herdr=FakePanes(loop.clock), store=store, terminals=terminals)
    terminals.report(put_seat(runtime, seat, "a"), status)
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "hello")
    send = terminals.send

    def observe(*args, **kwargs):
        seen.append(store.get(mid)["state"])
        return send(*args, **kwargs)

    monkeypatch.setattr(terminals, "send", observe)
    runtime.deliver(seat, mid, team.load_state())

    assert seen == ["queued"]
    assert store.get(mid)["state"] == expected

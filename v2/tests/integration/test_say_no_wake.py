# codechi:test rit
"""Scheduler delivery policy for existing messages, including redelivery after a refusal."""
import pytest

from dan.model.mail import FLAG_NO_WAKE
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_put_seat import put_seat
from loop_support import FakeHerdr, FakeTeam, make_runtime, starts_turns


@pytest.mark.parametrize("case", ["running", "absent-rewrites", "later-running", "plain-wakes"])
def test_tick_no_wake(tmp_path, case):
    team = FakeTeam(tmp_path, ["designer"])
    session = team.session("designer")
    herdr = FakeHerdr({s.agent: "absent" for s in team.sessions()})
    state = team.load_state()
    for s in team.sessions():
        herdr.births[s.agent] = 1000.0
        state.setdefault(s.key, {})["identity"] = herdr.agent_identity(s.agent)
    team.save_state(state)
    store = FakeStore()
    flags = 0 if case == "plain-wakes" else FLAG_NO_WAKE
    mid = store.add("general", "codeteam", "NOTE", "designer", session.key, "held message", flags=flags)
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    sent = starts_turns(rt.terminals)
    if case == "running":
        rt.terminals.report(put_seat(rt, session, session.key), "idle")
    acts, _ = rt.tick()
    if case == "plain-wakes":
        assert any(a[0] == "start" and a[1] == session.key for a in acts)
        assert [term.name for term in rt.terminals.list()] == [session.agent]
    elif case == "running":
        assert store.get(mid)["state"] == "delivered"
        assert any("held message" in text for _, text in sent)
    else:
        assert store.get(mid)["state"] == "queued"
        assert not rt.terminals.list() and not sent
        if case == "absent-rewrites":
            store.mark(mid, "held", "refused")
            address = put_seat(rt, session, session.key)
            rt.terminals.report(address, "working")
            rt.tick()
            rt.terminals.exit(address, 0)
            rt.tick()
            assert store.get(mid)["state"] == "queued"
            assert not rt.terminals.list() and not sent
            store.mark(mid, "delivered")
            rt.redeliver(session, [mid], team.load_state())
            rt.tick()
            assert store.get(mid)["state"] == "queued"
            assert not rt.terminals.list() and not sent
        else:
            rt.terminals.report(put_seat(rt, session, session.key), "idle")
            rt.tick()
            assert store.get(mid)["state"] == "delivered"
            assert any("held message" in text for _, text in sent)

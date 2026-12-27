# codechi:test rit
import json

from dan.testing import scheduler as loop
from test_api_retry_wait import START, bodies, proof, request, setup, write_records


def test_hung_helpers_preserves_wait_clock_when_read_deferred(setup):
    s = setup
    folder = s.paths["a"].parent / "sid-a" / "subagents"
    path = folder / "agent-waiter42.jsonl"
    write_records(path, request(START - 1000))
    loop.write(folder / "agent-waiter42.meta.json", json.dumps({"description": "compile worker"}))
    state = s.team.load_state()
    session = s.team.session("a")
    s.rt.hung_helpers(session, state, "working")
    assert state["a"]["helpers"]["waiter42"]["found"] == START
    assert bodies(s.store, "a") == []

    loop.files.append(path, "\n")
    s.now[0] = START + 1
    budget = s.rt.read_budget
    budget.left = 0
    budget.overdrawn = True
    before = budget.deferrals
    s.rt.hung_helpers(session, state, "working")
    assert budget.deferrals > before
    assert state["a"]["helpers"]["waiter42"]["found"] == START
    assert bodies(s.store, "a") == []

    proof(opus=START + 1)
    s.now[0] = START + 2
    budget.reset()
    s.rt.hung_helpers(session, state, "working")
    assert state["a"]["helpers"]["waiter42"]["found"] == START
    assert state["a"]["helpers"]["waiter42"]["named"] is True
    notes = bodies(s.store, "a")
    assert len(notes) == 1
    assert "waiter42 (compile worker), waiting since" in notes[0]

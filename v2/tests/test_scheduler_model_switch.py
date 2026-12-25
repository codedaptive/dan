# codechi:test zit
"""Model switch checks through the runtime and a completed tick."""
import json
from types import SimpleNamespace

import pytest
from dan.manifest.seats import seat_name
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import DiskTeam, FakeHerdr, SCREEN_EMPTY, make_runtime


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(loop.clock, "now", lambda: 1796205610.0)
    team = DiskTeam(tmp_path, ["orc", "a"])
    team.t.home = team.dir
    team.render_roles = lambda: None
    team.gather_s = 10**12
    team.data.manifest["seats"] = {"orchestrator": "Orc-Fake"}
    herdr = FakeHerdr({"orc": "idle", "a": "idle"})
    herdr.screen = SCREEN_EMPTY
    state = {}
    for key in ("orc", "a"):
        herdr.births[key] = 1796205500.0
        state[key] = {"sid": f"sid-{key}", "transcript": str(tmp_path / f"sid-{key}.jsonl"),
                      "starting_at": 1796205500.0, "status": "working" if key == "a" else "idle",
                      "identity": herdr.agent_identity(key)}
    team.save_state(state)
    store = loop.FakeStore()
    rt = make_runtime(team, log=[].append, herdr=herdr, store=store)
    addresses, inputs = {}, []
    for key in state:
        addresses[key] = put_seat(rt, team.session(key), key)
        rt.terminals.report(addresses[key], "idle")
    rt.terminals._input = lambda *sent: inputs.append(sent)
    return SimpleNamespace(team=team, herdr=herdr, store=store, rt=rt, state=team.load_state(), addresses=addresses,
                           inputs=inputs)


@pytest.mark.parametrize("routing,model,refusal,repeat,retry,background", [
    (None, "claude-opus-4-5-20251101", None, False, False, False),
    (None, "claude-opus-4-5-20251101[1m]", None, False, False, False),
    (None, "gemini-4-neon-high", "model not allowed in this harness", False, False, False),
    ({"families": ["gpt"]}, "claude-opus-5-5",
     "only an explicit approved GPT model is allowed ([routing] families)", False, False, False),
    ({"families": ["gpt"]}, "gpt-6.3-astra", None, False, False, False),
    (None, "gemini-4-neon-high", "model not allowed in this harness", True, False, False),
    (None, "gemini-4-neon-high", "model not allowed in this harness", True, True, False),
    (None, "gemini-4-neon-high", "model not allowed in this harness", True, False, True),
], ids=["claude", "claude-1m", "wrong-harness", "narrowed", "gpt", "once", "retry-stop", "background"])
def test_model_switch(setup, routing, model, refusal, repeat, retry, background):
    s = setup
    if routing is not None:
        s.team.data.manifest["routing"] = routing
    message = {"model": model}
    if background:
        message["content"] = [{"type": "tool_use", "name": "Bash", "id": "toolu_01",
                               "input": {"command": "run tests", "run_in_background": True}}]
    loop.write(s.state["a"]["transcript"], json.dumps({
        "type": "assistant", "timestamp": "2026-12-02T10:00:00Z", "message": message}) + "\n")
    s.state["a"]["status"] = "idle"
    if retry:
        s.rt.terminals.report(s.addresses["a"], "blocked", "permission")
    s.rt.model_switch(s.team.session("a"), s.state, "idle")
    if retry:
        assert s.inputs == []
        assert len(s.store.rows) == 1
        s.rt.terminals.report(s.addresses["a"], "idle")
    if repeat:
        s.rt.model_switch(s.team.session("a"), s.state, "idle")
    assert s.inputs == ([(s.addresses["a"], "/exit\r")] if refusal and not background else [])
    if background:
        assert s.herdr.keys == []
    rows = list(s.store.rows.values())
    assert len(rows) == (1 if refusal else 0)
    if refusal:
        row = rows[0]
        assert (row["channel"], row["sender"], row["kind"], row["recipient"], row["target"]) == (
            "general", "codeteam", "NOTE", seat_name(s.team.data.manifest, "orchestrator"), "orc")
        assert all(token in row["body"] for token in ("Coord-a", model, "/model", refusal))


def test_tick(setup):
    s = setup
    loop.write(s.state["a"]["transcript"], json.dumps({
        "type": "assistant", "timestamp": "2026-12-02T10:00:00Z",
        "message": {"model": "gemini-4-neon-high"}}) + "\n")
    s.rt.tick()
    assert s.inputs == [(s.addresses["a"], "/exit\r")]
    assert all(not text.startswith("/model") for _, text in s.herdr.prompts)
    rows = list(s.store.rows.values())
    assert len(rows) == 1
    row = rows[0]
    assert (row["channel"], row["sender"], row["kind"], row["recipient"], row["target"]) == (
        "general", "codeteam", "NOTE", "Orc-Fake", "orc")
    assert all(token in row["body"] for token in (
        "Coord-a", "gemini-4-neon-high", "/model", "model not allowed in this harness"))

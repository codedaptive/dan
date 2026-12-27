# codechi:test zit
import pytest

from dan.manifest.seats import seat_name
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr
from loop_support import make_runtime


@pytest.mark.parametrize("key,model_field", [
    pytest.param("alpha", "lane_model", id="lane-with-mail"),
    pytest.param("orc", "orc_model", id="orchestrator"),
])
def test_start_refused_launch(tmp_path, team_inputs, key, model_field):
    model = "gemini-4-neon-high"
    manifest = {"model": "claude-opus-5-5", model_field: model,
                "seats": {"orchestrator": "Custom Orc"}}
    team = Team(*team_inputs(tmp_path, lanes=["alpha"], manifest=manifest, env={"HOME": str(tmp_path)}))
    session = team.session(key)
    herdr = FakeHerdr({session.agent: "idle"})
    store = FakeStore()
    runtime = make_runtime(team, log=[].append, herdr=herdr, store=store)
    mid = None
    if key != "orc":
        mid = store.add("general", "sender", "REQUEST", session.display, key, "Queued work")
    state = team.load_state()
    starting_at = state.get(key, {}).get("starting_at") or 0

    for _ in range(2):
        assert runtime.start(session, state) is False
        assert runtime.terminals.list() == []
        record = team.load_state().get(key, {})
        assert (record.get("starting_at") or 0) == starting_at
        assert not record.get("startup_mids")
        if mid is not None:
            assert [message["id"] for message in store.pending(key)] == [mid]
            assert store.get(mid)["state"] == "queued"
            assert store.get(mid)["attempts"] == 0
        assert len(herdr.notifications) == 1
        assert session.display in " ".join(herdr.notifications[0])
        assert model in " ".join(herdr.notifications[0])
        notes = [row for row in store.rows.values() if row["kind"] == "NOTE"]
        assert len(notes) == (0 if key == "orc" else 1)
        if notes:
            assert notes[0]["sender"] == "codeteam"
            assert notes[0]["recipient"] == seat_name(manifest, "orchestrator")
            assert notes[0]["target"] == "orc"
            assert session.display in notes[0]["body"]
            assert model in notes[0]["body"]

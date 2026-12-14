"""A say command and loop tick with a real team and store, and a fake herdr."""
import json

import pytest

from codeteam2.cli.main import main
from codeteam2.scheduler import Runtime
from codeteam2.store import FLAG_NO_WAKE, Store
from codeteam2.program import open_team as Team
from conftest import FakeHerdr, integration_module

pytestmark = integration_module


@pytest.mark.parametrize("case", ["running", "absent-rewrites", "later-running", "plain-wakes"])
def test_say_and_tick_no_wake(tmp_path, monkeypatch, case):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    (tmp_path / "claude.json").write_text("{}")
    monkeypatch.delenv("CODETEAM_SESSION", raising=False)
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fake"\nrepo = {json.dumps(str(tmp_path))}\nrepo_name = "fake"\nbase = "main"\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        '[[assistants]]\nname = "designer"\nrole = "designer"\ntier = "design"\n'
        '[v2]\ngather_s = 0\npatrol_min = 0\nmirror_min = 0\n'
    )
    team = Team(manifest)
    team.t.team_file.write_text(json.dumps({"lanes": {}}))
    session = team.session("designer")
    herdr = FakeHerdr({s.agent: "absent" for s in team.sessions()})
    herdr.status[session.agent] = "idle" if case == "running" else "absent"
    state = team.load_state()
    for s in team.sessions():
        herdr.births[s.agent] = 1000.0
        state.setdefault(s.key, {})["identity"] = herdr.agent_identity(s.agent)
    team.save_state(state)
    store = Store(team.dir / "messages.db")
    store.db.executescript(f"""
        CREATE TABLE flag_writes (event TEXT, flags INTEGER);
        CREATE TRIGGER flags_at_add AFTER INSERT ON messages BEGIN
            INSERT INTO flag_writes VALUES ('add', NEW.flags);
        END;
        CREATE TRIGGER flags_at_mark AFTER UPDATE OF flags ON messages
        WHEN (NEW.flags & {FLAG_NO_WAKE}) != (OLD.flags & {FLAG_NO_WAKE}) BEGIN
            INSERT INTO flag_writes VALUES ('mark', NEW.flags);
        END;
    """)
    store.db.close()
    args = ["say", str(manifest), "general", "codeteam", "NOTE", "designer", "held message"]
    if case != "plain-wakes":
        args.insert({"running": 1, "later-running": 4, "absent-rewrites": 6}[case], "--no-wake")
    main(args)
    store = Store(team.dir / "messages.db")
    try:
        rt = Runtime(team, log=lambda *_: None, herdr=herdr, store=store)
        mid = store.pending(session.key)[0]["id"]
        expected = 0 if case == "plain-wakes" else FLAG_NO_WAKE
        assert store.get(mid)["flags"] & FLAG_NO_WAKE == expected
        writes = [(row["event"], row["flags"] & FLAG_NO_WAKE)
                  for row in store.db.execute("SELECT event, flags FROM flag_writes")]
        assert writes == [("add", expected)]
        acts, _ = rt.tick()
        if case == "plain-wakes":
            assert any(a[0] == "start" and a[1] == session.key for a in acts)
            assert herdr.runs
        elif case == "running":
            assert store.get(mid)["state"] == "delivered"
            assert any("held message" in text for _, text in herdr.prompts)
        else:
            assert store.get(mid)["state"] == "queued"
            assert not herdr.runs and not herdr.prompts
            if case == "absent-rewrites":
                store.mark(mid, "held", "refused")
                herdr.status[session.agent] = "working"
                rt.tick()
                herdr.status[session.agent] = "absent"
                rt.tick()
                assert store.get(mid)["state"] == "queued"
                assert not herdr.runs and not herdr.prompts
                store.mark(mid, "delivered")
                rt.redeliver(session, [mid], team.load_state())
                rt.tick()
                assert store.get(mid)["state"] == "queued"
                assert not herdr.runs and not herdr.prompts
            else:
                herdr.status[session.agent] = "idle"
                rt.tick()
                assert store.get(mid)["state"] == "delivered"
                assert any("held message" in text for _, text in herdr.prompts)
    finally:
        store.db.close()

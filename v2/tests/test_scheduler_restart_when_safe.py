"""Restart marks through the real team and scheduler, with herdr at its boundary."""
import json

import pytest

from codeteam2 import scheduler
from codeteam2.scheduler import Runtime
from codeteam2.program import open_team as Team
from conftest import (FakeHerdr, SCREEN_DRAFTED_SUBAGENT_VIEW, SCREEN_SUBAGENT_VIEW,
                      integration_module, real_store)

pytestmark = integration_module
NOW = 1_800_000_000.0


@pytest.mark.parametrize("case,key,status,exit_sent", [
    ("working", "alpha", "working", False),
    ("mail", "alpha", "idle", False),
    ("no-turn-mail", "alpha", "idle", True),
    ("held-mail", "alpha", "idle", True),
    ("awaiting", "alpha", "idle", False),
    ("leaving", "alpha", "idle", False),
    ("blocked", "alpha", "blocked", False),
    ("view", "alpha", "idle", False),
    ("draft", "alpha", "idle", False),
    ("held", "alpha", "idle", False),
    ("background", "alpha", "idle", False),
    ("halted", "alpha", "idle", False),
    ("down", "alpha", "idle", False),
    ("idle", "alpha", "idle", True),
    ("done", "alpha", "done", True),
    ("keep-awake", "orc", "idle", True),
    ("becomes-idle", "alpha", "working", True),
    ("absent-start", "orc", "absent", False),
])
def test_restart_tick(tmp_path, monkeypatch, case, key, status, exit_sent):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    (tmp_path / "claude.json").write_text("{}")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fake"\nrepo = "{tmp_path / "repo"}"\nrepo_name = "fake"\nbase = "main"\n'
        f'worktree_root = "{tmp_path / "root"}"\n'
        '[[lanes]]\nname = "alpha"\npath = "."\n'
        '[v2]\nidle_exit_h = 0\npatrol_min = 0\nmirror_min = 0\ngather_s = 10000000000\nwarm_s = 0\n'
    )
    team = Team(manifest)
    team.disk_check_s = 0
    team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "."}}}))
    rec = {"restart_pending": True, "status": status, "state_since": NOW - 120}
    if case == "leaving":
        rec["stopping_at"] = NOW - 10
    if case == "blocked":
        rec["state_since"] = NOW
    if case == "awaiting":
        rec.update(awaiting_turn=True, delivered_at=NOW - 1, delivered_seq=1)
    if case == "view":
        rec["view"] = "request-lead"
    if case == "draft":
        rec["draft_since"] = NOW - 1
    if case == "background":
        rec["bg_until"] = NOW + 600
    if case in ("no-turn-mail", "held-mail"):
        rec["restart_pending"] = False
    team.save_state({key: rec})
    if case == "held":
        (team.t.home / "held").mkdir()
        (team.t.home / "held" / "alpha").touch()
    if case == "halted":
        (team.t.home / "HALTED").touch()
    if case == "down":
        (team.dir / "down").touch()
    herdr = FakeHerdr({"fake-orc": status if key == "orc" else "absent",
                       "fake-alpha": status if key == "alpha" else "absent"})
    # The record's start owns the process now in its pane, so a stop's identity check lets the /exit through.
    herdr.births[f"fake-{key}"] = NOW - 120
    team.save_state({key: {**rec, "identity": herdr.agent_identity(f"fake-{key}")}})
    if case == "view":
        herdr.screen = SCREEN_SUBAGENT_VIEW
    if case == "draft":
        herdr.screen = SCREEN_DRAFTED_SUBAGENT_VIEW
    monkeypatch.setattr(scheduler, "ts", lambda: NOW)
    with real_store() as store:
        lines = []
        rt = Runtime(team, log=lines.append, herdr=herdr, store=store)
        if case in ("no-turn-mail", "held-mail"):
            rt.tick()  # First sighting releases held mail and ends a no-turn episode.
            state = team.load_state()
            state["alpha"]["restart_pending"] = True
            if case == "no-turn-mail":
                state["alpha"]["no_turn"] = {"seq": 1, "prompt": None, "since": NOW - 1}
            team.save_state(state)
        if case in ("mail", "absent-start", "no-turn-mail", "held-mail"):
            mid = store.add("general", "sender", "REQUEST", key, key, "work")
            if case == "held-mail":
                store.mark(mid, "held", "agent_blocked")
        count = len(store.recent())
        rt.tick()
        if case == "becomes-idle":
            assert herdr.prompts == []
            assert team.load_state()["alpha"].get("restart_pending")
            herdr.status["fake-alpha"] = "idle"
            rt.tick()
        elif not exit_sent and case != "absent-start":
            rt.tick()
        assert len(store.recent()) == count
        if case == "no-turn-mail":
            assert team.load_state()["alpha"].get("no_turn")
            assert store.get(mid)["state"] == "queued"
        if case == "held-mail":
            assert store.get(mid)["state"] == "held"
        if case == "background":
            assert not any("skipped" in line for line in lines)
        assert herdr.keys == []
        assert herdr.prompts == ([("fake-orc", "/exit")] if case == "keep-awake" else
                                 [("fake-alpha", "/exit")] if exit_sent else [])
        if case == "absent-start":
            assert (team.dir / "launch" / "orc.sh").is_file()
            assert herdr.runs == [("p-fake-orc", f"bash {team.dir / 'launch' / 'orc.sh'}")]
        assert bool(team.load_state()[key].get("restart_pending")) is not (exit_sent or case == "absent-start")

# codechi:test rit
"""Restart marks through the real team and scheduler, with the terminals at its boundary."""
import pytest
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.team import team_inputs
from dan.testing.scheduler_put_seat import put_seat

from loop_support import (
    SCREEN_SUBAGENT_VIEW,
    SCREEN_TYPED,
    FakeHerdr,
    make_runtime,
)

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
    ("draft", "alpha", "idle", True),
    ("held", "alpha", "idle", False),
    ("background", "alpha", "idle", False),
    ("halted", "alpha", "idle", False),
    ("down", "alpha", "idle", False),
    ("idle", "alpha", "idle", True),
    ("done", "alpha", "done", True),
    ("keep-awake", "orc", "idle", True),
    ("becomes-idle", "alpha", "working", True),
    ("deadline", "alpha", "working", True),
    ("before-deadline", "alpha", "working", False),
    ("absent-start", "orc", "absent", False),
])
def test_restart_tick(tmp_path, monkeypatch, case, key, status, exit_sent):
    team = Team(*team_inputs(tmp_path, product="fake", lanes=["alpha"],
                             cfg=dict(idle_exit_h=0, patrol_min=0, mirror_min=0, gather_s=10**10, warm_s=0),
                             env={"HOME": str(tmp_path)}))
    team.disk_check_s = 0
    team.ports.files.write_text(team.settings.claude_json, "{}")
    rec = {"restart_pending": True, "status": status, "state_since": NOW - 120}
    if case == "leaving":
        rec["stopping_at"] = NOW - 10
    if case == "blocked":
        rec["state_since"] = NOW
    if case == "awaiting":
        rec.update(awaiting_turn=True, delivered_at=NOW - 1)
    if case == "view":
        rec["view"] = "request-lead"
    if case == "background":
        rec["bg_until"] = NOW + 600
    if case in ("deadline", "before-deadline"):
        rec.update(bg_until=NOW + 600, restart_marked_at=NOW - (3600 if case == "deadline" else 3599))
    if case in ("no-turn-mail", "held-mail"):
        rec["restart_pending"] = False
    team.save_state({key: rec})
    if case == "held":
        team.ports.files.ensure_folder(team.home / "held")
        team.ports.files.write_text(team.home / "held/alpha", "")
    if case == "halted":
        team.ports.files.write_text(team.home / "HALTED", "")
    if case == "down":
        loop.write(team.dir / "down", "")
    herdr = FakeHerdr({})
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    store = loop.FakeMailStore(loop.clock)
    lines = []
    rt = make_runtime(team, log=lines.append, herdr=herdr, store=store)
    loop.capture_job(rt.ports.proc, "/bin/sh", [])
    address, inputs = None, []
    if status != "absent":
        address = put_seat(rt, team.session(key), key)
        rt.terminals.report(address, status, "permission" if status == "blocked" else None)
    if case == "view":
        rt.terminals.write(address, SCREEN_SUBAGENT_VIEW)
    if case == "draft":
        rt.terminals.write(address, SCREEN_TYPED)
    rt.terminals.set_input(lambda *sent: inputs.append(sent))
    if case in ("no-turn-mail", "held-mail"):
        rt.tick()
        state = team.load_state()
        state["alpha"]["restart_pending"] = True
        if case == "no-turn-mail":
            state["alpha"]["no_turn"] = {"seq": None, "prompt": None, "since": NOW - 1}
        team.save_state(state)
    if case in ("deadline", "before-deadline"):
        rt.tick()
        rt.terminals.report(address, "idle")
        rt.terminals.report(address, "working")
    if case in ("mail", "absent-start", "no-turn-mail", "held-mail", "deadline", "before-deadline"):
        mid = store.add("general", "sender", "REQUEST", key, key, "work")
        if case == "held-mail":
            store.mark(mid, "held", "agent_blocked")
    count = len(store.recent())
    rt.tick()
    if case == "becomes-idle":
        assert inputs == []
        assert team.load_state()["alpha"].get("restart_pending")
        rt.terminals.report(address, "idle")
        rt.tick()
    elif not exit_sent and case not in ("absent-start", "before-deadline"):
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
    assert inputs == ([(address, "/exit\r")] if exit_sent else [])
    if case == "absent-start":
        assert team.ports.files.info(team.dir / "launch/orc.sh").is_file
        assert [(term.name, term.argv) for term in rt.terminals.list()] == [
            ("fake-orc", ("bash", str(team.dir / "launch/orc.sh")))]
    assert bool(team.load_state()[key].get("restart_pending")) is not (exit_sent or case == "absent-start")

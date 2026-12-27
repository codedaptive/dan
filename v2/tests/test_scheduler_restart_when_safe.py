# codechi:test rit
"""Restart marks through the real team and scheduler, with herdr at its boundary."""
from dataclasses import replace

import pytest
from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.team import team_inputs, SAVE_PUSH_OFF

from loop_support import (
    SCREEN_DRAFTED_SUBAGENT_VIEW,
    SCREEN_MAIN_VIEW,
    SCREEN_SUBAGENT_VIEW,
    FakeHerdr,
    make_runtime,
    _jsonl,
    _record,
)

NOW = 1_800_000_000.0


@pytest.mark.parametrize("case,key,status,exit_sent", [
    ("working", "alpha", "working", False),
    ("mail", "alpha", "idle", True),
    ("stop-retry", "alpha", "idle", False),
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
    team = Team(*team_inputs(tmp_path, product="fake", lanes=["alpha"],
                             cfg=dict(idle_exit_h=0, patrol_min=0, mirror_min=0,
                                      gather_s=0 if case in ("mail", "stop-retry") else 10**10, warm_s=0)), SAVE_PUSH_OFF)
    team.disk_check_s = 0
    loop.files.ensure_folder(team.session("orc").cwd)
    team.ports.files.write_text(team.settings.claude_json, "{}")
    rec = {"restart_pending": True, "status": status, "state_since": NOW - 120}
    if case == "stop-retry":
        rec["stop_retry_at"] = NOW + 600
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
        team.ports.files.ensure_folder(team.home / "held")
        team.ports.files.write_text(team.home / "held/alpha", "")
    if case == "halted":
        team.ports.files.write_text(team.home / "HALTED", "")
    if case == "down":
        loop.write(team.dir / "down", "")
    herdr = FakeHerdr({"fake-orc": status if key == "orc" else "absent",
                       "fake-alpha": status if key == "alpha" else "absent"})
    herdr.births[f"fake-{key}"] = NOW - 120
    team.save_state({key: {**rec, "identity": herdr.agent_identity(f"fake-{key}")}})
    if case == "view":
        herdr.screen = SCREEN_SUBAGENT_VIEW
    if case == "draft":
        herdr.screen = SCREEN_DRAFTED_SUBAGENT_VIEW
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    store = loop.FakeMailStore(loop.clock)
    lines = []
    rt = make_runtime(team, log=lines.append, herdr=herdr, store=store)
    loop.capture_job(rt.ports.proc, "/bin/sh", [])
    if case in ("no-turn-mail", "held-mail"):
        rt.tick()
        state = team.load_state()
        state["alpha"]["restart_pending"] = True
        if case == "no-turn-mail":
            state["alpha"]["no_turn"] = {"seq": 1, "prompt": None, "since": NOW - 1}
        team.save_state(state)
    if case in ("mail", "stop-retry", "absent-start", "no-turn-mail", "held-mail"):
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
    elif not exit_sent and case not in ("absent-start", "stop-retry"):
        rt.tick()
    assert len(store.recent()) == count
    if case == "mail":
        assert store.get(mid)["state"] == "queued"
    if case == "stop-retry":
        assert len(herdr.prompts) == 1
        assert herdr.prompts[0][0] == "fake-alpha"
        assert "work" in herdr.prompts[0][1]
        assert store.get(mid)["state"] == "delivered"
    if case == "no-turn-mail":
        assert team.load_state()["alpha"].get("no_turn")
        assert store.get(mid)["state"] == "queued"
    if case == "held-mail":
        assert store.get(mid)["state"] == "held"
    if case == "background":
        assert not any("skipped" in line for line in lines)
    assert herdr.keys == []
    if case != "stop-retry":
        assert herdr.prompts == ([("fake-orc", "/exit")] if case == "keep-awake" else
                                 [("fake-alpha", "/exit")] if exit_sent else [])
    if case == "absent-start":
        assert team.ports.files.info(team.dir / "launch/orc.sh").is_file
        assert herdr.runs == [("p-fake-orc", f"bash {team.dir / 'launch' / 'orc.sh'}")]
    assert bool(team.load_state()[key].get("restart_pending")) is not (exit_sent or case == "absent-start")


@pytest.mark.parametrize("age,turned,becomes_idle,exit_sent,mail,readable", [
    pytest.param(3600, True, False, True, False, True, id="past-hour-turned"),
    pytest.param(3599, True, False, False, False, True, id="under-hour-turned"),
    pytest.param(3600, False, False, False, False, True, id="past-hour-no-turn"),
    pytest.param(3600, False, True, True, False, True, id="past-hour-becomes-idle"),
    pytest.param(None, True, False, True, False, True, id="unstamped"),
    pytest.param(3600, True, False, True, True, True, id="past-hour-mail"),
    pytest.param(3600, True, False, False, False, False, id="past-hour-unreadable"),
])
def test_restart_deadline(tmp_path, monkeypatch, age, turned, becomes_idle, exit_sent, mail, readable):
    team = Team(*team_inputs(tmp_path, product="fake", lanes=["alpha"],
                             cfg=dict(idle_exit_h=0, patrol_min=0, mirror_min=0,
                                      gather_s=0 if mail else 10**10, warm_s=0)), SAVE_PUSH_OFF)
    team.disk_check_s = 0
    loop.files.ensure_folder(team.session("orc").cwd)
    team.ports.files.write_text(team.settings.claude_json, "{}")
    herdr = FakeHerdr({"fake-orc": "absent", "fake-alpha": "working"})
    herdr.screen = SCREEN_MAIN_VIEW if readable else None
    herdr.births["fake-alpha"] = NOW - 120
    herdr.completions = {"fake-alpha": 1}
    rec = {"restart_pending": True, "status": "working", "state_since": NOW - 120, "bg_until": NOW + 600,
           "identity": herdr.agent_identity("fake-alpha")}
    if age is not None:
        rec["restart_marked_at"] = NOW - age
    if mail:
        path = tmp_path / "session.jsonl"
        _jsonl(path, [_record("system", "2026-12-14T12:00:00Z", subtype="turn_duration")])
        rec.update(sid="session", transcript=str(path))
    team.save_state({"alpha": rec})
    clock = [NOW]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    store = loop.FakeMailStore(loop.clock)
    rt = make_runtime(team, log=lambda _: None, herdr=herdr, store=store)
    rt.ports = replace(rt.ports, child_env=lambda: {"HOME": str(tmp_path / "home")})
    loop.capture_job(rt.ports.proc, "/bin/sh", [])
    rt.tick()
    assert herdr.prompts == []
    if age is None:
        assert team.load_state()["alpha"].get("restart_marked_at") == NOW
        clock[0] += 3600
    if mail:
        mid = store.add("general", "sender", "REQUEST", "alpha", "alpha", "work")
    if turned:
        herdr.completions["fake-alpha"] = 2
    if becomes_idle:
        herdr.status["fake-alpha"] = "idle"
    rt.tick()
    if not readable:
        clock[0] += 1
        herdr.completions["fake-alpha"] = 3
        rt.tick()
    assert herdr.prompts == ([("fake-alpha", "/exit")] if exit_sent else [])
    if mail:
        assert store.get(mid)["state"] == "queued"
    record = team.load_state()["alpha"]
    if exit_sent:
        assert "restart_pending" not in record
        assert "restart_marked_at" not in record
        assert record["stop_reason"] == "asked"
    else:
        assert record["restart_pending"] is True
        assert record["restart_marked_at"] == NOW - age
    if not readable:
        path = fault_log_path(tmp_path / "home")
        lines = loop.files.read_text(path).splitlines() if loop.files.exists(path) else []
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert "alpha" in fault.reason
        notes = [row for row in store.recent() if row["kind"] == "NOTE" and row["target"] == "orc"]
        assert len(notes) == 1
        assert notes[0]["sender"] == "ccdan"

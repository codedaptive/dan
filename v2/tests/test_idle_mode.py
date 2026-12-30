# codechi:test rit
"""Idle mode exercises the scheduler, transcripts, store and launch together.

Over 150 lines because idle, hook-triggered, and transcript-following cases share one runtime scenario.
"""
import json

import pytest
from dan.model.handoff import Handoff
from dan.model.mail import RUNTIME
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler import COMPACT
from dan.testing.scheduler import utc_stamp as stamp
from dan.testing.scheduler_idle_clear import NOW, idle_scenario
from dan.testing.scheduler_idle_transcript import write_transcript
from dan.testing.scheduler_unavailable_memory import UnavailableMemory
from dan.testing.team import team_inputs
from dan.testing.scheduler_put_seat import put_seat

from loop_support import make_runtime, starts_turns


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    return idle_scenario(tmp_path, monkeypatch, make_runtime)


def test_team_idle_mode_default(tmp_path):
    assert Team(*team_inputs(tmp_path, product="scratch", env={"HOME": str(tmp_path)})).idle_mode == "compact"


def test_tick_compact_uses_refresh(scenario, monkeypatch):
    team, rt, _, _, _, _ = scenario
    team.idle_mode = "compact"
    called = []
    monkeypatch.setattr(rt, "refresh_idle", lambda *args: called.append("refresh") or [])
    monkeypatch.setattr(rt, "idle_clear", lambda *args: called.append("clear") or [], raising=False)
    rt.tick()
    assert called == ["refresh"]


@pytest.mark.parametrize("kind,ctx,guard,expected", [
    pytest.param("staff", 50_000, "ok", "staff", id="staff-at-50000"),
    pytest.param("lane", 50_000, "ok", "lane", id="lane-at-50000"),
    pytest.param("staff", 50_000, "missing-seat-resume", "missing-staff", id="staff-missing-seat-resume"),
    pytest.param("lane", 50_000, "missing-seat-resume", "missing-lane", id="lane-missing-seat-resume"),
    pytest.param("staff", 50_000, "missing-start-clean", "missing-staff", id="staff-missing-start-clean"),
    pytest.param("lane", 50_000, "missing-start-clean", "missing-lane", id="lane-missing-start-clean"),
    pytest.param("staff", 50_000, "missing-refocus", "missing-staff", id="staff-missing-refocus"),
    pytest.param("lane", 50_000, "missing-refocus", "missing-lane", id="lane-missing-refocus"),
    pytest.param("staff", 49_999, "ok", "none", id="staff-under-50000"),
    pytest.param("lane", 49_999, "ok", "none", id="lane-under-50000"),
    pytest.param("staff", 50_000, "begin-error", "before", id="begin-memory-error"),
    pytest.param("staff", 50_000, "at-begin", "staff", id="handoff-at-begin-second"),
    pytest.param("staff", 50_000, "fractional", "after", id="same-second-before-fractional-begin"),
    pytest.param("staff", 50_000, "one-before", "after", id="stale-one-second-before"),
    pytest.param("staff", 50_000, "stale", "after", id="stale-handoff"),
    pytest.param("staff", 50_000, "missing", "after", id="missing-handoff"),
    pytest.param("staff", 50_000, "finish-error", "after", id="finish-memory-error"),
    pytest.param("staff", 50_000, "background", "none", id="staff-background-task"),
    pytest.param("lane", 50_000, "held", "held", id="lane-held-mid-clear"),
    pytest.param("staff", 140_000, "hook", "staff", id="hook-staff"),
    pytest.param("lane", 140_000, "hook", "lane", id="hook-lane"),
    pytest.param("staff", 139_999, "hook", "none", id="hook-under"),
])
def test_idle_clear(scenario, monkeypatch, kind, ctx, guard, expected):
    team, rt, _, store, logs, path = scenario
    team.session("a").kind = kind
    if guard.startswith("missing-"):
        loop.files.remove(team.session("a").cwd / ".claude" / "commands" / f"{guard.removeprefix('missing-')}.md")
    net = rt.ports.net
    if guard in ("one-before", "stale"):
        team.memory.write_handoff(Handoff("a", "2026-01-01T00:00:00Z", "before"))
    if guard == "begin-error":
        team.memory = UnavailableMemory()
    hook = guard == "hook"
    if guard == "background" or hook:
        team.state["a"]["starting_at"] = NOW - 3600
    if hook:
        loop.context["CT_CTX_PREPARE"] = "0.70"
        loop.context["CODETEAM_CTX_WINDOW"] = "200000"
    write_transcript(path, ctx, background=guard == "background", idle_min=1 if hook else 51)
    address = put_seat(rt, team.session("a"), "a")
    rt.terminals.report(address, "idle")
    inputs = []
    rt.terminals.set_input(lambda *sent: inputs.append(sent))
    sessions = {s.key: s for s in team.sessions()}
    args = ({"a": "idle", "other": "working"}, {}, team.state, NOW + 0.5 if guard == "fractional" else NOW,
            set(), sessions)
    stopped = []
    real_stop = rt.stop

    def stop(session, state, reason="asked"):
        stopped.append((session.key, reason))
        return real_stop(session, state, reason=reason)

    monkeypatch.setattr(rt, "stop", stop)
    acted = rt.idle_clear(*args)
    rows = store.pending(held=True)
    assert all(row["target"] == "a" and row["kind"] == RUNTIME for row in rows)
    if expected in ("missing-staff", "missing-lane"):
        rt.idle_clear(*args)
        rows = store.pending(held=True)
        assert all(row["target"] == "a" and row["kind"] == RUNTIME for row in rows)
        assert net.requests == []
        compacted = kind == "staff" and guard != "missing-refocus"
        assert [row["body"] for row in rows] == (COMPACT if compacted else [])
        assert acted == (["a"] if compacted else [])
        assert team.state["a"].get("idle_clear") is None
        assert team.state["a"].get("seat_resume") is None
        assert stopped == []
        assert len(logs) == 1
        assert "Coord-a" in logs[0] and f"/{guard.removeprefix('missing-')}" in logs[0]
        if kind == "lane":
            assert "no clear" in logs[0] and "idle" in logs[0] and "exit" in logs[0]
        elif compacted:
            assert "no clear" in logs[0] and "compact" in logs[0]
        return
    if expected == "none":
        assert acted == []
        assert rows == []
        assert stopped == []
        assert net.requests == []
        return
    if expected == "before":
        assert acted == ["a"]
        assert [row["body"] for row in rows] == COMPACT
        assert len(logs) == 1
        assert "team memory did not answer" in logs[0] and "compacting instead" in logs[0]
        assert team.state["a"].get("idle_clear") is None
        assert net.requests == []
        assert stopped == []
        return
    assert acted == ["a"]
    assert [row["body"] for row in rows] == ["/refocus", "/start-clean a"]
    clear_state = dict(team.state["a"]["idle_clear"])
    assert set(clear_state) == {"at"}
    assert net.requests == []
    for row in rows:
        store.mark(row["id"], "delivered")
    logs.clear()
    write_transcript(path, ctx, ended=True)
    if guard == "finish-error":
        team.memory = UnavailableMemory()
    elif guard not in ("stale", "missing"):
        written_at = {"one-before": NOW - 1, "at-begin": NOW, "fractional": NOW}.get(guard, NOW + 2)
        team.memory.write_handoff(Handoff("a", stamp(written_at), "after"))
    acted = rt.idle_clear(args[0], {}, team.state, NOW + 60, {"a"} if guard == "held" else set(), sessions)
    rows = store.pending(held=True)
    assert all(row["target"] == "a" and row["kind"] == RUNTIME for row in rows)
    if expected == "held":
        assert acted == []
        assert rows == []
        assert stopped == []
        assert team.state["a"].get("idle_clear") == clear_state
        assert net.requests == []
        return
    assert acted == ["a"]
    if expected == "after":
        assert [row["body"] for row in rows] == COMPACT[1:]
        assert len(logs) == 1
        assert "handoff not read back" in logs[0] and "compacting instead" in logs[0]
        assert stopped == []
        assert net.requests == []
        return
    assert net.requests == []
    if expected == "staff":
        assert [row["body"] for row in rows] == ["/clear", "/seat-resume a"]
        assert stopped == []
        assert inputs == []
        return
    assert rows == []
    assert stopped == [("a", "idle")]
    assert team.state["a"]["seat_resume"] == "a"
    assert inputs == [(address, "/exit\r")]
    rt.terminals.exit(address, 0)
    launches = []
    monkeypatch.setattr(team, "write_launch_script",
                        lambda s, resume_sid=None, mail=None, first_prompt=None, start_id=None, binding=None,
                        delivery_id=None:
                        (launches.append((s.key, resume_sid, mail, first_prompt)) or (team.dir / "launch.sh", "new")))
    mid = store.add("general", "sender", "REQUEST", team.session("a").display, "a", "waiting mail")
    assert rt.start(team.session("a"), team.state)
    assert launches == [("a", None, None, "/seat-resume a")]
    assert store.get(mid)["state"] == "queued"
    assert net.requests == []


@pytest.mark.parametrize("clear_record,history,expected_history", [
    pytest.param(True, None, None, id="follows-clear-transcript"),
    pytest.param(False, None, None, id="ignores-other-session"),
    pytest.param(True, [{"sid": "earlier", "ended_at": 100.0}],
                 [{"sid": "earlier", "ended_at": 100.0}, {"sid": "a", "ended_at": 1_800_000_060.0}],
                 id="records-replaced-sid"),
])
def test_clear_follows_new_transcript(scenario, clear_record, history, expected_history):
    team, rt, _, store, _, old = scenario
    session = team.session("a")
    session.kind = "staff"
    loop.write(old, json.dumps({"type": "system", "timestamp": stamp(NOW - 60)}) + "\n", mtime=NOW - 60)
    rec = team.state["a"]
    if history is not None:
        rec["earlier_sids"] = history
    address = put_seat(rt, session, "a")
    sent = starts_turns(rt.terminals)
    mid = store.add("runtime", "codeteam", RUNTIME, session.display, session.key, "/clear")
    rt.deliver(session, mid, team.state)
    assert sent == [(address, "/clear\r")]
    assert rec.get("cleared_at") == NOW + 60
    assert rec["awaiting_turn"] is True

    new = old.with_name("new-session.jsonl")
    content = "<command-name>/clear</command-name>" if clear_record else "another session's work"
    loop.write(new, json.dumps({"type": "user", "timestamp": stamp(NOW + 60),
                               "message": {"role": "user", "content": content}}) + "\n", mtime=NOW + 61)
    assert rt.transcript(rec) == str(new if clear_record else old)
    assert rec["sid"] == ("new-session" if clear_record else "a")
    if expected_history is not None:
        assert rec.get("earlier_sids") == expected_history
    rt.prompt_ran(rec)
    assert rec["awaiting_turn"] is (not clear_record)

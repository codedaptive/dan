"""Idle mode exercises the scheduler, transcripts, store and launch together.

Over 150 lines because idle, hook-triggered, and transcript-following cases share one runtime scenario.
"""
from dan.testing.commands import commands
import json
from types import SimpleNamespace

import pytest
from dan.model.mail import RUNTIME
from dan.scheduler.moot_call import MOOT_URL
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler import COMPACT
from dan.testing.scheduler import utc_stamp as stamp
from dan.testing.team import team_inputs

from loop_support import FakeHerdr, FakeTeam, make_runtime, owned

NOW = 1_800_000_000.0
TOOL = "mcp__plugin_mootx01_memory__moot_file_memory"
MEMORY = "4a4c891a-0fcb-4f14-b3f7-87a32ca820bd"


def reply(net, data):
    response = {"result": {"structuredContent": {"data": data}}}
    net.route("POST", MOOT_URL, json.dumps(response).encode())


def calls(net):
    tools = []
    for method, url, body, headers, timeout in net.requests:
        assert (method, url, timeout) == ("POST", "http://127.0.0.1:4242", 5)
        assert headers == {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        request = json.loads(body)
        assert request["jsonrpc"] == "2.0" and request["id"] == 1 and request["method"] == "tools/call"
        params = request["params"]
        tools.append((params["name"], params["arguments"]))
    return tools


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    monkeypatch.setattr(loop.clock, "now", lambda: NOW + 60)
    commands = tmp_path / ".claude" / "commands"
    loop.files.ensure_folder(commands)
    for name in ("refocus", "prepare-for-compact", "recover-from-compact", "start-clean", "seat-resume"):
        loop.write(commands / f"{name}.md", "")
    team = FakeTeam(tmp_path, ["a", "other"])
    team.idle_mode = "clear"
    team.cfg = {}
    herdr = FakeHerdr({"a": "idle", "other": "working"})
    herdr.screen = "❯ "
    store = loop.FakeMailStore(loop.clock)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
    team.state = {"a": {"sid": "a", "status": "idle"}, "other": {}}
    path = tmp_path / "a.jsonl"
    team.state["a"]["transcript"] = str(path)
    yield team, rt, herdr, store, logs, path


def write_transcript(path, ctx, connected=True, filed=None, background=False, idle_min=51):
    last = NOW - idle_min * 60
    records = []
    if connected:
        records.append({"type": "attachment", "timestamp": stamp(last), "attachment": {
            "type": "deferred_tools_delta", "addedNames": [TOOL], "readdedNames": [], "removedNames": []}})
    if background:
        records.append({"type": "assistant", "timestamp": stamp(last - 1), "message": {"content": [
            {"type": "tool_use", "id": "toolu_bg", "name": "Bash", "input": {
                "command": "long task", "run_in_background": True}}]}})
    records.extend([
        {"type": "assistant", "timestamp": stamp(last), "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": ctx - 10, "cache_creation_input_tokens": 0}}},
        {"type": "system", "subtype": "turn_duration", "timestamp": stamp(last)},
    ])
    if filed is not None:
        records.append({"type": "user", "timestamp": stamp(NOW + 1),
                        "message": {"role": "user", "content": "/start-clean seat/fake/a/handoff"}})
        if filed:
            records.extend([
                {"type": "assistant", "timestamp": stamp(NOW + 2), "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "toolu_X", "name": TOOL, "input": {
                        "subject": "handoff", "location": "seat/fake/a/handoff", "content": "handoff"}}]}},
                {"type": "user", "timestamp": stamp(NOW + 3), "message": {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "toolu_X", "content": json.dumps({
                        "data": {"memory_id": MEMORY, "placement": {}, "fetch": {
                            "tool": "moot_memory_get", "arguments": {"memory_id": MEMORY}}},
                        "tool": "moot_file_memory"})}]}},
            ])
        records.append({"type": "system", "subtype": "turn_duration", "timestamp": stamp(NOW + 4)})
    loop.write(path, "".join(json.dumps(record) + "\n" for record in records))


def test_team_idle_mode_default(tmp_path):
    assert Team(*team_inputs(tmp_path, product="scratch")).idle_mode == "compact"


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
    pytest.param("staff", 50_000, "down", "before", id="before-estate-down"),
    pytest.param("staff", 50_000, "unmounted", "before", id="before-not-mounted"),
    pytest.param("staff", 50_000, "disconnected", "before", id="before-no-tools"),
    pytest.param("staff", 50_000, "no-filing", "after", id="after-no-filing"),
    pytest.param("staff", 50_000, "no-readback", "after", id="after-readback-unavailable"),
    pytest.param("staff", 50_000, "background", "none", id="staff-background-task"),
    pytest.param("lane", 50_000, "held", "held", id="lane-held-mid-clear"),
    pytest.param("staff", 140_000, "hook", "staff", id="hook-staff"),
    pytest.param("lane", 140_000, "hook", "lane", id="hook-lane"),
    pytest.param("staff", 139_999, "hook", "none", id="hook-under"),
])
def test_idle_clear(scenario, monkeypatch, kind, ctx, guard, expected):
    team, rt, herdr, store, logs, path = scenario
    team.session("a").kind = kind
    if guard.startswith("missing-"):
        loop.files.remove(team.session("a").cwd / ".claude" / "commands" / f"{guard.removeprefix('missing-')}.md")
    net = rt.ports.net
    if guard != "down":
        state = "unmounted" if guard == "unmounted" else "mounted"
        reply(net, {"state": state})
    hook = guard == "hook"
    if guard == "background" or hook:
        team.state["a"]["starting_at"] = NOW - 3600
    if hook:
        loop.context["CT_CTX_PREPARE"] = "0.70"
        loop.context["CODETEAM_CTX_WINDOW"] = "200000"
    write_transcript(path, ctx, connected=guard != "disconnected", background=guard == "background",
                     idle_min=1 if hook else 51)
    herdr.births["a"] = NOW - 3600
    owned(herdr, team.state, "a")           # the process in its pane is the one its start recorded
    sessions = {s.key: s for s in team.sessions()}
    args = ({"a": "idle", "other": "working"}, {}, team.state, NOW, set(), sessions)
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
        return
    if expected == "before":
        assert acted == ["a"]
        assert [row["body"] for row in rows] == COMPACT
        assert len(logs) == 1
        assert "moot did not answer" in logs[0] and "compacting instead" in logs[0]
        assert stopped == []
        return
    assert acted == ["a"]
    assert [row["body"] for row in rows] == ["/refocus", "/start-clean seat/fake/a/handoff"]
    for row in rows:
        store.mark(row["id"], "delivered")
    logs.clear()
    write_transcript(path, ctx, filed=guard != "no-filing")
    assert calls(net) == [("moot_estate_ping", {})]
    if guard == "no-readback":
        net.route("POST", MOOT_URL, b"", status=503)
    else:
        reply(net, {"memory_id": MEMORY, "content": "handoff"})
    clear_state = dict(team.state["a"]["idle_clear"])
    acted = rt.idle_clear(args[0], {}, team.state, NOW + 60, {"a"} if guard == "held" else set(), sessions)
    rows = store.pending(held=True)
    assert all(row["target"] == "a" and row["kind"] == RUNTIME for row in rows)
    if expected == "held":
        assert acted == []
        assert rows == []
        assert stopped == []
        assert team.state["a"].get("idle_clear") == clear_state
        return
    if expected == "after":
        assert [row["body"] for row in rows] == COMPACT[1:]
        assert len(logs) == 1
        assert "handoff not read back" in logs[0] and "compacting instead" in logs[0]
        assert stopped == []
        if guard == "no-readback":
            assert ("moot_memory_get", {"memory_id": MEMORY}) in calls(net)
        return
    assert ("moot_memory_get", {"memory_id": MEMORY}) in calls(net)
    if expected == "staff":
        assert [row["body"] for row in rows] == ["/clear", "/seat-resume seat/fake/a/handoff"]
        assert stopped == []
        assert herdr.prompts == []
        return
    assert rows == []
    assert stopped == [("a", "idle")]
    assert herdr.prompts == [("a", "/exit")]
    launches = []
    monkeypatch.setattr(team, "write_launch_script", lambda s, resume_sid=None, mail=None, first_prompt=None:
                        (launches.append((s.key, resume_sid, mail, first_prompt)) or (team.dir / "launch.sh", "new")))
    mid = store.add("general", "sender", "REQUEST", team.session("a").display, "a", "waiting mail")
    assert rt.start(team.session("a"), team.state)
    assert launches == [("a", None, None, "/seat-resume seat/fake/a/handoff")]
    assert store.get(mid)["state"] == "queued"


def test_clear_refresh_allows_mail_and_compact_now(scenario, monkeypatch):
    team, rt, herdr, store, _, path = scenario
    reply(rt.ports.net, {"state": "mounted"})
    write_transcript(path, 50_000)
    herdr.births["a"] = NOW - 3600
    owned(herdr, team.state, "a")
    sessions = {s.key: s for s in team.sessions()}
    assert rt.idle_clear({"a": "idle", "other": "working"}, {}, team.state, NOW, set(), sessions) == ["a"]
    clear_rows = store.pending("a", held=True)
    assert [r["body"] for r in clear_rows] == ["/refocus", "/start-clean seat/fake/a/handoff"]
    mail = store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting mail")
    from dan.cli.cmd_compact_now import cmd_compact_now
    cmd_compact_now(commands(), team, rt, SimpleNamespace(name="a"))
    compact = [r["body"] for r in store.pending("a", held=True) if r["kind"] == RUNTIME][2:]
    for row in clear_rows:
        store.mark(row["id"], "delivered")
    rt.tick()
    assert (store.get(mail)["state"], compact) == ("delivered", [
        COMPACT[2], "Compaction done. Do steps 1-3 of .claude/commands/recover-from-compact.md (find your handoff, "
        "walk back if needed, check the repo), then carry on with the work in progress."])


@pytest.mark.parametrize("clear_record,history,expected_history", [
    pytest.param(True, None, None, id="follows-clear-transcript"),
    pytest.param(False, None, None, id="ignores-other-session"),
    pytest.param(True, [{"sid": "earlier", "ended_at": 100.0}],
                 [{"sid": "earlier", "ended_at": 100.0}, {"sid": "a", "ended_at": 1_800_000_060.0}],
                 id="records-replaced-sid"),
])
def test_clear_follows_new_transcript(scenario, clear_record, history, expected_history):
    team, rt, herdr, store, _, old = scenario
    session = team.session("a")
    session.kind = "staff"
    loop.write(old, json.dumps({"type": "system", "timestamp": stamp(NOW - 60)}) + "\n", mtime=NOW - 60)
    rec = team.state["a"]
    if history is not None:
        rec["earlier_sids"] = history
    herdr.births["a"] = NOW - 3600
    owned(herdr, team.state, "a")           # the process in its pane is the one its start recorded
    mid = store.add("runtime", "codeteam", RUNTIME, session.display, session.key, "/clear")
    rt.deliver(session, mid, team.state)
    assert herdr.prompts == [("a", "/clear")]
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

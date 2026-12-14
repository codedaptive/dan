"""The agent check replays listings across a resume, settles each start once, and stops one seat at a time for its
resume across the machine's teams."""
import datetime as dt
import json
from types import SimpleNamespace

import pytest
from dan.team.check_agents import check_agents
from dan.team.team import Team


@pytest.mark.parametrize("key, resumed, initial, base, added, removed, listed, missing, note", [
    pytest.param("a", True, ["request-lead", "preflight-checker", "test-writer", "change-reviewer"], None,
                 [], ["request-lead", "preflight-checker"], {"test-writer", "change-reviewer"},
                 {"request-lead", "preflight-checker"}, True, id="resume-delta"),
    pytest.param("a", True, None, ["request-lead", "change-reviewer"], ["test-writer"], ["request-lead"],
                 {"test-writer", "change-reviewer"}, {"request-lead", "preflight-checker"}, True, id="base-delta"),
    pytest.param("a", False, ["request-lead", "preflight-checker"], None, [], [],
                 {"request-lead", "preflight-checker"}, {"test-writer", "change-reviewer"}, True, id="first-check"),
    pytest.param("a", False, ["request-lead", "test-writer"], None, [], [],
                 {"request-lead", "test-writer"}, {"preflight-checker", "change-reviewer"}, True,
                 id="first-check-lead-only"),
    pytest.param("orc", True, ["request-lead", "preflight-checker", "test-writer", "change-reviewer"], None,
                 [], ["request-lead", "preflight-checker"], {"test-writer", "change-reviewer"},
                 {"request-lead", "preflight-checker"}, False, id="orc"),
    pytest.param("a", True, ["request-lead", "preflight-checker", "test-writer", "change-reviewer"], None,
                 [], ["test-writer"], {"request-lead", "preflight-checker", "change-reviewer"},
                 {"test-writer"}, True, id="resume-lead-capable"),
    pytest.param("a", True, ["test-writer", "change-reviewer"], None, None, [],
                 {"test-writer", "change-reviewer"}, {"request-lead", "preflight-checker"}, True,
                 id="resume-no-delta"),
])
def test_check_agents_resume(patrol_inputs, team_inputs, tmp_path, key, resumed, initial, base, added, removed, listed, missing, note):
    ports = patrol_inputs(tmp_path)
    agents = tmp_path / ".claude" / "agents"
    ports.files.ensure_folder(agents)
    ports.files.write_text((agents / "seat.md"),
        "---\nname: seat\ntools: Agent(request-lead, preflight-checker, test-writer, change-reviewer)\n---\n")
    for name in ("request-lead", "preflight-checker", "test-writer", "change-reviewer"):
        ports.files.write_text((agents / f"{name}.md"), "---\nname: agent\n---\n")
    transcript = tmp_path / "transcript.jsonl"
    records = []
    if initial is not None:
        records.append({"timestamp": "2026-11-19T19:42:05Z", "attachment": {
            "type": "agent_listing_delta", "isInitial": True, "addedTypes": initial, "removedTypes": []}})
    if resumed and added is not None:
        records.append({"timestamp": "2026-11-19T19:45:05Z", "attachment": {
            "type": "agent_listing_delta", "isInitial": False, "addedTypes": added, "removedTypes": removed}})
    ports.files.write_text(transcript, "\n".join(json.dumps(record) for record in records))
    s0 = dt.datetime.fromisoformat("2026-11-19T19:42:00+00:00").timestamp()
    s1 = dt.datetime.fromisoformat("2026-11-19T19:45:00+00:00").timestamp()
    start = s1 if resumed else s0
    rec = {"sid": "sid", "starting_at": start, "first_turn_seen": True}
    if resumed:
        rec.update(agents_checked=s0, agents_resumed=s0, agents_resume=True, agents_resumes=3)
    if base is not None:
        rec["agents_listed"] = base
    state = {key: rec}
    session = SimpleNamespace(key=key, display=key, kind="staff", agent=key, cwd=tmp_path)
    t = SimpleNamespace(home=tmp_path, repo=tmp_path, m={"seats": {"orchestrator": "Orc-Fake"}},
                        orc_name=lambda: "Orc-V1", orc_agent="seat",
                        orc_permission_mode="", orc_model="", assistants={"a": {"agent": "seat"}},
                        assistant_cwd=lambda _: tmp_path, lane_permission_mode="", model="")
    notes, logs, stops = [], [], []
    rt = SimpleNamespace(team=SimpleNamespace(t=t, cfg={}, team_json=lambda: {}),
                         store=SimpleNamespace(add=lambda *args: notes.append(args)),
                         herdr=SimpleNamespace(notify=lambda *args: None), log=logs.append,
                         transcript=lambda _: transcript, needs_observation=lambda: False,
                         stop=lambda *args: stops.append(args) or True)
    rt.team.ports = seats(team_inputs, tmp_path)
    for _ in range(3):
        check_agents(ports.files, tmp_path / "turn", rt, {key: session}, {key: "idle"}, state, start + 121, set())
    assert stops == []
    assert rec.get("agents_checked") == start
    assert not any(rec.get(name) for name in ("agents_resume", "wake_requested", "agents_waiting"))
    assert set(rec.get("agents_listed") or []) == listed
    if resumed and key != "orc":
        assert not any("listed no agents" in line for line in logs)
        assert any(all(name in line for name in listed) for line in logs)
    assert len(notes) == (1 if note else 0)
    if note:
        assert notes[0][2:5] == ("NOTE", "Orc-Fake", "orc")
        assert all(name in notes[0][5] for name in missing)
        if resumed:
            assert "not resumed because it has request-lead" not in notes[0][5]
    if not resumed:
        assert any("not resumed, it has request-lead" in line and all(name in line for name in missing)
                   for line in logs)


@pytest.mark.parametrize("count, listed, allowed, next_count, missing", [
    pytest.param(1, ["change-reviewer"], True, 2, "request-lead", id="second-resume"),
    pytest.param(2, ["change-reviewer"], True, 3, "request-lead", id="third-resume"),
    pytest.param(3, ["change-reviewer"], True, None, "request-lead", id="exhausted"),
    pytest.param(1, ["request-lead", "change-reviewer"], True, None, "test-runner", id="lead-returned"),
    pytest.param(1, ["change-reviewer"], False, None, "test-runner", id="lead-not-allowed"),
])
def test_check_agents_resume_chain(patrol_inputs, team_inputs, tmp_path, count, listed, allowed, next_count, missing):
    ports = patrol_inputs(tmp_path)
    agents = tmp_path / ".claude" / "agents"
    ports.files.ensure_folder(agents)
    names = ["change-reviewer", "test-runner"]
    if allowed:
        names.insert(0, "request-lead")
    ports.files.write_text((agents / "seat.md"), f"---\nname: seat\ntools: Agent({', '.join(names)})\n---\n")
    for name in names:
        ports.files.write_text((agents / f"{name}.md"), "---\nname: agent\n---\n")
    transcript = tmp_path / "transcript.jsonl"
    ports.files.write_text(transcript, json.dumps({"timestamp": "2026-11-19T19:45:05Z", "attachment": {
        "type": "agent_listing_delta", "isInitial": True, "addedTypes": listed, "removedTypes": []}}))
    s0 = dt.datetime.fromisoformat("2026-11-19T19:42:00+00:00").timestamp()
    s1 = dt.datetime.fromisoformat("2026-11-19T19:45:00+00:00").timestamp()
    rec = {"sid": "sid", "starting_at": s1, "first_turn_seen": True, "agents_checked": s0,
           "agents_resumed": s0, "agents_resume": True, "agents_resumes": count}
    state = {"a": rec}
    session = SimpleNamespace(key="a", display="a", kind="staff", agent="a", cwd=tmp_path)
    team = SimpleNamespace(t=SimpleNamespace(home=tmp_path, repo=tmp_path, m={"seats": {"orchestrator": "Orc-Fake"}},
                           orc_agent="seat", orc_permission_mode="", orc_model="",
                           assistants={"a": {"agent": "seat"}}, assistant_cwd=lambda _: tmp_path,
                           lane_permission_mode="", model=""), cfg={}, team_json=lambda: {})
    notes, notices, stops = [], [], []
    rt = SimpleNamespace(team=team, store=SimpleNamespace(add=lambda *args: notes.append(args)),
                         herdr=SimpleNamespace(notify=lambda *args: notices.append(args)), log=lambda _: None,
                         transcript=lambda _: transcript, needs_observation=lambda: False,
                         stop=lambda *args: stops.append(args) or True)
    rt.team.ports = seats(team_inputs, tmp_path)
    for _ in range(3):
        check_agents(ports.files, tmp_path / "turn", rt, {"a": session}, {"a": "idle"}, state, s1 + 60, set())
    if next_count is not None:
        assert len(stops) == 1
        assert rec.get("agents_resumes") == next_count
        assert notes == notices == []
    else:
        assert stops == []
        assert len(notes) == len(notices) == 1
        assert missing in notes[0][5] and missing in notices[0][1]
        assert "not resumed because it has request-lead" not in notes[0][5]
        assert rec.get("agents_checked") == s1
        assert rec.get("agents_resumes") is None


@pytest.mark.parametrize("case, first_b, waits", [
    pytest.param("waits", 30, True, id="waits"),
    pytest.param("after-check", 21, False, id="after-check"),
    pytest.param("cap", 60, False, id="cap"),
    pytest.param("refused", 1, False, id="refused"),
    pytest.param("cancelled", 30, True, id="cancelled"),
    pytest.param("other-holder", 60, False, id="other-holder"),
    pytest.param("chain", 30, True, id="chain"),
])
def test_check_agents_resume_one_at_a_time(patrol_inputs, team_inputs, tmp_path, case, first_b, waits):
    ports = patrol_inputs(tmp_path)
    agents = tmp_path / ".claude" / "agents"
    ports.files.ensure_folder(agents)
    ports.files.write_text((agents / "seat.md"), "---\nname: seat\ntools: Agent(request-lead, test-writer)\n---\n")
    for name in ("request-lead", "test-writer"):
        ports.files.write_text((agents / f"{name}.md"), "---\nname: agent\n---\n")
    start = dt.datetime.fromisoformat("2026-11-19T19:42:00+00:00").timestamp()
    t0 = start + 121
    transcript = tmp_path / "transcript.jsonl"
    ports.files.write_text(transcript, "\n".join(json.dumps(record) for record in [
        {"timestamp": "2026-11-19T19:42:05Z", "attachment": {
            "type": "agent_listing_delta", "isInitial": True, "addedTypes": ["test-writer"], "removedTypes": []}},
        {"timestamp": dt.datetime.fromtimestamp(t0 + 12, dt.timezone.utc).isoformat(), "attachment": {
            "type": "agent_listing_delta", "isInitial": False, "addedTypes": [], "removedTypes": []}},
    ]))
    keys = ("a", "b", "c") if case == "other-holder" else ("a", "b")
    runtimes, sessions, states = {}, {}, {}
    stops, logs, reads = {k: [] for k in keys}, {k: [] for k in keys}, {k: [] for k in keys}
    for key in keys:
        team = Team.__new__(Team)
        team.dir = tmp_path / key
        from dan.testing.team import team_inputs
        _, _, team.ports = team_inputs(team.dir)
        ports.files.ensure_folder(team.dir)
        team.ports = seats(team_inputs, tmp_path)
        team.manifest = f"/teams/{key}.toml"
        team.cfg = {}
        team.team_json = lambda: {}
        team.t = SimpleNamespace(manifest=team.manifest, home=tmp_path, repo=tmp_path,
                                 m={"seats": {"orchestrator": "Orc-Fake"}},
                                 orc_agent="seat", orc_permission_mode="",
                                 orc_model="", assistants={key: {"agent": "seat"}},
                                 assistant_cwd=lambda _: tmp_path, lane_permission_mode="", model="")
        def stop(session, state, reason, key=key):
            stops[key].append((session.key, reason))
            return case != "refused" or key != "a"
        def read_transcript(_, key=key):
            reads[key].append(1)
            return transcript
        runtimes[key] = SimpleNamespace(team=team, store=SimpleNamespace(add=lambda *args: None),
                                        herdr=SimpleNamespace(notify=lambda *args: None), log=logs[key].append,
                                        transcript=read_transcript, needs_observation=lambda: False, stop=stop)
        sessions[key] = SimpleNamespace(key=key, display=key, kind="staff", agent=key, cwd=tmp_path)
        states[key] = {key: {"sid": f"sid-{key}", "starting_at": start, "first_turn_seen": True}}

    check_agents(ports.files, tmp_path / "turn", runtimes["a"], {"a": sessions["a"]}, {"a": "idle"}, states["a"], t0, set())
    assert stops["a"] == [("a", "agents")]
    if case in ("after-check", "chain"):
        states["a"]["a"]["starting_at"] = t0 + 10
        if case == "after-check":
            states["a"]["a"]["agents_resumes"] = 3
        check_agents(ports.files, tmp_path / "turn", runtimes["a"], {"a": sessions["a"]}, {"a": "idle"}, states["a"], t0 + 20, set())
        if case == "chain":
            assert stops["a"] == [("a", "agents"), ("a", "agents")]
            assert states["a"]["a"].get("agents_resumes") == 2
        else:
            assert states["a"]["a"].get("agents_checked") == t0 + 10
    if case == "cancelled":
        states["a"]["a"]["bg_until"] = t0 + 100
        check_agents(ports.files, tmp_path / "turn", runtimes["a"], {"a": sessions["a"]}, {"a": "idle"}, states["a"], t0 + 20, set())
    check_agents(ports.files, tmp_path / "turn", runtimes["b"], {"b": sessions["b"]}, {"b": "idle"}, states["b"], t0 + first_b, set())
    assert stops["b"] == ([] if waits else [("b", "agents")])
    if case == "chain":
        check_agents(ports.files, tmp_path / "turn", runtimes["b"], {"b": sessions["b"]}, {"b": "idle"}, states["b"], t0 + 60, set())
        assert stops["b"] == []
        return
    if waits:
        assert all(name not in states["b"]["b"] for name in ("agents_resume", "agents_resumed", "wake_requested"))
        counts = (len(logs["b"]), len(reads["b"]))
        check_agents(ports.files, tmp_path / "turn", runtimes["b"], {"b": sessions["b"]}, {"b": "idle"}, states["b"], t0 + 59, set())
        assert (len(logs["b"]), len(reads["b"])) == counts
        assert stops["b"] == []
        check_agents(ports.files, tmp_path / "turn", runtimes["b"], {"b": sessions["b"]}, {"b": "idle"}, states["b"], t0 + 60, set())
        assert stops["b"] == [("b", "agents")]
    if case == "other-holder":
        states["a"]["a"]["agents_resumes"] = 3
        states["a"]["a"]["starting_at"] = t0 + 10
        check_agents(ports.files, tmp_path / "turn", runtimes["a"], {"a": sessions["a"]}, {"a": "idle"}, states["a"], t0 + 70, set())
        assert states["a"]["a"].get("agents_checked") == t0 + 10
        check_agents(ports.files, tmp_path / "turn", runtimes["c"], {"c": sessions["c"]}, {"c": "idle"}, states["c"], t0 + 80, set())
        assert stops["c"] == []


def seats(team_inputs, root):

    _, _, ports = team_inputs(root, assistants={key: {"agent": "seat"} for key in ("a", "b", "c")},
                              manifest={"repo": str(root), "orc_agent": "seat"})
    return ports


@pytest.mark.parametrize("invalid, error", [(False, "FileNotFoundError"), (True, "UnicodeDecodeError")])
def test_agent_check_logs_native_read_error(team_inputs, tmp_path, invalid, error):
    ports = seats(team_inputs, tmp_path)
    folder = tmp_path / ".claude/agents"
    ports.files.ensure_folder(folder)
    ports.files.write_atomic(folder / "seat.md", b"\xff" if invalid else b"---\ntools: Agent(request-lead)\n---\n")
    ports.files.write_text(folder / "request-lead.md", "")
    logs = []
    team = SimpleNamespace(ports=ports, cfg={}, team_json=lambda: {})
    rt = SimpleNamespace(team=team, transcript=lambda _: tmp_path / "missing.jsonl", log=logs.append)
    session = SimpleNamespace(key="a", kind="staff", display="A")
    state = {"a": {"starting_at": 100, "first_turn_seen": True}}
    check_agents(ports.files, tmp_path / "turn", rt, {"a": session}, {"a": "idle"}, state, 120, set())
    assert len(logs) == 1
    assert logs[0].startswith(f"agent check A: {error}: ")
    assert ("0xff" if invalid else "missing.jsonl") in logs[0]
    assert "agents_checked" not in state["a"]

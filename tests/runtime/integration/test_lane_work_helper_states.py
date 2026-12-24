# codechi:test zit
"""Patrol judges leads by their records, not by an empty or untouched tree; a dead lead's tree decides only whether the
row stays dead or, over a day old, is parked."""

import json
from types import SimpleNamespace

import pytest


@pytest.fixture
def patrol_setup(runtime_session, monkeypatch, tmp_path, watch_transcript):
    ct = runtime_session
    now = 1767268800  # 2026-01-01 12:00 UTC
    monkeypatch.setattr(ct, "lane_ledger_dir", lambda t, n, r: tmp_path)
    monkeypatch.setattr(ct, "registry_file", lambda t: tmp_path / "registry")
    monkeypatch.setattr(ct, "awaited", lambda t, n: set())
    monkeypatch.setattr(ct, "_lead_paths", lambda t, n, ids: [tmp_path / "tree"])
    team = SimpleNamespace(m={}, root=tmp_path, home=tmp_path)
    return ct, team, now, watch_transcript


@pytest.mark.parametrize("case,token,session_kind,days,active,dead,parked", [
    ("taskstop", "parent123", "current", 0, [], ["r"], 0),
    ("finished", "parent123", "current", 0, [], ["r"], 0),
    ("interrupt-text", "parent123", "current", 0, [], ["r"], 0),
    ("resume", "parent123", "current", 0, [], ["r"], 0),
    ("command", "parent123", "current", 0, ["r"], [], 0),
    ("retry", "parent123", "current", 0, ["r"], [], 0),
    ("quiet", "parent123", "current", 0, ["r"], [], 0),
    ("quiet-ended", "parent123", "current", 0, [], ["r"], 0),
    ("restarted", "parent123", "current", 0, [], ["r"], 0),
    ("answer", "parent123", "current", 0, [], [], 0),
    ("handback", "parent123", "current", 0, [], [], 0),
    ("missing", "absent", "current", 0, ["r"], [], 0),
    ("taskstop", "parent12", "current", 0, ["r"], [], 0),
    ("mixed", "parent123, agent-other", "current", 0, ["r"], [], 0),
    ("taskstop", "parent123", "none", 0, ["r"], [], 0),
    ("taskstop", "parent123", "other", 0, ["r"], [], 0),
    ("taskstop", "parent123", "current", 2, [], ["r"], 0),
    ("taskstop-no-tree", "parent123", "current", 2, [], [], 1),
    ("joined", "parent123", "current", 0, [], [], 0),
    ("abandoned", "parent123", "current", 0, [], ["r"], 0),
], ids=["taskstop", "finished", "interrupt", "resume", "blocked", "retry", "quiet-old-tree", "quiet-session-ended",
        "restarted-seat",
        "answer", "handback", "missing-tree", "partial-id", "mixed-live-and-dead",
        "no-session", "other-session", "dead-over-day-with-tree", "dead-over-day-no-tree", "joined", "abandoned"])
def test_lane_work_helper_states(runtime_session, tmp_path, case, token, session_kind, days, active, dead, parked):
    ct, now = runtime_session, 1767268800 + days * 86400
    files = ct.ports.files
    if case in ("joined", "abandoned"):
        files.ensure_folder(tmp_path / "land/wo")
        record = {"joined": True} if case == "joined" else {"removed_by": "abandoned"}
        files.write_text(tmp_path / "land/wo/tree.json", json.dumps(record))
    team = SimpleNamespace(m={}, root=tmp_path, home=tmp_path)
    ct.lane_ledger_dir = lambda *args: tmp_path
    ct.awaited = lambda *args: set()
    ct._lead_paths = lambda *args: [] if case == "taskstop-no-tree" else [tmp_path / "tree"]
    kind = {"answer": "handed back", "handback": "handed back", "retry": "retry wait",
            "command": "blocked", "quiet": "quiet", "missing": "not found"}.get(case, "dead")
    if session_kind != "current" or token == "parent12":
        kind = "not found"
    leads = [("parent123", kind, "", "2026-01-01T00:00:01.000Z")]
    if case == "mixed":
        leads.append(("other", "blocked", "", "2026-01-01T00:00:01.000Z"))
    ct.lead_states = lambda *args: leads
    files.write_text(tmp_path / ".ledger.md", f"r · lead · agent-{token}\n")
    assert ct.lane_work(team, "lane", {}, now, session="session")[1:4] == (active, dead, parked)


@pytest.mark.parametrize("ledger,active,parked", [
    ("A · waits for B · -\n", [], 0),
    ("A · lead · -\nB · lead · -\n", ["A", "B"], 0),
], ids=["v2-fake-row", "two-rows"])
def test_lane_work_no_session_no_agent_token(runtime_session, monkeypatch, tmp_path, ledger, active, parked):
    # v2's patrol test team has no .home, so registry_file(t) would raise: rows with no agent- token never read it.
    ct, now = runtime_session, 1767268800
    monkeypatch.setattr(ct, "lane_ledger_dir", lambda t, n, r: tmp_path)
    monkeypatch.setattr(ct, "awaited", lambda t, n: set())
    monkeypatch.setattr(ct, "_lead_paths", lambda t, n, ids: [])
    monkeypatch.setattr(ct, "_order_age_min", lambda t, n, name, now: 5)
    ct.ports.files.write_text(tmp_path / ".ledger.md", ledger)
    team = SimpleNamespace(m={}, root=tmp_path)
    rows, got_active, dead, got_parked, queued = ct.lane_work(team, "lane", {}, now)
    assert (got_active, dead, got_parked, queued) == (active, [], parked, [])


@pytest.mark.parametrize("case,prefix,detail,since", [
    ("taskstop", "DEAD LEAD", "TaskStop", None),
    ("command", "BLOCKED LEAD", "echo hello", "2026-01-01T00:00:01.000Z"),
    ("retry", "RETRY WAIT LEAD", None, "2026-01-01T00:00:03.000Z"),
    ("quiet", "QUIET LEAD", None, "2026-01-01T00:00:02.000Z"),
    ("handback", "HANDED BACK LEAD", None, "2026-01-01T00:00:01.000Z"),
    ("idle", "BLOCKED LEAD", "echo hello", "2026-01-01T00:00:01.000Z"),
    ("serial", "BLOCKED LEAD", "echo hello", "2026-01-01T00:00:01.000Z"),
    ("serial-one", "BLOCKED LEAD", "echo hello", "2026-01-01T00:00:01.000Z"),
    ("serial-none", "BLOCKED LEAD", "echo hello", "2026-01-01T00:00:01.000Z"),
    ("serial-led", "BLOCKED LEAD", "echo hello", "2026-01-01T00:00:01.000Z"),
    ("not-found", "LEAD NOT FOUND", None, None),
    ("not-found-serial", "LEAD NOT FOUND", None, None),
], ids=["dead", "blocked", "retry", "quiet", "handed-back-only", "blocked-no-idle", "blocked-serial",
        "serial-one", "serial-none", "serial-led", "not-found", "not-found-serial"])
def test_cmd_patrol_helper_lines(patrol_setup, monkeypatch, tmp_path, capsys, case, prefix, detail, since):
    ct, team, now, transcript = patrol_setup
    transcript.build("command" if case == "idle" or case.startswith("serial") else
                     "taskstop" if case.startswith("not-found") else case, files=ct.ports.files)
    serial = case in ("serial", "not-found-serial")
    extra_rows = {"serial-one": "q · queued · -\n", "serial-none": "",
                  "serial-led": "q · queued · agent-q1\nq2 · queued · agent-q2\n"}
    ct.ports.files.write_text(tmp_path / ".ledger.md", "r · lead · agent-parent123\n" +
                                         ("q · queued · -\n" if case == "idle" or serial else "") +
                                         ("q2 · queued · -\n" if serial else "") + extra_rows.get(case, ""))
    session = transcript.path.parent.parent.with_suffix(".jsonl")
    if case.startswith("not-found"):
        session = session.with_name("another-session.jsonl")
    monkeypatch.setattr(ct, "load_team", lambda t: {"lanes": {"lane": {}}})
    monkeypatch.setattr(ct, "load_json", lambda path, default: {
        "lane": {"state": "awake", "pid": 1, "transcript": str(session)}})
    monkeypatch.setattr(ct.ports.clock, "now", lambda: now)
    monkeypatch.setattr(ct, "transcript_quiet_min", lambda e, now: 0 if serial or case in extra_rows else ct.PATROL_IDLE_MIN + 1)
    monkeypatch.setattr(ct, "_rt", lambda: SimpleNamespace(alive=lambda pid: True))
    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", lambda session, t, team: ([], [], []))
    monkeypatch.setattr(ct, "waiting_files", lambda t, n: [])
    ct.cmd_patrol(team, SimpleNamespace(dry_run=True))
    lines = capsys.readouterr().out.splitlines()
    matching = [line for line in lines if line.startswith(f"lane: {prefix} on r")]
    assert len(matching) == 1
    assert "parent123" in matching[0]
    if case.startswith("not-found"):
        assert matching[0] == "lane: LEAD NOT FOUND on r: parent123"
        assert not any("DEAD LEAD" in line or "IDLE WITH WORK" in line for line in lines)
    if detail:
        assert detail in matching[0]
    if since:
        assert since in matching[0]
    if case in ("idle", "handback"):
        assert not any("IDLE WITH WORK" in line for line in lines)
    if serial:
        assert any(line.startswith("lane: SERIAL") and "1 lead running" in line for line in lines)
    if case in extra_rows:
        serial_lines = [line for line in lines if line.startswith("lane: SERIAL")]
        assert bool(serial_lines) == (case == "serial-one")
        if serial_lines:
            assert "1 lead running" in serial_lines[0]

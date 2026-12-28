# codechi:test rit
"""Stopping sessions with background work and transcript notifications."""
import json
from dataclasses import replace
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.record_end import record_end
from dan.scheduler.record_start import record_start
from dan.scheduler.runtime import Runtime
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing import scheduler as loop

from loop_support import NOW, DiskTeam, loop_screen, make_runtime


@pytest.mark.parametrize("reason, task, completed, prior, hold, expected", [
    ("sleep", True, False, False, False, False),
    ("idle", True, False, False, False, False),
    ("swap", True, False, False, False, False),
    pytest.param("agents", True, False, False, False, False, id="agents-running-task"),
    pytest.param("agents", False, False, False, True, False, id="agents-active-hold"),
    pytest.param("agents", False, False, False, False, True, id="agents-no-task-or-hold"),
    ("asked", True, False, False, False, True),
    ("sleep", True, True, False, False, True),
    pytest.param("sleep", True, "queue", False, False, True, id="queue-completion"),
    ("sleep", True, False, True, False, True),
    ("sleep", False, False, False, True, False),
])
def test_stop_background_work(tmp_path, reason, task, completed, prior, hold, expected):
    transcript = tmp_path / "session.jsonl"
    records = []
    if task:
        records.append({"type": "assistant", "timestamp": datetime.fromtimestamp(
            NOW - (200 if prior else 50), timezone.utc).isoformat(), "message": {"content": [
                {"type": "tool_use", "name": "Bash", "id": "toolu_01RW", "input": {
                    "command": "run tests", "description": "Run training's zone integration tests again after the doc join",
                    "run_in_background": True}}]}})
    if completed:
        notification = ("<task-notification><tool-use-id>toolu_01RW</tool-use-id>"
                        "<status>completed</status></task-notification>")
        record = {"timestamp": datetime.fromtimestamp(NOW - 10, timezone.utc).isoformat()}
        if completed == "queue":
            record.update(type="queue-operation", content=notification)
        else:
            record.update(type="user", message={"content": notification})
        records.append(record)
    loop.write(transcript, "".join(json.dumps(record) + "\n" for record in records))
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = SimpleNamespace(terminals=terminals, log=lambda message: None, screen_hold=lambda *args, **kwargs: False,
                         transcript=lambda rec: transcript, team=SimpleNamespace(product="demo"))
    session = SimpleNamespace(key="a", agent="agent-a", display="Coord-a")
    term = terminals.run(session.agent, str(tmp_path), ["bash"],
                         labels={"dan.team": "demo", "dan.seat": session.agent})
    rec = {"status": "idle", "starting_at": NOW - 100}
    record_start(rec, term.address, NOW - 100, "mail", None)
    if hold:
        rec["bg_until"] = NOW + 60
    rt.clock = loop.clock
    rt.ports = loop_screen()
    rt.files = loop.files
    with patch.object(loop.clock, "now", return_value=NOW):
        result = Runtime.stop(rt, session, {"a": rec}, reason)
    assert result is expected
    assert sent == ([(term.address, "/exit\r")] if expected else [])
    if task and not completed and not prior and reason != "asked":
        assert rec["bg_until"] == NOW + 600


def test_blocked_stop_restores_pending_fields(tmp_path):
    logs = []
    team = DiskTeam(tmp_path, ["a"])
    rt = make_runtime(team, herdr=FakeHerdr({}), log=logs.append)
    seat = team.session("a")
    term = rt.terminals.run(seat.agent, str(tmp_path), ["bash"],
                            labels={"dan.team": team.product, "dan.seat": seat.agent})
    rt.terminals.report(term.address, "blocked")
    rec = {"stopping_at": NOW - 50, "stop_reason": "sleep"}
    record_start(rec, term.address, NOW - 100, "mail", None)
    assert not rt.stop(seat, {seat.key: rec}, "asked")
    assert rec["stopping_at"] == NOW - 50
    assert rec["stop_reason"] == "sleep"
    assert "exit_confirmed" not in rec
    assert any("blocked" in line for line in logs)


@pytest.mark.parametrize("recorded, reason, restart, pid", [
    pytest.param(True, "asked", False, 9999, id="recorded-mismatched-identity"),
    pytest.param(False, "asked", False, 4100, id="no-recorded-address"),
    pytest.param(True, "swap", True, 9999, id="swap-reason-next-start"),
    pytest.param(False, "idle", False, 9999, id="no-address-mismatched-identity"),
])
def test_stop_recorded_terminal(tmp_path, recorded, reason, restart, pid):
    sent, logs = [], []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    team = DiskTeam(tmp_path, ["a"])
    team.halted = lambda: False
    session = team.session("a")
    session.kind = "staff"
    herdr = FakeHerdr({"a": "idle"})
    herdr.births["a"] = 1000.0
    base = make_runtime(team, herdr=herdr, log=logs.append)
    rt = Runtime(team, replace(base.ports, open_terminals=lambda _: terminals), log=logs.append)
    term = terminals.run(session.agent, str(session.cwd), ["bash"],
                         labels={"dan.team": team.product, "dan.seat": session.agent})
    terminals.report(term.address, "idle")
    rec = {"identity": {"pid": pid, "birth": 1000.0}, "status": "idle"}
    if recorded:
        record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    st = {"a": rec}
    team.save_state(st)
    before = loop.clock.now()
    assert rt.stop(session, st, reason) is recorded
    assert sent == ([(term.address, "/exit\r")] if recorded else [])
    assert loop.clock.now() == before
    if not recorded:
        assert any("no recorded terminal address" in line for line in logs)
    if restart:
        terminals.exit(term.address, 0)
        record_end(rec, before, 0)
        team.save_state(st)
        assert rt.start(session, st)
        assert team.load_state()["a"]["reason"] == "swap"

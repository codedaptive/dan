# codechi:test rit
"""Stopping sessions with background work and transcript notifications."""
import json
from dataclasses import replace
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.run_record import record_start, record_end
from dan.scheduler.runtime import Runtime
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_team import FakeTeam
from dan.testing import scheduler as loop

from loop_support import NOW, loop_screen, make_runtime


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
    prompts = []
    ident = {"pid": 4100, "birth": "1000"}         # the process this start recorded, still in its pane
    rt = SimpleNamespace(herdr=SimpleNamespace(agent_prompt=lambda agent, text: prompts.append(text),
                                               agent_identity=lambda agent: dict(ident)),
                         log=lambda message: None, screen_hold=lambda *args, **kwargs: False,
                         transcript=lambda rec: transcript)
    session = SimpleNamespace(key="a", agent="agent-a", display="Coord-a")
    rec = {"status": "idle", "starting_at": NOW - 100, "identity": dict(ident)}
    if hold:
        rec["bg_until"] = NOW + 60
    rt.clock = loop.clock
    rt.ports = loop_screen()
    rt.files = loop.files
    with patch.object(loop.clock, "now", return_value=NOW):
        result = Runtime.stop(rt, session, {"a": rec}, reason)
    assert result is expected
    if task and not completed and not prior and reason != "asked":
        assert rec["bg_until"] == NOW + 600


@pytest.mark.parametrize("recorded, reason, restart", [
    pytest.param(True, "asked", False, id="recorded-mismatched-identity"),
    pytest.param(False, "asked", False, id="no-recorded-address"),
    pytest.param(True, "swap", True, id="swap-reason-next-start"),
])
def test_stop_recorded_terminal(tmp_path, recorded, reason, restart):
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    team = FakeTeam(tmp_path, ["a"])
    team.halted = lambda: False
    session = team.session("a")
    session.kind = "staff"
    herdr = FakeHerdr({"a": "idle"})
    herdr.births["a"] = 1000.0
    base = make_runtime(team, herdr=herdr, log=lambda _: None)
    rt = Runtime(team, replace(base.ports, open_terminals=lambda _: terminals), log=lambda _: None)
    term = terminals.run(session.agent, str(session.cwd), ["bash"],
                         labels={"dan.team": team.product, "dan.seat": session.agent})
    terminals.report(term.address, "idle")
    rec = {"identity": {"pid": 9999 if recorded else 4100, "birth": 1000.0}, "status": "idle"}
    if recorded:
        record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    st = {"a": rec}
    team.save_state(st)
    before = loop.clock.now()
    assert rt.stop(session, st, reason) is recorded
    assert sent == ([(term.address, "/exit\r")] if recorded else [])
    assert loop.clock.now() == before
    if restart:
        terminals.exit(term.address, 0)
        record_end(rec, before, 0)
        assert rt.start(session, st)
        assert team.load_state()["a"]["reason"] == "swap"

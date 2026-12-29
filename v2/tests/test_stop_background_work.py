# codechi:test rit
"""Stopping sessions with background work and transcript notifications."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.scheduler.runtime import Runtime
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import seat_harness_stand_in

from loop_support import NOW, loop_screen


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
    pytest.param("sleep", True, "taskstop", False, False, True, id="taskstop-completion"),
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
    if completed == "taskstop":
        records.extend([
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_01RW",
              "content": "Command running in background with ID: bash123. Output is being written to: /tmp/output"}]},
             "toolUseResult": {"backgroundTaskId": "bash123"}},
            {"type": "assistant", "timestamp": datetime.fromtimestamp(NOW - 20, timezone.utc).isoformat(),
             "message": {"content": [{"type": "tool_use", "name": "TaskStop", "id": "stop-use",
                                       "input": {"task_id": "bash123"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "stop-use",
              "content": "Successfully stopped task: bash123 (run tests)"}]},
             "toolUseResult": {"message": "Successfully stopped task: bash123 (run tests)",
                               "task_id": "bash123", "task_type": "local_bash"}},
        ])
    elif completed:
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
    ident = {"pid": 4100, "birth": "1000"}
    rt = SimpleNamespace(herdr=SimpleNamespace(agent_prompt=lambda agent, text: prompts.append(text),
                                               agent_identity=lambda agent: dict(ident)),
                         log=lambda message: None, screen_hold=lambda *args, **kwargs: False,
                         transcript=lambda rec: transcript,
                         seat_harness=seat_harness_stand_in({"a": "claude_code"}),
                         team=SimpleNamespace(data=SimpleNamespace(manifest={})))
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
    assert prompts == (["/exit"] if expected else [])
    if task and not completed and not prior and reason != "asked":
        assert rec["bg_until"] == NOW + 600
    if completed == "taskstop":
        assert "bg_until" not in rec

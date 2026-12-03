"""Helper and lead state from real transcript records."""
import datetime as dt
import json
import os

import pytest

from conftest import integration_module

pytestmark = integration_module
NOW = 1_000_000.0


def stamp(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()


def record(kind, t, content=None):
    row = {"type": kind, "timestamp": stamp(t)}
    if content is not None:
        row["message"] = {"model": "claude-opus-5-5", "content": content}
    return row


def call(t, name="Bash", command="make zone-test-one", ident="toolu_1"):
    return record("assistant", t, [{"type": "tool_use", "id": ident, "name": name,
                                    "input": {"command": command, "run_in_background": True}}])


def result(t, text):
    return record("user", t, [{"type": "tool_result", "tool_use_id": "toolu_1", "content": text}])


def write(folder, ident, rows, meta, modified):
    path = folder / f"agent-{ident}.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    (folder / f"agent-{ident}.meta.json").write_text(json.dumps(meta))
    os.utime(path, (modified, modified))


@pytest.mark.parametrize("case,state,since,waits,last_what", [
    ("tool-call", "blocked", NOW - 600, "command make zone-test-one", "tool call Bash"),
    ("ticket", "blocked", NOW - 600, "command make zone-test-one (build-queue job abc123)", "answer"),
    ("background", "blocked", NOW - 600, "command make zone-test-one", "answer"),
    ("notified", "handed back", None, None, "answer"),
    ("child", "blocked", NOW - 600, "helper child17 (inspect cache), blocked", "answer"),
    ("handback", "handed back", None, None, "tool call SubagentHandback"),
    ("interrupt", "dead", None, None, "interrupt"),
    ("stopped", "dead", None, None, "prompt"),
    ("finished", "dead", None, None, "prompt"),
    ("previous-start", "dead", None, None, "prompt"),
    ("old-blocked", "blocked", NOW - 7200, "command make zone-test-one", "tool call Bash"),
    ("retry-wait", "retry wait", NOW - 7200, None, "api-request"),
    ("quiet", "quiet", NOW - 7200, None, "prompt"),
])
def test_helper_state(tmp_path, case, state, since, waits, last_what):
    from codeteam2.helpers.helper_state import helper_state

    t = NOW - (7200 if case in ("old-blocked", "retry-wait", "quiet") else 600)
    answer = record("assistant", t + 2, [{"type": "text", "text": "done"}])
    prompt = record("user", t, "continue")
    rows = [prompt]
    meta = {"description": "top task"}
    if case in ("tool-call", "old-blocked"):
        rows = [call(t)]
    elif case in ("ticket", "background", "notified", "child"):
        text = ("Async agent launched agentId: child17" if case == "child" else
                "running in background with ID: task9" +
                (" WAITING: zone-tool job wait abc123" if case == "ticket" else ""))
        rows = [call(t, "Agent" if case == "child" else "Bash"), result(t + 1, text)]
        if case == "notified":
            rows.append({"type": "attachment", "timestamp": stamp(t + 1), "attachment": {"prompt":
                        "<task-notification><task-id>task9</task-id><status>completed</status></task-notification>"}})
        rows.append(answer)
    elif case == "handback":
        rows = [call(t, "SubagentHandback")]
    elif case == "retry-wait":
        rows = [record("api-request", t)]
    elif case == "interrupt":
        rows = [record("user", t, "[Request interrupted by user]")]
    elif case == "finished":
        meta["finished"] = True
    folder = tmp_path / "sid" / "subagents"
    folder.mkdir(parents=True)
    if case == "stopped":
        stop = record("assistant", t, [{"type": "tool_use", "id": "stop1", "name": "TaskStop",
                                         "input": {"task_id": "top"}}])
        (tmp_path / "sid.jsonl").write_text(json.dumps(stop) + "\n")
    write(folder, "top", rows, meta, t)
    if case == "child":
        write(folder, "child17", [call(NOW - 60)],
              {"description": "inspect cache", "parentAgentId": "top", "toolUseId": "toolu_1"}, NOW - 60)
    last_at = t + 2 if case in ("ticket", "background", "notified", "child") else t
    started_at = NOW - 100 if case == "previous-start" else None
    assert helper_state(folder, "top", started_at) == {
        "state": state, "since": since, "waits_on": waits, "last_at": last_at,
        "last_what": last_what, "stopped": case == "stopped"}


@pytest.mark.parametrize("matches,expected", [(True, "lead42"), (False, None)], ids=["matching-lead", "no-lead"])
def test_lead_state(tmp_path, matches, expected):
    from codeteam2.lead_state import lead_state

    transcript = tmp_path / "sid-a.jsonl"
    folder = tmp_path / "sid-a" / "subagents"
    folder.mkdir(parents=True)
    tree = tmp_path / "wo" / "repair"
    write(folder, "lead42", [record("user", NOW - 600, f"Work in {tree if matches else tmp_path / 'other'}")],
          {"description": "repair lead", "finished": True}, NOW - 50)
    found = lead_state({"transcript": str(transcript), "starting_at": NOW - 100}, [tree])
    if expected is None:
        assert found is None
    else:
        assert found["id"] == expected
        assert found["description"] == "repair lead"
        assert found["state"] == "dead"

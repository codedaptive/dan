# codechi:test rit
"""Helper and lead state from real transcript records."""
import datetime as dt
import json

import pytest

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


def result(t, text, ident="toolu_1"):
    return record("user", t, [{"type": "tool_result", "tool_use_id": ident, "content": text}])


def write(ports, folder, ident, rows, meta, modified):
    path = folder / f"agent-{ident}.jsonl"
    ports.clock.wall_ns = int(modified * 1e9)
    ports.files.write_text(path, "".join(json.dumps(row) + "\n" for row in rows))
    ports.files.write_text((folder / f"agent-{ident}.meta.json"), json.dumps(meta))


@pytest.mark.parametrize("case,state,since,waits,last_what", [
    ("tool-call", "blocked", NOW - 600, "command make zone-test-one", "tool call Bash"),
    ("ticket", "blocked", NOW - 600, "command make zone-test-one (build-queue job abc123)", "answer"),
    ("background", "blocked", NOW - 600, "command make zone-test-one", "answer"),
    ("notified", "handed back", None, None, "answer"),
    ("child", "blocked", NOW - 600, "helper child17 (inspect cache), blocked", "answer"),
    ("a734cf015a47614e7", "handed back", None, None, "answer"),
    ("a000a134b81324289", "handed back", None, None, "answer"),
    ("aad63385cdda48a94", "handed back", None, None, "answer"),
    ("a511d1157a1ff8fb7", "handed back", None, None, "answer"),
    ("a0d800746e23b809b", "handed back", None, None, "answer"),
    ("a5b078d47eed687cc", "handed back", None, None, "answer"),
    ("finished-child", "handed back", None, None, "answer"),
    ("finished-tool-call", "dead", None, None, "tool call Bash"),
    ("resumed-after-answer", "retry wait", NOW - 596, None, "api-request"),
    ("handback", "handed back", None, None, "tool call SubagentHandback"),
    ("interrupt", "dead", None, None, "interrupt"),
    ("stopped", "dead", None, None, "prompt"),
    ("stopped-before-tail", "quiet", NOW - 600, None, "prompt"),
    ("stopped-inside-tail", "dead", None, None, "prompt"),
    ("finished", "dead", None, None, "prompt"),
    ("previous-start", "dead", None, None, "prompt"),
    ("old-blocked", "blocked", NOW - 7200, "command make zone-test-one", "tool call Bash"),
    ("retry-wait", "retry wait", NOW - 7200, None, "api-request"),
    ("quiet", "quiet", NOW - 7200, None, "prompt"),
])
def test_helper_state(patrol_inputs, tmp_path, case, state, since, waits, last_what):
    ports = patrol_inputs(tmp_path)
    from dan.team.helper_state import helper_state

    t = NOW - (7200 if case in ("old-blocked", "retry-wait", "quiet") else 600)
    answer = record("assistant", t + 2, [{"type": "text", "text": "done"}])
    prompt = record("user", t, "continue")
    rows = [prompt]
    meta = {"description": "top task"}
    real_launches = {
        "a734cf015a47614e7": [("ccjin status --json", "180s timeout", "bsapqti8h")],
        "a000a134b81324289": [("ccjin status --json", "30s timeout", "bo8egkpkq")],
        "aad63385cdda48a94": [("watch-agent a567d7c47372b5d5c", None, "b8e4ynarl"),
                              ("watch-agent a7e909a4756d07d70", "600s timeout", "bbmjhxqnp")],
        "a511d1157a1ff8fb7": [("watch-agent a0d800746e23b809b", None, "bjkmt3xlm"),
                              ("ccjin run tests-unit --fresh", None, "buz9kt022")],
        "a0d800746e23b809b": [("make zone-test-one", "180s timeout", "b16hexm5r"),
                              ("zone-tool job wait", "600s timeout", "b2ufrgngu")],
        "a5b078d47eed687cc": [("ccjin status --json", "120s timeout", "b1v9nwtxm"),
                              ("ccjin status tests/runtime/test_watch_agent_states.py --json",
                               "30s timeout", "bnluh7wq9")],
    }
    if case in real_launches:
        rows = []
        for i, (command, timeout, task) in enumerate(real_launches[case]):
            ident = f"toolu_{i}"
            rows.append(record("assistant", t, [{"type": "tool_use", "id": ident, "name": "Bash",
                                                  "input": {"command": command}}]))
            prefix = f"Command did not complete within its {timeout} and was" if timeout else "Command was"
            rows.append(result(t + 1, f"{prefix} moved to the background (ID: {task})", ident))
        rows.append(answer)
        meta["finished"] = True
    elif case in ("tool-call", "old-blocked", "finished-tool-call"):
        rows = [call(t)]
        if case == "finished-tool-call":
            meta["finished"] = True
    elif case in ("ticket", "background", "notified", "child", "finished-child", "resumed-after-answer"):
        is_child = case in ("child", "finished-child")
        text = ("Async agent launched agentId: child17" if is_child else
                "running in background with ID: task9" +
                (" WAITING: zone-tool job wait abc123" if case == "ticket" else ""))
        rows = [call(t, "Agent" if is_child else "Bash"), result(t + 1, text)]
        if case == "finished-child":
            meta["finished"] = True
        if case == "notified":
            rows.append({"type": "attachment", "timestamp": stamp(t + 1), "attachment": {"prompt":
                        "<task-notification><task-id>task9</task-id><status>completed</status></task-notification>"}})
        rows.append(answer)
        if case == "resumed-after-answer":
            rows.append({"type": "attachment", "timestamp": stamp(t + 3), "attachment": {"prompt":
                        "<task-notification><task-id>task9</task-id><status>completed</status></task-notification>"}})
            rows.append(record("api-request", t + 4))
    elif case == "handback":
        rows = [call(t, "SubagentHandback")]
    elif case == "retry-wait":
        rows = [record("api-request", t)]
    elif case == "interrupt":
        rows = [record("user", t, "[Request interrupted by user]")]
    elif case == "finished":
        meta["finished"] = True
    folder = tmp_path / "sid" / "subagents"
    ports.files.ensure_folder(folder)
    if case in ("stopped", "stopped-before-tail", "stopped-inside-tail"):
        stop = record("assistant", t, [{"type": "tool_use", "id": "stop1", "name": "TaskStop",
                                         "input": {"task_id": "top"}}])
        padding = '{"type":"assistant"}\n' * (185_000 if case == "stopped-inside-tail" else 190_477)
        stop_line = json.dumps(stop) + "\n"
        ports.files.write_text(tmp_path / "sid.jsonl", padding + stop_line if case == "stopped"
                               else stop_line + padding)
    write(ports, folder, "top", rows, meta, t)
    if case in ("child", "finished-child"):
        write(ports, folder, "child17", [call(NOW - 60)],
              {"description": "inspect cache", "parentAgentId": "top", "toolUseId": "toolu_1"}, NOW - 60)
    last_at = t + 2 if case in real_launches or case in ("ticket", "background", "notified", "child", "finished-child") else t
    if case == "resumed-after-answer":
        last_at = t + 4
    started_at = NOW - 100 if case == "previous-start" else None
    assert helper_state(ports.files, folder, "top", started_at) == {
        "state": state, "since": since, "waits_on": waits, "last_at": last_at,
        "last_what": last_what, "stopped": case in ("stopped", "stopped-inside-tail")}


@pytest.mark.parametrize("case,expected", [("matching-lead", "lead42"), ("no-lead", None),
                                           ("resumed", "lead42"), ("later-user", "lead42"),
                                           ("agent-id", "lead42"), ("longer-name", None),
                                           ("sentence", "lead42"), ("quoted", "lead42"),
                                           ("newline", "lead42"), ("child-path", "lead42")],
                         ids=lambda value: str(value))
def test_lead_state(patrol_inputs, tmp_path, case, expected):
    ports = patrol_inputs(tmp_path)
    from dan.patrol.lead_state import lead_state

    transcript = tmp_path / "sid-a.jsonl"
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree = tmp_path / "wo" / "repair"
    prompts = {"longer-name": f"{tree}-two", "sentence": f"Work in {tree}.",
               "quoted": f'Work in "{tree}"', "newline": f"{tree}\nmore text",
               "child-path": f"{tree}/notes.md"}
    rows = [record("user", NOW - 600, prompts.get(
        case, f"Work in {tree if case == 'matching-lead' else tmp_path / 'other'}"))]
    if case == "resumed":
        rows.append({"type": "attachment", "attachment": {"type": "queued_command",
                     "prompt": f'<agent-message from="sender">\nWork now in {tree}'}})
    elif case == "later-user":
        rows.append(record("user", NOW - 500, f"Work now in {tree}"))
    write(ports, folder, "lead42", rows, {"description": "repair lead", "finished": True}, NOW - 50)
    rec = {"transcript": str(transcript), "starting_at": NOW - 100}
    if case == "agent-id":
        try:
            found = lead_state(ports.files, rec, [], ids=["agent-lead42", "-"])
        except TypeError as exc:
            assert False, f"lead_state must accept ids: {exc}"
    else:
        found = lead_state(ports.files, rec, [tree])
    if expected is None:
        assert found is None
    else:
        assert found is not None
        assert found["id"] == expected
        assert found["description"] == "repair lead"
        assert found["state"] == "dead"


@pytest.mark.parametrize("changed,expected", [(False, None), (True, "helper2")], ids=["unchanged", "changed"])
def test_lead_state_cached_helper_reads(patrol_inputs, tmp_path, changed, expected):
    from pathlib import Path
    from dan.patrol.lead_state import lead_state

    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree = tmp_path / "wo" / "repair"
    for ident in ("helper1", "helper2", "helper3"):
        write(ports, folder, ident, [record("user", NOW - 600, "Work elsewhere")], {}, NOW - 50)

    class ReadLog:
        def __init__(self, files):
            self.files = files
            self.paths = []

        def __getattr__(self, name):
            method = getattr(self.files, name)
            if name not in ("read_bytes", "lines", "read_text", "binary_lines"):
                return method

            def read(path, *args, **kwargs):
                self.paths.append(Path(path))
                return method(path, *args, **kwargs)

            return read

    files = ReadLog(ports.files)
    rec = {"transcript": str(tmp_path / "sid-a.jsonl"), "starting_at": NOW - 100}
    reads = {}
    assert lead_state(files, rec, [tree], reads=reads) is None
    assert {path.name for path in files.paths if path.match("agent-*.jsonl")} == {
        "agent-helper1.jsonl", "agent-helper2.jsonl", "agent-helper3.jsonl"
    }
    files.paths.clear()
    if changed:
        write(ports, folder, "helper2", [record("user", NOW - 500, f"Work in {tree}")], {}, NOW - 40)
    found = lead_state(files, rec, [tree], reads=reads)
    assert (found["id"] if found is not None else None) == expected
    helper_reads = {path.name for path in files.paths if path.match("agent-*.jsonl")}
    assert helper_reads == ({"agent-helper2.jsonl"} if changed else set())

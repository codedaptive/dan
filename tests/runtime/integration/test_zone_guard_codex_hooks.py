# codechi:test zit
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import pytest

from test_zone_guard_team_env import team_env


ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("hook,args,event,matcher,timeout", [
    ("zone-guard.py", ["start"], "SessionStart", None, 10),
    ("codex-thread.py", [], "SessionStart", None, 10),
    ("zone-guard.py", ["subagent"], "SubagentStart", None, 10),
    ("zone-guard.py", ["pretool"], "PreToolUse", "^(Bash|apply_patch)$", 10),
    ("harness-guard.py", [], "PreToolUse", "^(Bash|apply_patch)$", 10),
    ("agent-effort-guard.py", [], "PreToolUse", "^(collaborationspawn_agent|spawn_agent)$", 10),
    ("provenance.py", [], "PreToolUse", "^Bash$", 10),
    ("shell-loop-guard.py", [], "PreToolUse", "^Bash$", 10),
    ("zone-guard.py", ["context"], "PostToolUse", None, 10),
    ("provenance.py", [], "PostToolUse", "^(Bash|apply_patch)$", 10),
    ("zone-guard.py", ["stop"], "Stop", None, 15),
    ("zone-guard.py", ["subagent-stop"], "SubagentStop", None, 10),
    ("review-record.py", [], "SubagentStop", None, 10),
])
def test_codex_map(hook, args, event, matcher, timeout):
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    assert mapping["codex"] == "0.179.0"
    assert mapping["entry"] == "share/claude-hooks/codex-hook.py"
    assert {"hook": hook, "args": args, "event": event, "matcher": matcher,
            "timeout": timeout} in mapping["entries"]


@pytest.mark.parametrize("seat,source,session_id,blocked", [
    ("lane", "startup", "thread-123", False),
    ("staff", "resume", "thread-456", False),
    ("lane", "startup", "thread-789", True),
])
def test_codex_session_thread(tmp_path, seat, source, session_id, blocked):
    repo, env = team_env(tmp_path, seat)
    env["PYTHONPATH"] = str(ROOT / "lib")
    manifest = Path(env["CODETEAM_MANIFEST"])
    manifest.write_text('product = "product"\nbase = "main"\n' + manifest.read_text()
                        + '\n[[assistants]]\nname = "Kong-X"\ntier = "design"\nagent = "spec-guard"\n')
    team = manifest.parent
    record = team / ("workcrews/cli" if seat == "lane" else "design/Kong-X") / ".thread.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    if blocked:
        record.mkdir()
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"]
               if entry["hook"] == "codex-thread.py" and entry["event"] == "SessionStart"]
    assert len(entries) == 1
    entry = entries[0]
    payload = {"hook_event_name": "SessionStart", "session_id": session_id, "source": source, "cwd": str(repo)}
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    if blocked:
        assert record.is_dir()
        log = (Path(env["HOME"]) / ".claude/audit/hook-events.log").read_text()
        assert "zone-guard" in log
        assert "error" in log
        assert ".thread.json" in log
    else:
        assert json.loads(record.read_text()) == {"harness": "codex", "thread_id": session_id, "source": source}


@pytest.mark.parametrize("event,args,extra,expected", [
    ("SessionStart", ["start"], {"source": "compact"}, "additionalContext"),
    ("SubagentStart", ["subagent"], {"agent_id": "agent-123", "agent_type": "port-coder-1"},
     "additionalContext"),
])
def test_codex_mapped_context(tmp_path, event, args, extra, expected):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"]
               if entry["hook"] == "zone-guard.py" and entry["event"] == event and entry["args"] == args]
    assert len(entries) == 1
    entry = entries[0]
    payload = {"hook_event_name": event, "session_id": "thread-123", "cwd": str(repo), **extra}
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stderr) == (0, "")
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == event
    assert "crates/cli" in output[expected]


@pytest.mark.parametrize("event,args", [("Stop", ["stop"]), ("SubagentStop", ["subagent-stop"])])
def test_codex_mapped_snapshot(tmp_path, event, args):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    work = tmp_path / "request"
    work.mkdir()
    gitdir = tmp_path / "gitdir"
    gitdir.mkdir()
    (work / ".git").write_text(f"gitdir: {gitdir}\n")
    (gitdir / "wuji-folder.json").write_text(json.dumps({"kind": "request", "zone": "cli"}))
    child = work / "child"
    child.mkdir()
    transcript = tmp_path / "agent.jsonl"
    transcript.write_text(json.dumps({"type": "session_meta", "payload": {"cwd": str(child)}}) + "\n"
                          + json.dumps({"type": "event_msg", "payload": {"type": "task_complete"}}) + "\n")
    marker = tmp_path / "snapshot-invocation"
    binary = tmp_path / "ccwuji"
    binary.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@" > "$SNAPSHOT_MARKER.tmp"\n'
                      'mv "$SNAPSHOT_MARKER.tmp" "$SNAPSHOT_MARKER"\n')
    binary.chmod(0o755)
    env.update(CODETEAM_CCWUJI=str(binary), SNAPSHOT_MARKER=str(marker))
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"]
               if entry["hook"] == "zone-guard.py" and entry["event"] == event and entry["args"] == args]
    assert len(entries) == 1
    entry = entries[0]
    payload = {"hook_event_name": event, "session_id": "thread-123", "cwd": str(child if event == "Stop" else repo),
               "transcript_path": str(transcript), "agent_transcript_path": str(transcript), "stop_hook_active": False}
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    deadline = time.monotonic() + 30
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert marker.exists(), "detached snapshot did not invoke ccwuji"
    assert marker.read_text().splitlines() == [str(work), "snapshot", "--actor", "codeteam-zone-guard"]
    if event == "Stop":
        audit = (Path(env["HOME"]) / ".claude/audit/hook-events.log").read_text().splitlines()
        assert any(all(value in line for value in ("lane=cli", "session_id=thread-123", "moot_note", "disabled"))
                   for line in audit)


@pytest.mark.parametrize("harness,expected", [
    ("codex", ["other_feature", "moot_note"]),
    ("claude", ["other_feature"]),
])
def test_lane_stop_disabled_features(tmp_path, harness, expected):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    manifest = Path(env["CODETEAM_MANIFEST"])
    manifest.write_text('product = "product"\nbase = "main"\n' + manifest.read_text())
    state = manifest.parent / "team/v2/state.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"cli": {"disabled_features": ["other_feature"]},
                                 "other": {"disabled_features": ["untouched"]}}))
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text("")
    payload = {"hook_event_name": "Stop", "session_id": "thread-123", "cwd": str(repo),
               "transcript_path": str(transcript), "stop_hook_active": False}
    hooks = ROOT / "share/claude-hooks"
    command = ([sys.executable, str(hooks / "codex-hook.py"), "zone-guard.py", "stop"]
               if harness == "codex" else [sys.executable, str(hooks / "zone-guard.py"), "stop"])
    for _ in range(2):
        result = subprocess.run(command, input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    records = json.loads(state.read_text())
    assert records["cli"]["disabled_features"] == expected
    assert records["other"]["disabled_features"] == ["untouched"]


@pytest.mark.parametrize("session_id,message", [("thread-compact", "Run /compact now")])
def test_codex_mapped_stop_compact(tmp_path, session_id, message):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    binary = tmp_path / "codeteam"
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)
    env["CODETEAM_BIN"] = str(binary)
    state = repo.parent / "ledger/ctx-state.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"session": session_id, "prompted": 1}))
    transcript = tmp_path / "rollout.jsonl"
    transcript.write_text(json.dumps({"type": "session_meta", "payload": {"cwd": str(repo)}}) + "\n"
                          + json.dumps({"type": "event_msg", "payload": {"type": "task_complete",
                                                                         "last_agent_message": message}}) + "\n")
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"]
               if entry["hook"] == "zone-guard.py" and entry["event"] == "Stop" and entry["args"] == ["stop"]]
    assert len(entries) == 1
    entry = entries[0]
    payload = {"hook_event_name": "Stop", "session_id": session_id, "cwd": str(repo),
               "transcript_path": str(transcript), "stop_hook_active": False}
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert json.loads(state.read_text())["compact_sent"] > 0


@pytest.mark.parametrize("tool,fields,decision", [
    ("collaborationspawn_agent", {"reasoning_effort": "high"}, "allow"),
    ("spawn_agent", {"reasoning_effort": "high"}, "allow"),
    ("collaborationspawn_agent", {"model": "claude-sonnet-4-6"}, "deny"),
])
def test_codex_mapped_spawn(tmp_path, tool, fields, decision):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    env["CLAUDE_CODE_SUBAGENT_MODEL"] = "claude-sonnet-4-6"
    given = {"agent_type": "port-coder-1", "task_name": "code_unit", "message": "encrypted", **fields}
    payload = {"hook_event_name": "PreToolUse", "session_id": "thread-123", "tool_name": tool,
               "tool_input": given, "cwd": str(repo)}
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"] if entry["hook"] == "agent-effort-guard.py"
               and entry["event"] == "PreToolUse" and re.fullmatch(entry["matcher"], tool)]
    assert len(entries) == 1
    entry = entries[0]
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    if decision == "deny":
        assert result.returncode == 2
        assert result.stdout == ""
        assert "claude-sonnet-4-6" in result.stderr
    else:
        assert (result.returncode, result.stderr) == (0, "")
        answer = json.loads(result.stdout)["hookSpecificOutput"]
        assert answer["permissionDecision"] == "allow"
        assert answer["updatedInput"] == {"agent_type": "port-coder-1", "task_name": "code_unit",
                                          "message": "encrypted"}
        log = Path(env["CODETEAM_HOME"]) / "scratchpad/usage/agent-effort-guard.log"
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        assert len(rows) == 1
        assert rows[0]["session"] == "thread-123"
        assert rows[0]["agent"] == "port-coder-1"
        assert rows[0]["set"] == {"effort": "high"}
        assert rows[0]["action"] == "dropped"


@pytest.mark.parametrize("reviewer,task,verdict,fallback", [
    ("change-reviewer", "counted__unit_one", "PASS", False),
    ("spec-guard-check", "join__unit_two__2", "CLEAR", False),
    ("change-reviewer", "counted__unit_one", "PASS", True),
])
def test_codex_mapped_review(tmp_path, reviewer, task, verdict, fallback):
    repo, env = team_env(tmp_path, "lane")
    work = tmp_path / "review-work"
    work.mkdir()
    subprocess.run(["git", "init", "-q", str(work)], check=True, capture_output=True, env=env)
    env["PYTHONPATH"] = str(ROOT / "lib")
    transcript = tmp_path / "agent.jsonl"
    records = [
        {"type": "session_meta", "payload": {"agent_path": f"/root/{task}"}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant", "phase": "final_answer",
                                               "content": [{"type": "output_text", "text": verdict}]}},
    ]
    transcript.write_text("".join(json.dumps(record) + "\n" for record in records))
    payload = {"hook_event_name": "SubagentStop", "agent_type": reviewer,
               "agent_transcript_path": str(transcript), "last_assistant_message": "" if fallback else verdict,
               "cwd": str(work)}
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"]
               if entry["hook"] == "review-record.py" and entry["event"] == "SubagentStop"]
    assert len(entries) == 1
    entry = entries[0]
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    reviews = json.loads((work / ".git/codeteam-test-guards.json").read_text())["reviews"]
    assert len(reviews) == 1
    assert reviews[0]["unit"] == ("unit_one" if reviewer == "change-reviewer" else "unit_two")
    assert reviews[0]["review"] == ("counted" if reviewer == "change-reviewer" else "join")
    assert reviews[0]["verdict"] == "PASS"

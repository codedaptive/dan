from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import statuscount

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def _write_jsonl(path, records, mtime):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(record) + '\n' for record in records))
    os.utime(path, (mtime, mtime))


def _assistant(message_id, content, usage=None, timestamp="2026-11-18T12:00:00Z"):
    message = {"id": message_id, "content": content}
    if usage is not None:
        message["usage"] = usage
    return {"type": "assistant", "timestamp": timestamp, "message": message}


def _fixture(tmp_path):
    home = tmp_path / "home"
    root = home / "devlop" / "team-demo"
    repo = home / "devlop" / "repo"
    projects = home / ".claude" / "projects"
    manifest = tmp_path / "demo.toml"
    manifest.write_text(f'product = "demo"\nrepo = "{repo}"\n[[assistants]]\nname = "Designer-Demo"\nrole = "designer"\n')
    encode = lambda path: str(path).replace("/", "-").replace(".", "-")
    (root / "workcrews" / "v2").mkdir(parents=True)
    folder = projects / encode(root / "workcrews" / "v2")
    repo_folder = projects / encode(repo)
    other = projects / (encode(home / "devlop" / "team-other") + "-v2")
    mtime = datetime(2026, 11, 18, 13, tzinfo=timezone.utc).timestamp()
    usage = {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 300, "cache_creation_input_tokens": 40}
    blocks = [
        {"type": "tool_use", "id": "launch-bg", "name": "Agent", "input": {"subagent_type": "request-lead"}},
        {"type": "tool_use", "id": "launch-fg", "name": "Task", "input": {"subagent_type": "request-lead"}},
        {"type": "tool_use", "id": "rework-old", "name": "SendMessage", "input": {"to": "old-lead", "message": "fix", "summary": "fix"}},
    ]
    records = [
        {"type": "agent-name", "agentName": "Coord-v2"},
        _assistant("m1", blocks, usage),
        _assistant("m1", [], {"input_tokens": 150, "output_tokens": 10, "cache_read_input_tokens": 300, "cache_creation_input_tokens": 40}),
        _assistant("m2", [], {"input_tokens": 30, "output_tokens": 5}),
        {"type": "user", "timestamp": "2026-11-18T12:01:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "launch-bg", "content": "Async agent launched"}]}, "toolUseResult": {"status": "async_launched", "agentId": "new-lead"}},
        {"type": "user", "timestamp": "2026-11-18T12:02:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "launch-fg", "content": "done"}]}},
        {"type": "user", "uuid": "notify-1", "timestamp": "2026-11-18T12:03:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>\n<task-id>new-lead</task-id>\n<status>completed</status>\n</task-notification>"}},
    ]
    _write_jsonl(folder / "current-session.jsonl", records, mtime)
    _write_jsonl(folder / "older-session.jsonl", [_assistant("old", [], {"input_tokens": 9999}, "2026-11-17T12:00:00Z")], mtime)
    old_sub = folder / "older-session" / "subagents"
    _write_jsonl(old_sub / "agent-old-lead.jsonl", [], mtime)
    (old_sub / "agent-old-lead.meta.json").write_text('{"agentType":"request-lead"}')
    sub = folder / "current-session" / "subagents"
    _write_jsonl(sub / "agent-new-lead.jsonl", [_assistant("s1", [], {"input_tokens": 700, "output_tokens": 8, "cache_read_input_tokens": 9, "cache_creation_input_tokens": 10})], mtime)
    (sub / "agent-new-lead.meta.json").write_text('{"agentType":"request-lead"}')
    _write_jsonl(sub / "agent-coder.jsonl", [_assistant("s2", [], {"input_tokens": 400, "output_tokens": 3})], mtime)
    (sub / "agent-coder.meta.json").write_text('{"agentType":"port-coder-1"}')
    _write_jsonl(repo_folder / "orc-session.jsonl", [{"type": "agent-name", "agentName": "Orc-Demo"}, _assistant("orc", [], {"input_tokens": 11})], mtime)
    _write_jsonl(other / "other-session.jsonl", [_assistant("other", [], {"input_tokens": 8888})], mtime)
    db = root / "team" / "v2" / "messages.db"
    db.parent.mkdir(parents=True)
    with sqlite3.connect(db) as connection:
        connection.execute('CREATE TABLE messages (id TEXT, ts TEXT, channel TEXT, sender TEXT, kind TEXT, recipient TEXT, target TEXT, body TEXT, ride INTEGER)')
        connection.executemany('INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', [
            ("1", "2026-11-18T12:00:00+00:00", "general", "Orc-Demo", "NOTE", "Designer-Demo", "Designer-Demo", "a", 0),
            ("2", "2026-11-18T12:01:00+00:00", "general", "Designer-Demo", "NOTE", "orc", "orc", "b", 0),
            ("3", "2026-11-18T12:02:00+00:00", "general", "Orc-Demo", "RUNTIME", "Designer-Demo", "Designer-Demo", "c", 0),
            ("4", "2026-11-18T12:03:00+00:00", "general", "Orc-Demo", "NOTE", "Designer-Demo,Coord-v2", "v2", "d", 0),
        ])
    general = root / "team" / "general.log"
    line = '2026-11-18 12:00 | Orc-Demo | NOTE Designer-Demo | a\n'
    general.write_text(line + '2026-11-18 12:01 | Designer-Demo | NOTE orc | b\n')
    channel = root / "design" / "Designer-Demo" / "ledger" / "channel.log"
    channel.parent.mkdir(parents=True)
    channel.write_text(line + '2026-11-18 12:02 | Designer-Demo | NOTE orc | c\n')
    return ["--team", "demo", "--from", "2026-11-18T00:00:00Z", "--to", "2026-11-19T00:00:00Z", "--home", str(home), "--projects", str(projects), "--team-root", str(root), "--manifest", str(manifest)]


def _snapshot(root):
    return {str(path.relative_to(root)): (path.read_bytes(), path.stat().st_mtime_ns)
            for path in root.rglob('*') if path.is_file()}


def _rows(text):
    return [[cell.strip() for cell in line.strip().strip('|').split('|')]
            for line in text.splitlines() if '|' in line]


def test_integration_statuscount_end_to_end_and_isolated_cli_are_read_only(tmp_path, capsys):
    args = _fixture(tmp_path)
    before = _snapshot(tmp_path)
    assert statuscount.main(args) == 0
    output = capsys.readouterr().out
    rows = _rows(output)
    assert any("Coord-v2" in ' '.join(row) and row[-3:] == ["2", "2", "1"] for row in rows)
    assert any("Coord-v2" in ' '.join(row) and row[-5:] == ["180", "25", "300", "40", "2"] for row in rows)
    assert any("Orc-Demo" in ' '.join(row) and row[-5:] == ["11", "0", "0", "0", "1"] for row in rows)
    assert any("request-lead" in ' '.join(row) and row[-5:] == ["1", "700", "8", "9", "10"] for row in rows)
    assert any("port-coder-1" in ' '.join(row) and row[-5:] == ["1", "400", "3", "0", "0"] for row in rows)
    assert any(row[-2:] == ["1", "1"] and "designer" in ' '.join(row).lower() for row in rows)
    assert any(row[-2:] == ["1", "2"] and "designer" in ' '.join(row).lower() for row in rows)
    assert "9,999" not in output and "8,888" not in output
    script = Path(__file__).resolve().parents[2] / "tools" / "statuscount.py"
    process = subprocess.run(["python3", "-I", str(script), *args], capture_output=True, text=True, check=False)
    assert process.returncode == 0, process.stderr
    assert process.stdout == output
    assert _snapshot(tmp_path) == before


def test_integration_statuscount_relative_team_root_reads_store(tmp_path, monkeypatch, capsys):
    args = _fixture(tmp_path)
    assert statuscount.main(args) == 0
    absolute_rows = _rows(capsys.readouterr().out)
    assert ["Orc -> Designer", "1", "1"] in absolute_rows
    assert ["Designer -> Orc", "1", "2"] in absolute_rows
    monkeypatch.chdir(tmp_path)
    args[args.index("--team-root") + 1] = str(Path("home") / "devlop" / "team-demo")
    assert statuscount.main(args) == 0
    relative_rows = _rows(capsys.readouterr().out)
    assert ["Orc -> Designer", "1", "1"] in relative_rows
    assert ["Designer -> Orc", "1", "2"] in relative_rows

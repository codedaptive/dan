from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from status_counts.team_counts import team_counts

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_integration_team_counts_collects_store_logs_session_and_subagent(tmp_path):
    home = tmp_path / "home"
    root = home / "devlop" / "team-demo"
    projects = home / ".claude" / "projects"
    repo = home / "devlop" / "repo"
    manifest = tmp_path / "demo.toml"
    manifest.write_text(f'product = "demo"\nrepo = "{repo}"\n[[assistants]]\nname = "Designer-Demo"\nrole = "designer"\n')
    (root / "workcrews" / "v2").mkdir(parents=True)
    folder = projects / str(root / "workcrews" / "v2").replace("/", "-").replace(".", "-")
    sub = folder / "session-one" / "subagents"
    sub.mkdir(parents=True)
    transcript = folder / "session-one.jsonl"
    records = [{"type": "agent-name", "agentName": "Coord-v2"},
               {"type": "assistant", "timestamp": "2026-11-18T12:00:00Z", "message": {"id": "m1", "usage": {"input_tokens": 12}, "content": []}}]
    transcript.write_text(''.join(json.dumps(record) + '\n' for record in records))
    agent = sub / "agent-l1.jsonl"
    agent.write_text(json.dumps({"type": "assistant", "timestamp": "2026-11-18T12:00:00Z", "message": {"id": "a1", "usage": {"output_tokens": 7}}}) + '\n')
    (sub / "agent-l1.meta.json").write_text('{"agentType":"request-lead"}')
    start = datetime(2026, 11, 18, tzinfo=timezone.utc)
    end = datetime(2026, 11, 19, tzinfo=timezone.utc)
    for path in (transcript, agent):
        os.utime(path, (start.timestamp() + 100,) * 2)
    db = root / "team" / "v2" / "messages.db"
    db.parent.mkdir(parents=True)
    with sqlite3.connect(db) as connection:
        connection.execute('CREATE TABLE messages (id TEXT, ts TEXT, channel TEXT, sender TEXT, kind TEXT, recipient TEXT, target TEXT, body TEXT)')
        connection.execute('INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?)', ("1", "2026-11-18T12:00:00Z", "general", "Orc-Demo", "NOTE", "Designer-Demo", "Designer-Demo", "hi"))
    (root / "team" / "general.log").write_text('2026-11-18 12:00 | Designer-Demo | NOTE orc | reply\n')
    counts = team_counts("demo", root, manifest, projects, start, end, timezone.utc, home)
    assert counts["messages"]["store"] == {"orc_to_designer": 1, "designer_to_orc": 0}
    assert counts["messages"]["logs"] == {"orc_to_designer": 0, "designer_to_orc": 1}
    assert len(counts["sessions"]) == 1
    session = counts["sessions"][0]
    assert "Coord-v2" in session["label"] and "session-" in session["label"]
    assert session["tokens"] == {"input": 12, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 1}
    assert session["subagents"]["request-lead"] == {"count": 1, "tokens": {"input": 0, "output": 7, "cache_read": 0, "cache_write": 0, "calls": 1}}


@pytest.mark.parametrize("parent_offset", [100, -100], ids=["silent-parent", "old-parent"])
def test_integration_team_counts_keeps_parent_with_active_lead(tmp_path, parent_offset):
    home = tmp_path / "home"
    root = home / "devlop" / "team-demo"
    projects = home / ".claude" / "projects"
    manifest = tmp_path / "demo.toml"
    manifest.write_text(f'product = "demo"\nrepo = "{home / "devlop" / "repo"}"\n[[assistants]]\nname = "Designer-Demo"\nrole = "designer"\n')
    (root / "workcrews" / "v2").mkdir(parents=True)
    folder = projects / str(root / "workcrews" / "v2").replace("/", "-").replace(".", "-")
    sub = folder / "session-one" / "subagents"
    sub.mkdir(parents=True)
    main = folder / "session-one.jsonl"
    main.write_text(json.dumps({"type": "assistant", "timestamp": "2026-11-17T12:00:00Z", "message": {"id": "old", "usage": {"input_tokens": 999}}}) + '\n')
    agent = sub / "agent-lead.jsonl"
    agent.write_text(json.dumps({"type": "assistant", "timestamp": "2026-11-18T12:00:00Z", "message": {"id": "lead", "usage": {"input_tokens": 123, "output_tokens": 45, "cache_read_input_tokens": 67, "cache_creation_input_tokens": 89}}}) + '\n')
    (sub / "agent-lead.meta.json").write_text('{"agentType":"request-lead"}')
    start = datetime(2026, 11, 18, tzinfo=timezone.utc)
    end = datetime(2026, 11, 19, tzinfo=timezone.utc)
    os.utime(main, (start.timestamp() + parent_offset,) * 2)
    os.utime(agent, (start.timestamp() + 100,) * 2)
    counts = team_counts("demo", root, manifest, projects, start, end, timezone.utc, home)
    assert len(counts["sessions"]) == 1
    session = counts["sessions"][0]
    assert session["tokens"] == {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 0}
    assert session["subagents"]["request-lead"] == {"count": 1, "tokens": {"input": 123, "output": 45, "cache_read": 67, "cache_write": 89, "calls": 1}}


def test_integration_team_counts_assistant_home_outside_team(tmp_path):
    home = tmp_path / "home"
    root = home / "devlop" / "team-demo"
    assistant_home = home / "devlop" / "demo-backporter"
    projects = home / ".claude" / "projects"
    manifest = tmp_path / "demo.toml"
    manifest.write_text(f'product = "demo"\nrepo = "{home / "devlop" / "repo"}"\n[[assistants]]\n'
                        f'name = "Backporter"\nrole = "backporter"\nhome = "{assistant_home}"\n')
    folder = projects / str(assistant_home).replace("/", "-").replace(".", "-")
    folder.mkdir(parents=True)
    transcript = folder / "session-one.jsonl"
    records = [{"type": "agent-name", "agentName": "Backporter"},
               {"type": "assistant", "timestamp": "2026-11-18T12:00:00Z",
                "message": {"id": "m1", "usage": {"input_tokens": 5, "output_tokens": 9}, "content": []}}]
    transcript.write_text(''.join(json.dumps(record) + '\n' for record in records))
    start = datetime(2026, 11, 18, tzinfo=timezone.utc)
    end = datetime(2026, 11, 19, tzinfo=timezone.utc)
    os.utime(transcript, (start.timestamp() + 100,) * 2)
    counts = team_counts("demo", root, manifest, projects, start, end, timezone.utc, home)
    assert len(counts["sessions"]) == 1
    session = counts["sessions"][0]
    assert session["label"].startswith("Backporter")
    assert session["tokens"] == {"input": 5, "output": 9, "cache_read": 0, "cache_write": 0, "calls": 1}


@pytest.mark.parametrize("external", [False, True], ids=["tiered", "external"])
def test_integration_team_counts_designer_channel(tmp_path, external):
    home = tmp_path / "home"
    root = home / "devlop" / "team-demo"
    manifest = tmp_path / "demo.toml"
    manifest.write_text(f'product = "demo"\nrepo = "{home / "devlop" / "repo"}"\n[[assistants]]\n'
                        f'name = "Designer-Demo"\nrole = "designer"\ntier = "design"\n'
                        + ('external = true\n' if external else ''))
    tiered = root / "design" / "Designer-Demo" / "ledger" / "channel.log"
    team_log = root / "team" / "Designer-Demo.log"
    channel, other = (team_log, tiered) if external else (tiered, team_log)
    channel.parent.mkdir(parents=True)
    channel.write_text('2026-11-18 12:00 | Orc-Demo | NOTE Designer-Demo | '
                       + ('external\n' if external else 'tiered\n'))
    other.parent.mkdir(parents=True)
    other.write_text(('2026-11-18 12:01 | Designer-Demo | NOTE orc | wrong channel\n' if external else
                      '2026-11-18 12:01 | Orc-Demo | NOTE Designer-Demo | wrong channel\n'))
    start = datetime(2026, 11, 18, tzinfo=timezone.utc)
    end = datetime(2026, 11, 19, tzinfo=timezone.utc)
    counts = team_counts("demo", root, manifest, home / ".claude" / "projects", start, end, timezone.utc, home)
    assert counts["messages"]["logs"] == {"orc_to_designer": 1, "designer_to_orc": 0}


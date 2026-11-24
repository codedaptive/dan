import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from status_counts.team_transcripts import team_transcripts

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_integration_team_transcripts_scopes_folders_and_applies_mtime_and_meta(tmp_path):
    home = tmp_path / "home"
    projects = home / ".claude" / "projects"
    repo = home / "devlop" / "repo.name"
    encode = lambda path: str(path).replace("/", "-").replace(".", "-")
    (home / "devlop" / "team-demo" / "workcrews").mkdir(parents=True)
    folder = projects / encode(home / "devlop" / "team-demo" / "workcrews" / "v2")
    other = projects / (encode(home / "devlop" / "team-other") + "-v2")
    repo_folder = projects / encode(repo)
    for directory in (folder, other, repo_folder):
        directory.mkdir(parents=True)
    for path in (folder / "current.jsonl", folder / "old.jsonl", other / "other.jsonl", repo_folder / "repo.jsonl"):
        path.write_text('{}\n')
        os.utime(path, (100 if path.name == "old.jsonl" else 200,) * 2)
    sub = folder / "current" / "subagents"
    sub.mkdir(parents=True)
    for name in ("lead", "unknown", "stale"):
        path = sub / f"agent-{name}.jsonl"
        path.write_text('{}\n')
        os.utime(path, (100 if name == "stale" else 200,) * 2)
    (sub / "agent-lead.meta.json").write_text(json.dumps({"agentType": "request-lead"}))
    result = team_transcripts(projects, "demo", str(repo), 150, home=home)
    assert {entry["session_id"] for entry in result} == {"current", "repo"}
    current = next(entry for entry in result if entry["session_id"] == "current")
    assert Path(current["path"]) == folder / "current.jsonl"
    assert Path(current["folder"]) == folder
    assert {(agent["agent_id"], agent["agent_type"]) for agent in current["subagents"]} == {
        ("lead", "request-lead"), ("unknown", "?")}


def test_integration_team_transcripts_excludes_longer_sibling_team_name(tmp_path):
    home = tmp_path / "home"
    projects = home / ".claude" / "projects"
    team = home / "devlop" / "team-demo"
    sibling = home / "devlop" / "team-demo-extra"
    repo = home / "devlop" / "repo"
    for path in (team / "workcrews" / "v2", team / "design", sibling / "workcrews" / "v2"):
        path.mkdir(parents=True)
    encode = lambda path: str(path).replace("/", "-").replace(".", "-")
    for path, session in ((team / "workcrews" / "v2", "own"),
                          (team / "design", "design"),
                          (sibling / "workcrews" / "v2", "sibling"),
                          (repo, "repo")):
        folder = projects / encode(path)
        folder.mkdir(parents=True)
        transcript = folder / f"{session}.jsonl"
        transcript.write_text('{}\n')
        os.utime(transcript, (200, 200))
    result = team_transcripts(projects, "demo", str(repo), 150, home=home)
    assert {entry["session_id"] for entry in result} == {"own", "design", "repo"}


def test_integration_team_transcripts_excludes_sibling_seat_but_keeps_outside_seat(tmp_path):
    home = tmp_path / "home"
    projects = home / ".claude" / "projects"
    team = home / "devlop" / "team-demo"
    sibling = home / "devlop" / "team-demo-extra"
    repo = home / "devlop" / "repo"
    sibling_seat = sibling / "backporter"
    outside_seat = home / "devlop" / "demo-backporter"
    (team / "workcrews" / "v2").mkdir(parents=True)
    sibling.mkdir(parents=True)
    for path, session in ((team / "workcrews" / "v2", "own"), (repo, "repo"),
                          (sibling_seat, "sibling-seat"), (outside_seat, "outside-seat")):
        folder = projects / str(path).replace("/", "-").replace(".", "-")
        folder.mkdir(parents=True)
        transcript = folder / f"{session}.jsonl"
        transcript.write_text('{}\n')
        os.utime(transcript, (200, 200))
    result = team_transcripts(projects, "demo", str(repo), 150, home=home,
                              homes=(sibling_seat, outside_seat))
    assert {entry["session_id"] for entry in result} == {"own", "repo", "outside-seat"}


def test_integration_team_transcripts_keeps_own_folder_whose_directory_is_gone(tmp_path):
    home = tmp_path / "home"
    projects = home / ".claude" / "projects"
    team = home / "devlop" / "team-demo"
    sibling = home / "devlop" / "team-demo-extra"
    (team / "workcrews").mkdir(parents=True)
    sibling.mkdir(parents=True)
    encode = lambda path: str(path).replace("/", "-").replace(".", "-")
    for path, session in ((team / "scratch-gone" / "x", "stale-own"),
                          (sibling / "workcrews" / "v2", "sibling")):
        folder = projects / encode(path)
        folder.mkdir(parents=True)
        transcript = folder / f"{session}.jsonl"
        transcript.write_text('{}\n')
        os.utime(transcript, (200, 200))
    result = team_transcripts(projects, "demo", str(home / "devlop" / "repo"), 150, home=home)
    assert {entry["session_id"] for entry in result} == {"stale-own"}

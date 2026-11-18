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
    folder = projects / (encode(home / "devlop" / "team-demo") + "-v2")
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

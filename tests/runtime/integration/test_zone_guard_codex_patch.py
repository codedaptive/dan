# codechi:test zit
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

from test_zone_guard_team_env import team_env


ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("tool,target,refused", [
    pytest.param("apply_patch", "crates/other/file", True, id="patch-outside"),
    pytest.param("apply_patch", "crates/cli/file", False, id="patch-inside"),
    pytest.param("Bash", "crates/other/file", True, id="bash-outside"),
    pytest.param("Bash", "crates/cli/file", False, id="bash-inside"),
])
def test_codex_mapped_zone_guard(tmp_path, tool, target, refused):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"]
               if entry["event"] == "PreToolUse" and entry["hook"] == "zone-guard.py"
               and (entry["matcher"] is None or re.fullmatch(entry["matcher"], tool))]
    assert len(entries) == 1
    command = (f"*** Begin Patch\n*** Add File: {target}\n+content\n*** End Patch"
               if tool == "apply_patch" else f"echo content > {target}")
    payload = {"hook_event_name": "PreToolUse", "tool_name": tool,
               "tool_input": {"command": command}, "cwd": str(repo)}
    entry = entries[0]
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    if refused:
        assert result.returncode == 2
        assert target in result.stderr
    else:
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.parametrize("target,denied", [("harness", True), ("outside", False)])
def test_codex_mapped_harness_guard(tmp_path, target, denied):
    repo, env = team_env(tmp_path, "lane")
    env["PYTHONPATH"] = str(ROOT / "lib")
    harness = Path(env["CODETEAM_HOME"])
    harness.mkdir(parents=True)
    path = (harness if target == "harness" else tmp_path / "outside") / "file"
    payload = {"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "cwd": str(repo),
               "tool_input": {"command": f"*** Begin Patch\n*** Add File: {path}\n+content\n*** End Patch"}}
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"] if entry["hook"] == "harness-guard.py"
               and entry["event"] == "PreToolUse" and re.fullmatch(entry["matcher"], "apply_patch")]
    assert len(entries) == 1
    entry = entries[0]
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stderr) == (0, "")
    if denied:
        answer = json.loads(result.stdout)["hookSpecificOutput"]
        assert answer["permissionDecision"] == "deny"
        assert str(path) in answer["permissionDecisionReason"]
    else:
        assert result.stdout == ""


@pytest.mark.parametrize("headers,expected", [
    (["*** Add File: first.txt", "*** Delete File: second.txt"], ["first.txt", "second.txt"]),
    (["*** Update File: first.txt", "*** Move to: second.txt"], ["first.txt", "second.txt"]),
])
def test_codex_mapped_provenance(tmp_path, headers, expected):
    _, env = team_env(tmp_path, "lane")
    repo = tmp_path / "patch-repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True, env=env)
    env["PYTHONPATH"] = str(ROOT / "lib")
    payload = {"hook_event_name": "PostToolUse", "tool_name": "apply_patch", "cwd": str(repo),
               "tool_input": {"command": "\n".join(["*** Begin Patch", *headers, "*** End Patch"])}}
    mapping = json.loads((ROOT / "share/claude-hooks/codex-map.json").read_text())
    entries = [entry for entry in mapping["entries"] if entry["hook"] == "provenance.py"
               and entry["event"] == "PostToolUse" and re.fullmatch(entry["matcher"], "apply_patch")]
    assert len(entries) == 1
    entry = entries[0]
    result = subprocess.run([sys.executable, str(ROOT / mapping["entry"]), entry["hook"], *entry["args"]],
                            input=json.dumps(payload), text=True, capture_output=True, cwd=repo, env=env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    rows = (repo / ".git/codeteam-provenance.jsonl").read_text().splitlines()
    assert [json.loads(row)["f"] for row in rows] == expected

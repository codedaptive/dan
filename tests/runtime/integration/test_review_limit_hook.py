import json
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/review-limit.py"
PYTHON = "/opt/homebrew/bin/python3"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    return root.resolve()


def invoke(cwd, event="PreToolUse", prompt="Unit: u", response=None, tool="Agent", agent="change-reviewer"):
    payload = {"hook_event_name": event, "tool_name": tool, "tool_input": {"subagent_type": agent, "prompt": prompt}, "cwd": str(cwd)}
    if event == "PostToolUse":
        payload["tool_response"] = response
    result = subprocess.run([PYTHON, str(HOOK)], input=json.dumps(payload), text=True, capture_output=True, cwd=cwd)
    assert result.returncode == 0, result.stderr
    return result.stdout


def guard(repo):
    return repo / ".git/codeteam-test-guards.json"


def denied(output, unit, repo):
    assert json.loads(output) == {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": f"third FAIL on {unit}: return the findings to the coordinator; `zone-tool grant {repo} review {unit} --reason <why>` allows one more"}}


def closed_notice(output, unit):
    notice = json.loads(output)["hookSpecificOutput"]
    assert notice["hookEventName"] == "PostToolUse"
    assert unit in notice["additionalContext"]
    assert "closed to further review" in notice["additionalContext"]
    assert "to the coordinator" in notice["additionalContext"]


def test_missing_unit_is_denied_with_required_line(repo):
    decision = json.loads(invoke(repo, prompt="Please review"))["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse"
    assert decision["permissionDecision"] == "deny"
    assert "Unit: <name>" in decision["permissionDecisionReason"]


@pytest.mark.parametrize("tool,agent", [("Bash", "change-reviewer"), ("Agent", "other"), ("Task", "other")])
@pytest.mark.parametrize("event", ["PreToolUse", "PostToolUse"])
def test_unrelated_calls_are_ignored(repo, tool, agent, event):
    assert invoke(repo, event, prompt="no unit", response="FAIL", tool=tool, agent=agent) == ""
    assert not guard(repo).exists()


@pytest.mark.parametrize("tool", ["Agent", "Task"])
def test_supported_tool_pre_allows_open_unit(repo, tool):
    assert invoke(repo, tool=tool) == ""


def test_not_a_git_repo_allows_named_unit(tmp_path):
    assert invoke(tmp_path) == ""


def test_no_verdict_does_not_create_or_change_guard(repo):
    assert invoke(repo, "PostToolUse", response="I could not decide") == ""
    assert not guard(repo).exists()
    guard(repo).write_bytes(b'{"grants":{"review u":1}}\n')
    assert invoke(repo, "PostToolUse", response={"content": "still deciding"}) == ""
    assert guard(repo).read_bytes() == b'{"grants":{"review u":1}}\n'


def test_pass_records_time_without_findings(repo):
    assert invoke(repo, "PostToolUse", response={"content": [{"type": "text", "text": "**Verdict: PASS**"}]}, tool="Task") == ""
    entry = json.loads(guard(repo).read_text())["reviews"][0]
    assert set(entry) == {"unit", "review", "verdict", "time"}
    assert entry["unit"] == "u"
    assert entry["review"] == "unit"
    assert entry["verdict"] == "PASS"
    assert datetime.fromisoformat(entry["time"])


def test_three_failures_grant_and_one_more_failure(repo):
    text = "FAIL\nReasons: code-wrong 1"
    assert invoke(repo, "PostToolUse", response=text) == ""
    assert invoke(repo, "PostToolUse", response=text) == ""
    closed_notice(invoke(repo, "PostToolUse", response=text), "u")
    denied(invoke(repo), "u", repo)
    assert invoke(repo, prompt="Unit: u\nReview: join") == ""
    assert invoke(repo, prompt="Unit: u\nReview: resume") == ""
    state = json.loads(guard(repo).read_text())
    assert len(state["reviews"]) == 3
    for entry in state["reviews"]:
        assert set(entry) == {"unit", "review", "verdict", "time", "findings"}
        assert entry["unit"] == "u"
        assert entry["review"] == "unit"
        assert entry["verdict"] == "FAIL"
        assert entry["findings"] == text
        assert datetime.fromisoformat(entry["time"])
    state["grants"] = {"review u": 1}
    guard(repo).write_text(json.dumps(state))
    assert invoke(repo) == ""
    closed_notice(invoke(repo, "PostToolUse", response=text), "u")
    denied(invoke(repo), "u", repo)


def test_join_and_resume_failures_record_but_never_close(repo):
    for kind in ["join", "join", "join", "resume", "resume", "resume"]:
        assert invoke(repo, "PostToolUse", prompt=f"Unit: u\nReview: {kind}", response="FAIL") == ""
    assert invoke(repo) == ""
    entries = json.loads(guard(repo).read_text())["reviews"]
    assert [(e["unit"], e["review"], e["verdict"], e["findings"]) for e in entries] == [("u", "join", "FAIL", "FAIL"), ("u", "join", "FAIL", "FAIL"), ("u", "join", "FAIL", "FAIL"), ("u", "resume", "FAIL", "FAIL"), ("u", "resume", "FAIL", "FAIL"), ("u", "resume", "FAIL", "FAIL")]


def test_post_preserves_other_guard_keys(repo):
    guard(repo).write_text(json.dumps({"whole": {"tests": 1}, "grants": {"review u": 2}, "log": [{"reason": "why"}]}))
    assert invoke(repo, "PostToolUse", response="FAIL") == ""
    state = json.loads(guard(repo).read_text())
    assert state["whole"] == {"tests": 1}
    assert state["grants"] == {"review u": 2}
    assert state["log"] == [{"reason": "why"}]
    assert state["reviews"][0]["findings"] == "FAIL"


def test_post_leaves_unparseable_guard_byte_identical(repo):
    guard(repo).write_bytes(b"{bad json\n")
    assert invoke(repo, "PostToolUse", response="FAIL") == ""
    assert guard(repo).read_bytes() == b"{bad json\n"

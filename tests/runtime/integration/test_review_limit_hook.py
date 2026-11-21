import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/review-limit.py"
PYTHON = "/opt/homebrew/bin/python3"
FAIL = "FAIL\nF1 a.py:3 bad\nReason: code-wrong"
SECURITY_FAIL = "FAIL\nF1 x.py:1 token leak\nReason: code-wrong  Kind: security  Severity: 2"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    return root.resolve()


def invoke(cwd, event="PreToolUse", prompt="Unit: u", response=None, tool="Agent", agent="change-reviewer", env=None):
    payload = {"hook_event_name": event, "tool_name": tool, "tool_input": {"subagent_type": agent, "prompt": prompt}, "cwd": str(cwd)}
    if event == "PostToolUse":
        payload["tool_response"] = response
    child_env = os.environ.copy()
    for key in ("CODETEAM_SWT", "CODETEAM_ZONE", "CODETEAM_OWNS", "CODETEAM_SESSION", "CODETEAM_HOME"):
        child_env.pop(key, None)
    child_env.update(env or {})
    result = subprocess.run([PYTHON, str(HOOK)], input=json.dumps(payload), text=True, capture_output=True, cwd=cwd, env=child_env)
    assert result.returncode == 0, result.stderr
    return result.stdout


def guard(repo):
    return repo / ".git/codeteam-test-guards.json"


def denied(output, unit, repo):
    assert json.loads(output) == {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": f"third FAIL on {unit}: return the findings to the coordinator; `zone-tool grant {repo} review {unit} --reason <why>` allows one more. A review after a join conflict or on a resumed request is not refused: add `Review: join` or `Review: resume` to the brief"}}


def closed_notice(output, unit, repo):
    assert json.loads(output) == {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": f"Unit {unit} is closed to further review: stop and return its findings to the coordinator. The coordinator can allow one more review with `zone-tool grant {repo} review {unit} --reason <why>`."}}


def three_fails(repo, prompt="Unit: u"):
    assert invoke(repo, "PostToolUse", prompt=prompt, response=FAIL) == ""
    assert invoke(repo, "PostToolUse", prompt=prompt, response=FAIL) == ""
    return invoke(repo, "PostToolUse", prompt=prompt, response=FAIL)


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
    assert not guard(repo).exists()


def test_not_a_git_repo_allows_named_unit(tmp_path):
    assert invoke(tmp_path) == ""


def test_no_verdict_does_not_create_or_change_guard(repo):
    assert invoke(repo, "PostToolUse", response="I could not decide") == ""
    assert not guard(repo).exists()
    guard(repo).write_bytes(b'{"grants":{"review u":1}}\n')
    assert invoke(repo, "PostToolUse", response={"content": "still deciding"}) == ""
    assert guard(repo).read_bytes() == b'{"grants":{"review u":1}}\n'


def test_pass_records_time_and_false_security_without_findings(repo):
    assert invoke(repo, "PostToolUse", response={"content": [{"type": "text", "text": "**Verdict: PASS**"}]}, tool="Task") == ""
    entry = json.loads(guard(repo).read_text())["reviews"][0]
    assert set(entry) == {"unit", "review", "verdict", "security", "time", "findings"}
    assert entry["findings"] == []
    assert entry["unit"] == "u"
    assert entry["review"] == "counted"
    assert entry["verdict"] == "PASS"
    assert entry["security"] is False
    assert datetime.fromisoformat(entry["time"])


def test_three_counted_fails_close_and_fourth_pre_is_denied(repo):
    closed_notice(three_fails(repo), "u", repo)
    denied(invoke(repo), "u", repo)
    entries = json.loads(guard(repo).read_text())["reviews"]
    assert len(entries) == 3
    for entry in entries:
        assert set(entry) == {"unit", "review", "verdict", "security", "time", "findings"}
        assert (entry["unit"], entry["review"], entry["verdict"], entry["security"], entry["findings"]) == ("u", "counted", "FAIL", False, [{"where": "a.py:3", "reason": "code-wrong", "kind": None, "text": "F1 a.py:3 bad"}])
        assert datetime.fromisoformat(entry["time"])


def test_grant_is_spent_on_pre_before_review_returns(repo):
    closed_notice(three_fails(repo), "u", repo)
    state = json.loads(guard(repo).read_text())
    state["grants"] = {"review u": 1}
    guard(repo).write_text(json.dumps(state))
    assert invoke(repo) == ""
    state = json.loads(guard(repo).read_text())
    assert state["spent"]["review u"] == 1
    assert len(state["log"]) == 1
    assert state["log"][0]["key"] == "review u"
    assert state["log"][0]["spent"] is True
    assert datetime.fromisoformat(state["log"][0]["time"])
    denied(invoke(repo), "u", repo)


def test_grant_that_cannot_be_spent_is_denied(repo):
    closed_notice(three_fails(repo), "u", repo)
    state = json.loads(guard(repo).read_text())
    state["grants"] = {"review u": 1}
    state["spent"] = ["not", "a", "map"]
    guard(repo).write_text(json.dumps(state))
    before = guard(repo).read_bytes()
    denied(invoke(repo), "u", repo)
    assert guard(repo).read_bytes() == before


def test_join_and_resume_at_limit_never_spend(repo):
    closed_notice(three_fails(repo), "u", repo)
    before = guard(repo).read_bytes()
    assert invoke(repo, prompt="Unit: u\nReview: join") == ""
    assert invoke(repo, prompt="Unit: u\nReview: resume") == ""
    assert guard(repo).read_bytes() == before


def test_security_only_fail_is_recorded_but_not_counted(repo):
    assert invoke(repo, "PostToolUse", response=FAIL) == ""
    assert invoke(repo, "PostToolUse", response=FAIL) == ""
    assert invoke(repo, "PostToolUse", response=SECURITY_FAIL, env={"CODETEAM_SESSION": "cli"}) == ""
    entry = json.loads(guard(repo).read_text())["reviews"][-1]
    assert entry["security"] is True
    assert entry["findings"] == [{"where": "x.py:1", "reason": "code-wrong", "kind": "security", "severity": 2, "owner": "cli", "text": "F1 x.py:1 token leak"}]
    assert entry["review"] == "counted"
    assert invoke(repo) == ""


def test_default_review_denial_explains_join_and_resume(repo):
    closed_notice(three_fails(repo), "u", repo)
    decision = json.loads(invoke(repo, prompt="Unit: u"))["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "Review: join" in decision["permissionDecisionReason"]
    assert "Review: resume" in decision["permissionDecisionReason"]
    assert invoke(repo, prompt="Unit: u\nReview: resume") == ""


def test_unit_whitespace_is_collapsed_across_post_and_pre(repo):
    closed_notice(three_fails(repo, "Unit: a  b"), "a b", repo)
    denied(invoke(repo, prompt="Unit: a b"), "a b", repo)
    assert [entry["unit"] for entry in json.loads(guard(repo).read_text())["reviews"]] == ["a b", "a b", "a b"]


def test_join_and_resume_failures_record_but_never_close(repo):
    for kind in ["join", "join", "join", "resume", "resume", "resume"]:
        assert invoke(repo, "PostToolUse", prompt=f"Unit: u\nReview: {kind}", response=FAIL) == ""
    assert invoke(repo) == ""
    entries = json.loads(guard(repo).read_text())["reviews"]
    assert [(e["unit"], e["review"], e["verdict"], e["security"]) for e in entries] == [("u", "join", "FAIL", False), ("u", "join", "FAIL", False), ("u", "join", "FAIL", False), ("u", "resume", "FAIL", False), ("u", "resume", "FAIL", False), ("u", "resume", "FAIL", False)]


def test_post_preserves_other_guard_keys(repo):
    guard(repo).write_text(json.dumps({"whole": {"tests": 1}, "checks": {"x": 2}, "spent": {"review u": 1}, "grants": {"review u": 2}, "log": [{"reason": "why"}]}))
    assert invoke(repo, "PostToolUse", response=FAIL) == ""
    state = json.loads(guard(repo).read_text())
    assert state["whole"] == {"tests": 1}
    assert state["checks"] == {"x": 2}
    assert state["spent"] == {"review u": 1}
    assert state["grants"] == {"review u": 2}
    assert state["log"] == [{"reason": "why"}]
    assert state["reviews"][0]["findings"] == [{"where": "a.py:3", "reason": "code-wrong", "kind": None, "text": "F1 a.py:3 bad"}]


def test_closed_notice_names_unit_exactly(repo):
    closed_notice(three_fails(repo, "Unit: unit-alpha-7"), "unit-alpha-7", repo)


def test_pass_after_spent_grant_does_not_reopen_unit(repo):
    closed_notice(three_fails(repo), "u", repo)
    state = json.loads(guard(repo).read_text())
    state["grants"] = {"review u": 1}
    guard(repo).write_text(json.dumps(state))
    assert invoke(repo) == ""
    assert invoke(repo, "PostToolUse", response="PASS") == ""
    denied(invoke(repo), "u", repo)


def test_later_join_brief_does_not_uncount_plain_reviews(repo):
    closed_notice(three_fails(repo), "u", repo)
    denied(invoke(repo), "u", repo)
    assert invoke(repo, prompt="Unit: u\nReview: join") == ""
    assert [entry["review"] for entry in json.loads(guard(repo).read_text())["reviews"]] == ["counted", "counted", "counted"]


@pytest.mark.parametrize("env", [{}, {"CODETEAM_SESSION": ""}])
def test_security_finding_owner_defaults_to_question_mark(repo, env):
    assert invoke(repo, "PostToolUse", response=SECURITY_FAIL, env=env) == ""
    assert json.loads(guard(repo).read_text())["reviews"][0]["findings"] == [{"where": "x.py:1", "reason": "code-wrong", "kind": "security", "severity": 2, "owner": "?", "text": "F1 x.py:1 token leak"}]


@pytest.fixture
def team_env(tmp_path):
    def make_env(lanes, zone, owns):
        team = tmp_path / "team"
        team.mkdir(exist_ok=True)
        (team / "team.json").write_text(json.dumps({"lanes": lanes}))
        return {
            "CODETEAM_SWT": str(tmp_path / "workcrews/tooling/exchange"),
            "CODETEAM_ZONE": zone,
            "CODETEAM_OWNS": owns,
            "CODETEAM_SESSION": "cli",
            "CODETEAM_HOME": str(tmp_path / "home"),
        }
    return make_env


def test_security_finding_owner_uses_lane_for_zone(repo, team_env):
    env = team_env({"tooling": {"path": "tools", "owns": []}, "cli": {"path": "."}}, "tools", "")
    assert invoke(repo, "PostToolUse", response=SECURITY_FAIL, env=env) == ""
    assert json.loads(guard(repo).read_text())["reviews"][0]["findings"][0]["owner"] == "tooling"


def test_security_finding_owner_disambiguates_lanes_by_owns(repo, team_env):
    env = team_env({"cli": {"path": ".", "owns": ["bin/codeteam"]}, "zone": {"path": ".", "owns": ["zone"]}}, ".", "zone")
    assert invoke(repo, "PostToolUse", response=SECURITY_FAIL, env=env) == ""
    assert json.loads(guard(repo).read_text())["reviews"][0]["findings"][0]["owner"] == "zone"


def test_security_finding_owner_splits_colon_separated_owns(repo, team_env):
    env = team_env({"cli": {"path": ".", "owns": ["bin/codeteam"]}, "zone": {"path": ".", "owns": ["zone", "docs"]}}, ".", "zone:docs")
    assert invoke(repo, "PostToolUse", response=SECURITY_FAIL, env=env) == ""
    assert json.loads(guard(repo).read_text())["reviews"][0]["findings"][0]["owner"] == "zone"


def test_security_finding_owner_falls_back_to_session_when_no_lane_matches(repo, team_env):
    env = team_env({"tooling": {"path": "tools"}, "cli": {"path": "."}}, "nowhere", "")
    assert invoke(repo, "PostToolUse", response=SECURITY_FAIL, env=env) == ""
    assert json.loads(guard(repo).read_text())["reviews"][0]["findings"][0]["owner"] == "cli"


def test_invalid_guard_remains_byte_identical_after_post_and_pre(repo):
    guard(repo).write_bytes(b"{bad json\n")
    assert invoke(repo, "PostToolUse", response=FAIL) == ""
    assert guard(repo).read_bytes() == b"{bad json\n"
    assert invoke(repo) == ""
    assert guard(repo).read_bytes() == b"{bad json\n"

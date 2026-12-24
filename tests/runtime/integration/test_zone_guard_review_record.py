# codechi:test zut
# The single review-record table covers both reviewers' verdict and finding formats.
from dan.paths.env_name import env_name
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "share/claude-hooks/review-record.py"


@pytest.fixture
def review_case(tmp_path):
    folder = tmp_path / "home/agent-review-record"
    git_dir = folder / ".git"
    git_dir.mkdir(parents=True)
    return folder, git_dir, {env_name('CODETEAM_SESSION'): "hooks", "HOME": str(folder.parent)}


@pytest.mark.parametrize(
    "reviewer, tool, response, damaged, verdict, expected, text_checks",
    [
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            False, "FAIL",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [("share/x.py:12 Secret is exposed.", None, [], [])],
            id="change-reviewer-fail",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            {"content": [{"type": "text", "text":
                "FINDINGS\n\nFinding 1. `share/x.py:12`, severity 1, `Reason: code-wrong`, Kind: security.\n"
                "The token is logged.\n\nChecks: interface ok"}]},
            False, "FAIL",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [(None, "The token is logged.", [], ["kind:", "severity", "reason:"])],
            id="spec-guard-findings",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "FINDINGS\n\nshare/x.py:12, severity 1, Kind: security\nReason: code-wrong\n"
            "The token is logged.\n\nChecks: interface ok",
            False, "FAIL",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [(None, "The token is logged.", [], ["kind:", "severity", "reason:"])],
            id="spec-guard-multiline",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "FINDINGS\n\nshare/a.py:1, severity 2\nReason: evidence-missing\nAssertion is weak.\n"
            "share/b.py:2, severity 1, Kind: security\nReason: code-wrong\nBreaks X.\n\nChecks: interface ok\n\n"
            "Radius: nothing reached.",
            False, "FAIL",
            [
                {"where": "share/a.py:1", "kind": None, "severity": 2,
                 "reason": "evidence-missing", "owner": "hooks", "wo": "agent-review-record"},
                {"where": "share/b.py:2", "kind": "security", "severity": 1,
                 "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"},
            ],
            [(None, "Assertion is weak.", ["Breaks X."], ["reason:"]),
             (None, "Breaks X.", ["Assertion is weak.", "Radius"], ["reason:"])],
            id="spec-guard-two-entries",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\n**share/a.py:1** Secret is exposed.\n**Reason:** code-wrong\n**Kind:** security\n**Severity:** 1\n"
            "share/b.py:2 `*args` is weak.\n`Reason:` evidence-missing",
            False, "FAIL",
            [
                {"where": "share/a.py:1", "kind": "security", "severity": 1,
                 "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"},
                {"where": "share/b.py:2", "kind": None, "severity": None,
                 "reason": "evidence-missing", "owner": "hooks", "wo": "agent-review-record"},
            ],
            [("**share/a.py:1** Secret is exposed.", None, [], []),
             ("share/b.py:2 `*args` is weak.", None, [], [])],
            id="marked-up-labels",
        ),
        pytest.param("change-reviewer", "Agent", "PASS\nReasons: none\nChecks: ok",
                     False, "PASS", [], [], id="change-reviewer-pass"),
        pytest.param("change-reviewer", "Agent", "PASS WITH FINDINGS\n\nshare/x.py:3 Nit.\nReason: comment-false",
                     False, "PASS", [], [], id="change-reviewer-pass-with-findings"),
        pytest.param("spec-guard-check", "Task", "CLEAR\n\nChecks: interface ok",
                     False, "PASS", [], [], id="spec-guard-clear"),
        pytest.param(
            "change-reviewer", "Agent",
            "PASS WITH FINDINGS\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 2",
            False, "PASS",
            [{"where": "share/x.py:12", "kind": "security", "severity": 2,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [("share/x.py:12 Secret is exposed.", None, [], [])], id="change-reviewer-pass-security",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "CLEAR\n\nshare/x.py:12, severity 1, Kind: security\nReason: code-wrong\n"
            "The token is logged.\n\nChecks: interface ok",
            False, "PASS",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [(None, "The token is logged.", [], [])], id="spec-guard-clear-security",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "PASS WITH FINDINGS\n\nshare/a.py:1 Nit.\nReason: comment-false\n"
            "share/b.py:2 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            False, "PASS",
            [{"where": "share/b.py:2", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [("share/b.py:2 Secret is exposed.", None, [], [])], id="change-reviewer-pass-mixed",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "CLEAR\n\nshare/x.py:4, severity 3\nReason: comment-false\nWording.\n\nChecks: interface ok",
            False, "PASS", [], [], id="spec-guard-clear-other",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            True, "FAIL", [], [], id="damaged-guard",
        ),
    ],
)
def test_review_record(run_hook, review_case, monkeypatch, reviewer, tool, response, damaged, verdict, expected, text_checks):
    folder, git_dir, env = review_case
    guard = git_dir / "codeteam-test-guards.json"
    if damaged:
        guard.write_bytes(b"{not json")
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"subagent_type": reviewer, "prompt": "Unit: review-unit"},
        "tool_response": response,
        "cwd": str(folder),
    }
    result = run_hook(HOOK, input=json.dumps(payload), env=env)
    if damaged:
        assert result.files.read_bytes(guard) == b"{not json"
        assert result.returncode == 0
        output = json.loads(result.stdout)["hookSpecificOutput"]
        assert output["hookEventName"] == "PostToolUse"
        assert "review not recorded" in output["additionalContext"]
        return

    reviews = json.loads(result.files.read_text(guard))["reviews"]
    findings = [finding for row in reviews for finding in row["findings"]]
    assert [{key: finding[key] for key in ("where", "kind", "severity", "reason", "owner", "wo")}
            for finding in findings] == expected
    for finding, (exact, contains, excluded, excluded_lower) in zip(findings, text_checks, strict=True):
        text = finding["text"]
        if exact is not None:
            assert text == exact
        if contains is not None:
            assert contains in text
        for fragment in excluded:
            assert fragment not in text
        for fragment in excluded_lower:
            assert fragment not in text.lower()
    assert len(reviews) == 1
    assert reviews[0]["verdict"] == verdict
    # A row is security only when it has findings and all are security findings.
    assert reviews[0]["security"] is (bool(expected) and all(f["kind"] == "security" for f in expected))
    assert reviews[0]["unit"] == "review-unit"
    assert result.returncode == 0


@pytest.mark.parametrize("agent, agent_path, message, final, unit, kind, verdict, findings", [
    pytest.param("change-reviewer", "counted__unit_a", "PASS", "FAIL", "unit_a", "counted", "PASS", [],
                 id="codex-counted-message-preferred"),
    pytest.param("spec-guard-check", "join__codex_hooks__2", "", "CLEAR", "codex_hooks", "join", "PASS", [],
                 id="codex-join-final-answer"),
    pytest.param("change-reviewer", "resume__x", "", "FAIL\n\nshare/x.py:12 Secret is exposed.\n"
                 "Reason: code-wrong\nKind: security\nSeverity: 1", "x", "resume", "FAIL",
                 [{"where": "share/x.py:12", "kind": "security", "severity": 1, "reason": "code-wrong",
                   "owner": "hooks", "wo": "agent-review-record"}], id="codex-resume-final-findings"),
    pytest.param("change-reviewer", "join___x___3", "PASS", "FAIL", "_x_", "join", "PASS", [],
                 id="codex-edge-underscore-slug"),
    pytest.param("change-reviewer", "toy", "PASS", "FAIL", "", "counted", "PASS", [], id="codex-toy-name"),
    pytest.param("change-reviewer", "review__x", "PASS", "FAIL", "", "counted", "PASS", [],
                 id="codex-unknown-kind"),
    pytest.param("change-reviewer", "Counted__x", "PASS", "FAIL", "", "counted", "PASS", [],
                 id="codex-case-sensitive-kind"),
    pytest.param("default", "counted__unit_a", "FAIL", "FAIL", None, None, None, [], id="codex-default-agent"),
    pytest.param("toy_helper", "counted__unit_a", "FAIL", "FAIL", None, None, None, [], id="codex-toy-agent"),
])
def test_review_record_codex(run_hook, review_case, agent, agent_path, message, final, unit, kind, verdict, findings):
    folder, git_dir, env = review_case
    cwd = folder / "child"
    cwd.mkdir()
    transcript = folder / "child-rollout.jsonl"
    records = [
        {"type": "session_meta", "payload": {"agent_path": f"/root/{agent_path}", "cwd": str(folder)}},
        {"type": "turn_context", "payload": {"cwd": str(cwd)}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant", "phase": "final_answer",
                                               "content": [{"type": "output_text", "text": "PASS"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant", "phase": "final_answer",
                                               "content": [{"type": "output_text", "text": final}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "assistant", "phase": "commentary",
                                               "content": [{"type": "output_text", "text": "not a verdict"}]}},
    ]
    transcript.write_text("".join(json.dumps(row) + "\n" for row in records))
    payload = {"hook_event_name": "SubagentStop", "agent_type": agent, "cwd": str(cwd),
               "agent_transcript_path": str(transcript), "last_assistant_message": message,
               "stop_hook_active": False}
    result = run_hook(HOOK, input=json.dumps(payload), env=env)
    guard = git_dir / "codeteam-test-guards.json"
    assert result.returncode == 0
    if unit is None:
        assert not result.files.exists(guard)
        return
    assert result.files.exists(guard)
    reviews = json.loads(result.files.read_text(guard))["reviews"]
    assert len(reviews) == 1
    row = reviews[0]
    assert (row["unit"], row["review"], row["verdict"]) == (unit, kind, verdict)
    assert [{key: finding[key] for key in ("where", "kind", "severity", "reason", "owner", "wo")}
            for finding in row["findings"]] == findings


@pytest.mark.parametrize("active", [False, True], ids=["first-stop", "stop-hook-active"])
def test_review_record_codex_not_recorded(run_hook, review_case, active):
    folder, git_dir, env = review_case
    guard = git_dir / "codeteam-test-guards.json"
    guard.write_bytes(b"{not json")
    payload = {"hook_event_name": "SubagentStop", "agent_type": "change-reviewer", "cwd": str(folder),
               "last_assistant_message": "PASS", "stop_hook_active": active}
    result = run_hook(HOOK, input=json.dumps(payload), env=env)
    assert result.returncode == 0
    assert result.files.read_bytes(guard) == b"{not json"
    if active:
        assert result.stdout == ""
        return
    answer = json.loads(result.stdout)
    assert set(answer) == {"decision", "reason"}
    assert answer["decision"] == "block"
    assert answer["reason"].startswith("review not recorded: ")

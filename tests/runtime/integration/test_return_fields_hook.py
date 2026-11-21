import json
import subprocess
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/return-fields.py"


@pytest.fixture
def completed():
    return {
        "session_id": "session-1",
        "hook_event_name": "PostToolUse",
        "tool_name": "Agent",
        "tool_input": {
            "subagent_type": "preflight-checker",
            "description": "Check the plan",
            "prompt": "Review the plan",
        },
        "tool_response": {
            "status": "completed",
            "prompt": "Review the plan",
            "agentId": "agent-1",
            "agentType": "preflight-checker",
            "toolsUsed": [],
            "harnessNoteCount": 0,
            "harnessTailCount": 0,
            "harnessSectionHash": "",
            "content": [
                {"type": "text", "text": "<tools-used-before-summary>Read</tools-used-before-summary>"},
                {"type": "text", "text": "Plan checked."},
            ],
            "resolvedModel": "model",
            "totalDurationMs": 12,
            "totalTokens": 8,
            "totalToolUseCount": 0,
            "usage": {},
            "toolStats": {},
            "canContinueAgent": True,
        },
    }


def run_hook(raw):
    return subprocess.run(
        ["/opt/homebrew/bin/python3", str(HOOK)],
        input=raw, text=True, capture_output=True, check=False,
    )


def test_completed_missing_verdict_emits_exact_context(completed):
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: preflight-checker lacks GREEN, AMBER or RED"}}\n'
    )


def test_complete_return_prints_nothing(completed):
    completed["tool_response"]["content"][1]["text"] = "AMBER: plan checked."
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == ""


def test_async_launch_prints_nothing(completed):
    completed["tool_response"] = {
        "isAsync": True,
        "status": "async_launched",
        "agentId": "agent-1",
        "description": "Check the plan",
        "prompt": "Review the plan",
        "outputFile": "/tmp/agent-output",
        "canContinueAgent": True,
        "agentType": "preflight-checker",
        "content": [{"type": "text", "text": "Working on it."}],
    }
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == ""


def test_garbage_input_prints_nothing():
    result = run_hook("not json {")
    assert result.returncode == 0
    assert result.stdout == ""


def test_tools_used_spans_are_removed_before_first_line_verdict(completed):
    completed["tool_response"]["agentType"] = "spec-guard-check"
    completed["tool_response"]["content"] = [
        {"type": "text", "text": "<tools-used-before-summary>Not a verdict\nRead</tools-used-before-summary>"},
        {"type": "text", "text": "**CLEAR**\nNo findings."},
    ]
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == ""


def test_unknown_agent_prints_nothing(completed):
    completed["tool_response"]["agentType"] = "mechanical-coder-1"
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == ""


def test_plain_string_content_is_checked(completed):
    completed["tool_response"]["content"] = "Plan checked."
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: preflight-checker lacks GREEN, AMBER or RED"}}\n'
    )


def test_tools_used_span_is_removed_from_string_content(completed):
    completed["tool_response"]["agentType"] = "spec-guard-check"
    completed["tool_response"]["content"] = (
        "<tools-used-before-summary>Not a verdict\nRead</tools-used-before-summary>\n**CLEAR**\nNo findings."
    )
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == ""


def test_string_content_with_tools_used_span_and_no_verdict_names_the_field(completed):
    completed["tool_response"]["agentType"] = "spec-guard-check"
    completed["tool_response"]["content"] = (
        "<tools-used-before-summary>Read</tools-used-before-summary>\nReview done.\nCLEAR"
    )
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: spec-guard-check lacks CLEAR or FINDINGS on the first line"}}\n'
    )


def test_task_uses_input_agent_when_response_agent_missing(completed):
    completed["tool_name"] = "Task"
    del completed["tool_response"]["agentType"]
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: preflight-checker lacks GREEN, AMBER or RED"}}\n'
    )


def test_brief_drives_per_command_count(completed):
    completed["tool_response"]["agentType"] = "test-runner"
    completed["tool_response"]["content"] = (
        "make zone-test-one DIR=a: PASS\nmake zone-test-one DIR=a: PASSED\n"
        "3 passed, record `.test-record-ab12cd34.json`"
    )
    completed["tool_input"]["prompt"] = "make zone-test-one DIR=a\nmake zone-check DIR=b"
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: test-runner lacks a result for make zone-check DIR=b"}}\n'
    )


def test_runner_missing_counts_and_receipt_precede_per_command_fields(completed):
    completed["tool_response"]["agentType"] = "test-runner"
    completed["tool_response"]["content"] = "make zone-test-one DIR=a: PASS"
    completed["tool_input"]["prompt"] = "make zone-test-one DIR=a\nmake zone-check DIR=b"
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: test-runner lacks the counts; the receipt path; '
        'a result for make zone-check DIR=b"}}\n'
    )


def test_multiple_missing_fields_are_separated_with_semicolon(completed):
    completed["tool_response"]["agentType"] = "change-reviewer"
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == (
        '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": '
        '"return without its fields: change-reviewer lacks PASS or FAIL; a Reasons: line"}}\n'
    )


@pytest.mark.parametrize("change", ["other_tool", "missing_response", "non_dict_response", "missing_content"])
def test_irrelevant_or_incomplete_payload_prints_nothing(completed, change):
    if change == "other_tool":
        completed["tool_name"] = "Read"
    elif change == "missing_response":
        del completed["tool_response"]
    elif change == "non_dict_response":
        completed["tool_response"] = "completed"
    else:
        del completed["tool_response"]["content"]
    result = run_hook(json.dumps(completed))
    assert result.returncode == 0
    assert result.stdout == ""

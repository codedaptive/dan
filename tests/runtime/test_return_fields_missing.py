import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from return_fields_missing import return_fields_missing


@pytest.mark.parametrize("agent,text", [
    ("test-runner", "make zone-test-one DIR=tests: PASSED"),
    ("change-reviewer", "**PASS**\n- **Reasons:** none"),
    ("preflight-checker", "AMBER"),
    ("comment-integrity", "FIXED"),
    ("spec-guard-check", "**CLEAR** no findings"),
    ("request-lead", "DONE\nTip: `a1b2c3d`"),
])
def test_complete_return_has_no_missing_fields(agent, text):
    assert return_fields_missing(agent, text) == []


@pytest.mark.parametrize("agent,expected", [
    ("test-runner", ["a command", "PASS or FAIL"]),
    ("change-reviewer", ["PASS or FAIL", "a Reasons: line"]),
    ("preflight-checker", ["GREEN, AMBER or RED"]),
    ("comment-integrity", ["PASS, FIXED or FAIL"]),
    ("spec-guard-check", ["CLEAR or FINDINGS on the first line"]),
    ("request-lead", ["the commit, or why none", "a verdict"]),
])
def test_empty_return_names_each_missing_field(agent, expected):
    assert return_fields_missing(agent, "") == expected


@pytest.mark.parametrize("command", [
    "make", "zone-tool", "zone-test", "pytest", "run.sh", "cargo", "swift", "npm",
    "npx", "xcodebuild", "vitest", "go test", "bash script", "sh -c 'true'",
    "py_compile", "jj", "git",
])
def test_runner_recognizes_each_command(command):
    assert return_fields_missing("test-runner", f"{command}: PASS") == []


def test_runner_requires_command_as_a_word():
    assert return_fields_missing("test-runner", "remake: PASS") == ["a command"]


@pytest.mark.parametrize("result", ["PASS", "PASSED", "FAIL", "FAILED", "UNFINISHED", "BROKEN", "REFUSED"])
def test_runner_recognizes_result_words(result):
    assert return_fields_missing("test-runner", f"pytest: {result}") == []


def test_runner_requires_a_result():
    assert return_fields_missing("test-runner", "pytest completed") == ["PASS or FAIL"]


def test_runner_counts_results_for_distinct_brief_commands():
    brief = "Run `make zone-test-one DIR=one`\nand `make zone-check DIR=two`"
    assert return_fields_missing("test-runner", "make zone-test-one: PASS", brief) == [
        "a result per command (1 of 2)"
    ]


def test_runner_does_not_add_count_when_no_results():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    assert return_fields_missing("test-runner", "make ran", brief) == ["PASS or FAIL"]


def test_runner_accepts_one_result_per_distinct_command():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    assert return_fields_missing("test-runner", "make: PASS\nmake: FAIL", brief) == []


def test_runner_collapses_whitespace_to_deduplicate_brief_commands():
    brief = "make zone-test-one   DIR=one\nmake zone-test-one DIR=one"
    assert return_fields_missing("test-runner", "make: PASS", brief) == []


def test_change_reviewer_requires_verdict_and_reasons_independently():
    assert return_fields_missing("change-reviewer", "PASS") == ["a Reasons: line"]
    assert return_fields_missing("change-reviewer", "Reasons: none") == ["PASS or FAIL"]


def test_change_reviewer_reasons_must_start_line():
    assert return_fields_missing("change-reviewer", "PASS\nSee Reasons: none") == ["a Reasons: line"]


@pytest.mark.parametrize("agent,text,expected", [
    ("change-reviewer", "PASSED\nReasons: none", ["PASS or FAIL"]),
    ("preflight-checker", "GREENISH", ["GREEN, AMBER or RED"]),
    ("comment-integrity", "unFIXED", ["PASS, FIXED or FAIL"]),
    ("spec-guard-check", "CLEARLY", ["CLEAR or FINDINGS on the first line"]),
    ("request-lead", "no code\nDONEISH", ["a verdict"]),
])
def test_verdict_words_are_case_sensitive_whole_words(agent, text, expected):
    assert return_fields_missing(agent, text) == expected


@pytest.mark.parametrize("agent,text,expected", [
    ("change-reviewer", "pass\nReasons: none", ["PASS or FAIL"]),
    ("preflight-checker", "green", ["GREEN, AMBER or RED"]),
    ("comment-integrity", "fixed", ["PASS, FIXED or FAIL"]),
])
def test_lowercase_verdict_does_not_count(agent, text, expected):
    assert return_fields_missing(agent, text) == expected


def test_spec_guard_verdict_on_third_line_is_missing():
    assert return_fields_missing("spec-guard-check", "Review\nDetails\nCLEAR") == [
        "CLEAR or FINDINGS on the first line"
    ]


@pytest.mark.parametrize("text", ["\n\n**CLEAR**", " > # `FINDINGS` details"])
def test_spec_guard_accepts_decorated_first_nonblank_line(text):
    assert return_fields_missing("spec-guard-check", text) == []


@pytest.mark.parametrize("reason", [
    "no code was built", "no commit", "nothing to commit", "not committed", "no commits",
    "nothing was built", "stopped", "blocked",
])
def test_request_lead_accepts_reason_for_no_commit(reason):
    assert return_fields_missing("request-lead", f"DONE: {reason}") == []


def test_request_lead_red_is_reason_and_verdict():
    assert return_fields_missing("request-lead", "RED") == []


def test_request_lead_accepts_jj_change_id():
    assert return_fields_missing("request-lead", "PASS\nChange: klmnopqr") == []


@pytest.mark.parametrize("text", [
    "DONE\nTip: abcdefa", "DONE\nTip: 1234567", "DONE\nTip: a1b2c3", "DONE\na1b2c3d",
    "DONE\nTip: abcdefgh", "DONE\nTip: klmnopq",
])
def test_request_lead_rejects_invalid_or_unlabelled_id(text):
    assert return_fields_missing("request-lead", text) == ["the commit, or why none"]


def test_request_lead_requires_verdict_independently():
    assert return_fields_missing("request-lead", "Tip: `a1b2c3d`") == ["a verdict"]


def test_unknown_agent_is_ignored():
    assert return_fields_missing("mechanical-coder-1", "") == []

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from return_fields_missing import return_fields_missing


_EVIDENCE = "\n3 passed, record `.test-record-ab12cd34.json`"


@pytest.mark.parametrize("agent,text", [
    ("test-runner", "make zone-test-one DIR=tests: PASSED" + _EVIDENCE),
    ("change-reviewer", "**PASS**\n- **Reasons:** none"),
    ("preflight-checker", "AMBER"),
    ("comment-integrity", "FIXED"),
    ("spec-guard-check", "**CLEAR** no findings"),
    ("request-lead", "DONE\nTip: `a1b2c3d`"),
])
def test_complete_return_has_no_missing_fields(agent, text):
    assert return_fields_missing(agent, text) == []


@pytest.mark.parametrize("agent,expected", [
    ("test-runner", ["a command", "PASS or FAIL", "the counts", "the receipt path"]),
    ("change-reviewer", ["PASS or FAIL", "a Reasons: line"]),
    ("preflight-checker", ["GREEN, AMBER or RED"]),
    ("comment-integrity", ["PASS, FIXED or FAIL"]),
    ("spec-guard-check", ["CLEAR or FINDINGS on the first line"]),
    ("request-lead", ["a verdict", "the commit, or why none"]),
])
def test_empty_return_names_each_missing_field(agent, expected):
    assert return_fields_missing(agent, "") == expected


def test_runner_requires_counts_and_receipt_path():
    assert return_fields_missing("test-runner", "make zone-test-one DIR=a: PASS") == [
        "the counts", "the receipt path"
    ]


def test_runner_count_without_receipt_path():
    assert return_fields_missing("test-runner", "make zone-test-one DIR=a: PASS, 3 passed") == [
        "the receipt path"
    ]


def test_runner_ran_count_and_record_path():
    assert return_fields_missing(
        "test-runner", "make zone-test-one DIR=a: PASS, Ran 22, OK. Record: `.test-record-ab12cd34.json`"
    ) == []


def test_runner_slash_counts_and_receipt_word():
    assert return_fields_missing(
        "test-runner", "make zone-test-one DIR=a: PASS | 6 / 0 / 0 | receipt not printed"
    ) == []


def test_runner_counts_label_without_number_is_not_counts():
    assert return_fields_missing(
        "test-runner", "make zone-test-one DIR=a: FAIL. Counts and record path: not printed"
    ) == ["the counts"]


def test_runner_new_fields_precede_missing_command_results():
    brief = "make zone-test-one DIR=a\nmake zone-check DIR=b"
    assert return_fields_missing("test-runner", "make zone-test-one DIR=a: PASS", brief) == [
        "the counts", "the receipt path", "a result for make zone-check DIR=b"
    ]


@pytest.mark.parametrize("count", [
    "1 passed", "2 FAILED", "3 tests", "4 test", "5 ok", "6 errors", "7 error", "8 skipped",
    "9 ignored", "10 run", "11 ran", "12 selected", "13 deselected", "14 filtered", "15 succeeded",
    "16 executed", "17 cases", "18 case", "19 checks", "20 check", "Ran 21", "Executed 22",
    "23 of 24", "25 / 26 / 27", "passed: 28", "FAILED=29", "count 30", "counts: 31",
])
def test_runner_accepts_count_forms(count):
    assert return_fields_missing("test-runner", f"pytest: PASS, {count}, record") == []


@pytest.mark.parametrize("receipt", [
    ".test-record-ab12cd34.json", "RECORD", "records", "Receipt", "RECEIPTS",
])
def test_runner_accepts_receipt_forms(receipt):
    assert return_fields_missing("test-runner", f"pytest: PASS, 3 tests, {receipt}") == []


def test_runner_receipt_word_requires_a_word_boundary():
    assert return_fields_missing("test-runner", "pytest: PASS, 3 tests, unrecorded") == ["the receipt path"]


@pytest.mark.parametrize("command", [
    "zone-tool", "zone-test", "zone-test-one", "zone-check", "pytest", "run.sh",
    "npx", "xcodebuild", "vitest", "py_compile",
])
def test_runner_recognizes_unambiguous_command_words(command):
    assert return_fields_missing("test-runner", f"{command}: PASS" + _EVIDENCE) == []


@pytest.mark.parametrize("word", ["make", "git", "swift", "cargo", "npm", "jj", "bash", "sh", "go"])
def test_runner_bare_prose_word_is_not_a_command(word):
    assert return_fields_missing("test-runner", f"{word}: PASS" + _EVIDENCE) == ["a command"]


@pytest.mark.parametrize("command", [
    "make zone-test-one DIR=x", "git -C /x status", "`cargo test`", "bash tests/run.sh",
    "`swift test`", "npm --version", "jj log=/tmp/log", "sh -c 'true'", "go /tmp/test",
])
def test_runner_recognizes_prose_word_with_command_form(command):
    assert return_fields_missing("test-runner", f"{command}: PASS" + _EVIDENCE) == []


@pytest.mark.parametrize("text", ["Could not make it run: FAIL", "make sure tests/runtime is green: PASS"])
def test_runner_does_not_find_command_in_prose(text):
    assert return_fields_missing("test-runner", text + _EVIDENCE) == ["a command"]


def test_runner_requires_command_as_a_word():
    assert return_fields_missing("test-runner", "remake: PASS" + _EVIDENCE) == ["a command"]


@pytest.mark.parametrize("result", ["PASS", "PASSED", "FAIL", "FAILED", "UNFINISHED", "BROKEN", "REFUSED"])
def test_runner_recognizes_result_words(result):
    assert return_fields_missing("test-runner", f"pytest: {result}" + _EVIDENCE) == []


def test_runner_requires_a_result():
    assert return_fields_missing("test-runner", "pytest completed" + _EVIDENCE) == ["PASS or FAIL"]


def test_runner_counts_results_for_distinct_brief_commands():
    brief = "Run `make zone-test-one DIR=one`\nand `make zone-check DIR=two`"
    assert return_fields_missing("test-runner", "make zone-test-one DIR=one: PASS" + _EVIDENCE, brief) == [
        "a result for make zone-check DIR=two"
    ]


def test_runner_does_not_add_count_when_no_results():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    assert return_fields_missing("test-runner", "make zone-test-one DIR=one ran" + _EVIDENCE, brief) == ["PASS or FAIL"]


def test_runner_accepts_one_result_per_distinct_command():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    assert return_fields_missing(
        "test-runner", "make zone-test-one DIR=one: PASS\nmake zone-check DIR=two: FAIL" + _EVIDENCE, brief
    ) == []


def test_runner_collapses_whitespace_to_deduplicate_brief_commands():
    brief = "make zone-test-one   DIR=one\nmake zone-test-one DIR=one"
    assert return_fields_missing("test-runner", "make zone-test-one DIR=one: PASS" + _EVIDENCE, brief) == []


def test_runner_duplicate_receipts_do_not_cover_another_command():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    text = "make zone-test-one DIR=one: PASS\nmake zone-test-one DIR=one: PASSED"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == ["a result for make zone-check DIR=two"]


def test_runner_table_receipts_by_command_number():
    brief = "1. make zone-test-one DIR=a\n2. make zone-test-one DIR=a GROUP=integration"
    text = ("| # | Command | Result |\n|---|---|---|\n"
            "| 1 | `make zone-test-one DIR=a` | PASS |\n"
            "| 2 | same, `GROUP=integration` | PASS |")
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_table_receipts_by_differing_argument():
    brief = "make zone-test-one DIR=p CARGO_TEST_ARGS=x\nmake zone-test-one DIR=p CARGO_TEST_ARGS=y"
    text = "| `CARGO_TEST_ARGS=x` | PASS |\n| `CARGO_TEST_ARGS=y` | PASS |"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_receipts_with_extra_arguments():
    brief = "make zone-test-one DIR=.\nmake zone-test-one DIR=. CODETEAM_TEST_GROUP=integration"
    text = ("**1. `make zone-test-one DIR=. CLASS=dev`**\n- PASS\n"
            "**2. `make zone-test-one DIR=. CLASS=dev CODETEAM_TEST_GROUP=integration`**\n- PASS")
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_zone_check_clean_is_a_receipt():
    brief = "make zone-check DIR=c\nmake zone-test-one DIR=c"
    text = "**1. `make zone-check DIR=c`**\n- Result: clean.\n**2. `make zone-test-one DIR=c`**\n- PASS"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_command_number_prose_receipts():
    brief = "make zone-test-one DIR=a\nmake zone-test-one DIR=b"
    text = "Command 1: PASS\nCommand 2: FAIL, 1 failed"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_unkeyed_receipt_leaves_last_commands_missing():
    brief = "make zone-test-one DIR=a\nmake zone-test-one DIR=b\nmake zone-test-one DIR=c"
    assert return_fields_missing("test-runner", "| `x` | PASS |" + _EVIDENCE, brief) == [
        "a result for make zone-test-one DIR=b", "a result for make zone-test-one DIR=c"
    ]


def test_runner_out_of_range_ordinals_do_not_open_sections():
    brief = "make zone-test-one DIR=a\nmake zone-test-one DIR=b"
    assert return_fields_missing("test-runner", "7. make: PASS\n8. done PASS" + _EVIDENCE, brief) == [
        "a result for make zone-test-one DIR=a", "a result for make zone-test-one DIR=b"
    ]


def test_runner_result_count_is_not_an_ordinal():
    brief = "make zone-test-one DIR=a\nmake zone-test-one DIR=b"
    assert return_fields_missing("test-runner", "702 passed\nPASS" + _EVIDENCE, brief) == [
        "a result for make zone-test-one DIR=a", "a result for make zone-test-one DIR=b"
    ]


def test_runner_duplicate_numbered_receipts_count_once():
    brief = "make zone-test-one DIR=a\nmake zone-test-one DIR=b"
    assert return_fields_missing("test-runner", "1. PASS\n1. FAILED" + _EVIDENCE, brief) == [
        "a result for make zone-test-one DIR=b"
    ]


_DOT_BRIEF = "make zone-test-one DIR=.\nmake zone-test-one DIR=. CODETEAM_TEST_GROUP=integration"


def test_runner_dot_argument_keeps_its_dot_when_named():
    text = "**2. `make zone-test-one DIR=. CODETEAM_TEST_GROUP=integration`**\n- PASS"
    assert return_fields_missing("test-runner", text + _EVIDENCE, _DOT_BRIEF) == ["a result for make zone-test-one DIR=."]


def test_runner_dot_argument_receipt_keys_the_short_command():
    text = "**1. `make zone-test-one DIR=.`**\n- FAIL, 2 failed"
    assert return_fields_missing("test-runner", text + _EVIDENCE, _DOT_BRIEF) == [
        "a result for make zone-test-one DIR=. CODETEAM_TEST_GROUP=integration"
    ]


def test_runner_later_assignment_in_prose_keeps_span_keyed():
    brief = "make zone-test-one DIR=a\nmake zone-test-one DIR=b"
    text = "make zone-test-one DIR=a: PASS (see x=y)\nmake zone-test-one DIR=b: PASS"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_bare_make_receipts_name_no_owed_commands():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    assert return_fields_missing("test-runner", "make: PASS\nmake: PASS" + _EVIDENCE, brief) == [
        "a result for make zone-test-one DIR=one", "a result for make zone-check DIR=two"
    ]


def test_runner_receipts_in_markdown_sections():
    brief = "make zone-test-one DIR=one\nmake zone-check DIR=two"
    text = "**1. `make zone-test-one DIR=one`**\n- PASS, 3 passed\n**2. `make zone-check DIR=two`**\n- clean, PASS"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_longest_match_keeps_short_command_separate():
    brief = "make zone-test-one DIR=t\nmake zone-test-one DIR=t CODETEAM_TEST_GROUP=integration"
    text = "make zone-test-one DIR=t CODETEAM_TEST_GROUP=integration: PASS\nmake zone-test-one DIR=t: FAIL"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == []


def test_runner_longest_match_does_not_cover_short_command():
    brief = "make zone-test-one DIR=t\nmake zone-test-one DIR=t CODETEAM_TEST_GROUP=integration"
    text = "make zone-test-one DIR=t CODETEAM_TEST_GROUP=integration: PASS"
    assert return_fields_missing("test-runner", text + _EVIDENCE, brief) == ["a result for make zone-test-one DIR=t"]


@pytest.mark.parametrize("negation", ["not", "never", "don't", "do not", "NOT"])
def test_runner_negative_brief_line_owes_no_receipt(negation):
    brief = f"Do {negation} run make zone-test-one DIR=x\nmake zone-check DIR=y"
    assert return_fields_missing("test-runner", "make zone-check DIR=y: PASS" + _EVIDENCE, brief) == []


def test_runner_more_than_five_commands_need_no_individual_receipts():
    brief = ("make zone-test-one DIR=a\nmake zone-test-one DIR=b\nmake zone-test-one DIR=c\n"
             "make zone-test-one DIR=d\nmake zone-test-one DIR=e\nmake zone-check DIR=f")
    assert return_fields_missing("test-runner", "pytest: PASS" + _EVIDENCE, brief) == []


@pytest.mark.parametrize("text", ["PASS\n**Reasons**: none", "PASS\n**Reasons:** none", "PASS\n- Reasons: none"])
def test_change_reviewer_accepts_decorated_reasons_label(text):
    assert return_fields_missing("change-reviewer", text) == []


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
    assert return_fields_missing("request-lead", "PASS\nChange: `ksmyzwqo`") == []


@pytest.mark.parametrize("text", [
    "DONE\nTip: abcdefa", "DONE\nTip: 1234567", "DONE\nTip: a1b2c3", "DONE\na1b2c3d",
    "DONE\nTip: abcdefgh", "DONE\nTip: klmnopq", "PASS\nChange: klmnopqr",
])
def test_request_lead_rejects_invalid_or_unlabelled_id(text):
    assert return_fields_missing("request-lead", text) == ["the commit, or why none"]


def test_request_lead_accepts_commit_ids_in_label_block():
    text = "DONE\n## Commits\n- 4c610a7f the unit\n- d9bae2de fixes"
    assert return_fields_missing("request-lead", text) == []


def test_request_lead_accepts_commit_after_initial_blank_in_label_block():
    assert return_fields_missing("request-lead", "PASS\nCommits:\n\n- `a1b2c3d`") == []


def test_request_lead_rejects_commit_after_end_of_label_block():
    assert return_fields_missing("request-lead", "PASS\nCommits:\n- x\n\nlater a1b2c3d") == [
        "the commit, or why none"
    ]


def test_request_lead_does_not_treat_prose_as_change_id():
    assert return_fields_missing("request-lead", "PASS\nCommits will follow tomorrow") == [
        "the commit, or why none"
    ]


def test_request_lead_requires_verdict_independently():
    assert return_fields_missing("request-lead", "Tip: `a1b2c3d`") == ["a verdict"]


def test_unknown_agent_is_ignored():
    assert return_fields_missing("mechanical-coder-1", "") == []

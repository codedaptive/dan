# codechi:test zut
"""Classify the outer verdict and distinguish infrastructure stops from test failures."""
import json
from pathlib import Path

import pytest
from dan.landing.landing import outcomes
from landing_cases import memory
from dan.landing.landing.outcomes import stopped_by
from dan.landing.landing.step_verdict import step_verdict


def test_stopped_by():
    disk = ("OSError: [Errno 28] No space left on device: '/team-moot/land/tmp/x'",
            "error: failed to write `target/debug/deps/x.rmeta`: No space left on device (os error 28)",
            "fatal: write error: No space left on device", "sh: line 1: echo: write error: ENOSPC")
    cache = "<unknown>:0: error: cannot create CAS filesystem: not a IncludeFileList node kind [#CompilationCaching]"
    untagged = ("error: CAS error: unsupported compile result schema found",
                "error: failed to update cache: cache poisoned for 'e37ee2e9c191648a' (new='llvmcas://05026ffa' vs. "
                "existing 'llvmcas://85fa99d3')")
    poisoned = ("error: failed to update cache: cache poisoned for '4a19' (new='llvmcas://747a' vs. "
                "existing 'llvmcas://553a')\n")
    ran = ("\U00100884 Test run with 1409 tests in 179 suites failed after 24.575 seconds with 2 issues.",
           "\t Executed 12 tests, with 1 failure (0 unexpected) in 0.512 (0.600) seconds",
           "test result: FAILED. 3 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out",
           "==== 1 failed, 30 passed in 1.23s ====")
    not_ran = ("", "\t Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.021) seconds", "** TEST FAILED **")
    cases = [(status, text, "disk") for text in disk for status in ("FAIL", "HUNG")]
    cases += [("PASS", "test_enospc_is_reported ... No space left on device ... ok", None),
              ("FAIL", "assertion failed: left == right (3 != 4)", None),
              ("FAIL", cache, "cache"), ("HUNG", cache, "cache"), ("PASS", cache, None),
              ("FAIL", cache + "\nerror: No space left on device", "disk"),
              ("FAIL", "note: see [#CompilationCaching] for how the cache works", None)]
    cases += [("SKIPPED", "No space left on device", None)]
    cases += [(status, text, expected) for text in untagged for status, expected in (("FAIL", "cache"), ("PASS", None))]
    cases += [("FAIL", "XCTAssertEqual failed: the cache poisoned flag was not set", None)]
    cases += [("FAIL", poisoned + text + "\n** TEST FAILED **", None) for text in ran]
    cases += [("FAIL", poisoned + text, "cache") for text in not_ran]
    cases += [("FAIL", "No space left on device\nTest run with 3 tests in 1 suite failed after 1 seconds", "disk")]
    for status, text, expected in cases:
        assert stopped_by(status, text) == expected, (status, text)


HUNG = "zone-test: HUNG: no output for 1 s; stopped the run and every process under it"
PASS = "zone-test: PASS (exit 0); record /r.json"
FAIL = "zone-test: FAIL (exit 1); record /r.json"
SKIPPED = "zone-test: SKIPPED (no check at this level)"


@pytest.mark.parametrize("row_id,code,output,records_pass,expected", [
        ("nested_hung_pass", 0, HUNG + "\n" + PASS, False, "PASS"),
        ("nested_hung_fail", 1, HUNG + "\n" + FAIL, False, "FAIL"),
        ("nested_hung_broken", 1, HUNG + "\nzone-test: BROKEN (exit 1); record /r.json", False, "FAIL"),
        ("brokenish", 1, HUNG + "\nzone-test: BROKENISH", False, "HUNG"),
        ("pass_then_hung", 1, PASS + "\n" + HUNG, False, "HUNG"),
        ("skip_no_marker", 8, "no check to run", False, "SKIPPED"),
        ("skip_pass_record", 8, PASS, True, "SKIPPED"),
        ("exit_124_no_marker", 124, "no marker", False, "HUNG"),
        ("exit_124_later_pass", 124, HUNG + "\n" + PASS, True, "HUNG"),
        ("parenthesized_hung", 0, "zone-test: HUNG (exit 124); record /r.json", False, "HUNG"),
        ("password", 0, HUNG + "\nzone-test: PASSWORD", False, "HUNG"),
        ("fail_line_exit_2", 2, FAIL, False, "FAIL"),
        ("skipped_line_exit_2", 2, SKIPPED, False, "SKIPPED"),
        ("skipped_line_exit_0", 0, SKIPPED, False, "PASS"),
        ("skipped_line_exit_124", 124, SKIPPED, False, "HUNG"),
        ("skipped_line_then_fail", 2, SKIPPED + "\n" + FAIL, False, "FAIL"),
        ("skipped_line_then_pass", 2, SKIPPED + "\n" + PASS, True, "PASS"),
        ("fail_then_skipped_line", 2, FAIL + "\n" + SKIPPED, False, "SKIPPED"),
        pytest.param("queue_fault", 7, "ccdan slot: queue unavailable\n", False, "QUEUE FAULT", id="queue-fault"),
        pytest.param("refused", 2, "ccdan slot: refused\n", False, "QUEUE FAULT", id="refused"),
        pytest.param("deadline", 4, "ccdan slot: deadline\n", False, "QUEUE FAULT", id="deadline"),
        pytest.param("child_exit_7", 7, "child failed\n", False, "FAIL", id="child-exit-7"),
        pytest.param("child_exit_2", 2, "child failed\n", False, "FAIL", id="child-exit-2"),
        pytest.param("child_exit_4", 4, "child failed\n", False, "FAIL", id="child-exit-4"),
        pytest.param("reap", 7, "ccdan land slot: started 103\nccdan slot: ARGV started and was stopped by the runner's reap\n", False, "QUEUE FAULT", id="started-reap"),
        pytest.param("child_refused", 2, "ccdan land slot: started 103\nccdan slot: child message\n", False, "FAIL", id="started-child-exit-2"),
        pytest.param("child_deadline", 4, "ccdan land slot: started 103\nccdan slot: child message\n", False, "FAIL", id="started-child-exit-4"),
    ], ids=["nested_hung_pass", "nested_hung_fail", "nested_hung_broken", "brokenish", "pass_then_hung",
            "skip_no_marker", "skip_pass_record", "exit_124_no_marker", "exit_124_later_pass",
            "parenthesized_hung", "password", "fail_line_exit_2", "skipped_line_exit_2", "skipped_line_exit_0",
            "skipped_line_exit_124", "skipped_line_then_fail", "skipped_line_then_pass", "fail_then_skipped_line",
            "queue-fault", "refused", "deadline", "child-exit-7", "child-exit-2", "child-exit-4",
            "started-reap", "started-child-exit-2", "started-child-exit-4"])
def test_step_outcome(row_id, code, output, records_pass, expected):
    ports = memory()
    if records_pass:
        ports.files.write_text("/r.json", '{"result": "PASS"}')
    assert outcomes.step_outcome(ports, code, output) == expected, row_id


@pytest.mark.parametrize("outcome,text,records,expected", [
    ("PASS", "zone-test: NO TESTS (exit 0); record /r.json", {"/r.json": "NO TESTS"}, "NO TESTS"),
    ("PASS", "zone-test: NO TESTS (exit 0); answered from record /r.json", {"/r.json": "NO TESTS"}, "NO TESTS"),
    ("PASS", "zone-test: PASS (exit 0); record /r.json", {"/r.json": "PASS"}, "PASS"),
    ("PASS", "zone-test: NO TESTS (exit 0); record /r.json\nzone-test: PASS (exit 0); record /s.json",
     {"/r.json": "NO TESTS", "/s.json": "PASS"}, "PASS"),
    ("FAIL", "zone-test: NO TESTS (exit 0); record /r.json", {"/r.json": "NO TESTS"}, "FAIL"),
    ("PASS", "no record line", {}, "PASS"),
    ("PASS", "zone-test: NO TESTS (exit 0); record /r.json", {"/r.json": "PASS"}, "PASS"),
], ids=["no-tests", "answered-from-record", "pass", "mixed", "failed-step", "no-record", "record-mismatch"])
def test_step_verdict(outcome, text, records, expected):
    ports = memory()
    for path, result in records.items():
        ports.files.write_text(Path(path), json.dumps({"result": result}))
    assert step_verdict(ports, outcome, text) == expected


@pytest.mark.parametrize("result,expected", [
    pytest.param({"outcome": "PASS", "name": "unit", "seconds": 12, "queued": 3, "ran": 5, "tail": []},
                 ["PASS unit (12 s)", "  queued 3 s, ran 5 s"], id="both"),
    pytest.param({"outcome": "PASS", "name": "unit", "seconds": 12, "queued": 3, "tail": []},
                 ["PASS unit (12 s)", "  queued 3 s"], id="queued-only"),
    pytest.param({"outcome": "PASS", "name": "unit", "seconds": 12, "ran": 5, "tail": []},
                 ["PASS unit (12 s)", "  ran 5 s"], id="ran-only"),
    pytest.param({"outcome": "PASS", "name": "unit", "seconds": 12, "tail": []},
                 ["PASS unit (12 s)"], id="neither"),
    pytest.param({"outcome": "FAIL", "name": "unit", "seconds": 12, "queued": 3, "ran": 5,
                  "tail": ["error", "details"]},
                 ["FAIL unit (12 s)", "  queued 3 s, ran 5 s", "  | error", "  | details"], id="failure-tail"),
    pytest.param({"outcome": "PASS", "verdict": "NO TESTS", "name": "tests land (x)", "seconds": 3.0, "tail": ["a"]},
                 ["NO TESTS tests land (x) (3 s)"], id="verdict"),
    pytest.param({"outcome": "PASS", "name": "tests land (x)", "seconds": 3.0, "tail": ["a"]},
                 ["PASS tests land (x) (3 s)"], id="outcome"),
])
def test_step_lines(result, expected):
    assert outcomes.step_lines(result) == expected

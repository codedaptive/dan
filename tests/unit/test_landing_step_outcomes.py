# codechi:test zut
"""Classify the outer verdict and distinguish infrastructure stops from test failures."""
from unittest.mock import patch

import pytest
from dan.failures.read_faults import read_faults
from dan.landing.landing import outcomes
from dan.landing.landing.outcomes import stopped_by
from dan.landing.landing.steps import step_results
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import memory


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
        ("refused_record_exit_0", 0, "zone-test: REFUSED (exit 5); record /tree/r.json", False, "REFUSED"),
        ("refused_record_exit_2", 2, "zone-test: REFUSED (exit 5); record /tree/r.json", False, "REFUSED"),
        ("refused_zone_line_exit_2", 2, "zone-test: REFUSED: no check", False, "REFUSED"),
        ("refused_line_exit_5", 5, "REFUSED: no check", False, "REFUSED"),
        ("refused_line_exit_0", 0, "REFUSED: no check", False, "PASS"),
        ("refused_exit_124", 124, "zone-test: REFUSED: no check", False, "HUNG"),
        ("refused_then_hung", 2, "zone-test: REFUSED: no check\n" + HUNG, False, "HUNG"),
    ])
def test_step_outcome(row_id, code, output, records_pass, expected):
    ports = memory()
    ports.files.write_text("/tree/r.json", '{"result": "REFUSED", "reason": "REFUSED: no check"}')
    with patch.object(outcomes, "records_pass", return_value=records_pass):
        assert outcomes.step_outcome(ports, code, output) == expected, row_id


@pytest.mark.parametrize("code,output,reason,tool,outcome", [
    pytest.param(0, "zone-test: REFUSED (exit 5); record /tree/r.json", "REFUSED: ccjin unavailable", "ccjin",
                 "REFUSED", id="record"),
    pytest.param(5, "zone-test: REFUSED: no check", "REFUSED: no check", "ccdan", "REFUSED", id="line"),
    pytest.param(1, "test failed", None, None, "FAIL", id="fail"),
    pytest.param(0, "test passed", None, None, "PASS", id="pass"),
])
def test_step_results(code, output, reason, tool, outcome):
    ports = memory()
    ports.home = "/home/test"
    ports.files.write_text("/tree/r.json", '{"result": "REFUSED", "reason": "REFUSED: ccjin unavailable"}')
    ports.proc.programs["/bin/sh"] = lambda req: (1, Result(code, output.encode()))
    (result,) = step_results(ports, "/tree", [("check", "cmd")], {})
    assert result["outcome"] == outcome
    assert result.get("refused") == reason
    faults = read_faults(ports.files, fault_log_path(ports.home), 0, float("inf"))
    assert [(fault.reason, fault.folder, fault.tool) for fault in faults] == (
        [(reason, "/tree", tool)] if reason else []
    )

"""Whole-output no-tests classification."""
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("lane_ran_no_tests", ROOT / "share" / "lane_ran_no_tests.py")
module = importlib.util.module_from_spec(spec)
previous = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = previous

ZERO = "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 85 filtered out; finished in 0.00s"


@pytest.mark.parametrize("lines, expected", [
    (["test-one: crates/oplog: no tests"], True),
    ([ZERO, ZERO], True),
    ([ZERO, "test result: ok. 3 passed; 0 failed; ..."], False),
    (["===== no tests ran in 0.01s ====="], True),
    (["ok   tests/a.sh"], False),
    ([], False),
    (["test result: FAILED. 0 passed; 1 failed"], False),
    (["===== no tests ran in 0.01s =====", "test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.10s"], False),
    (["test-one: x: no tests", "===== 2 passed in 0.02s ====="], False),
    (["Executed 4 tests, with 0 failures (0 unexpected) in 0.1 seconds", "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s"], False),
    (["test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s", "===== no tests ran in 0.01s ====="], True),
    (["===== no tests ran in 0.01s =====", "===== 1 failed in 0.02s ====="], False),
    (["test-one: x: no tests", "test-one: 0 passed, 0 failed"], False),
    (["===== 2 passed in 0.02s ====="], False),
    (["test-one: kinds by name (CODETEAM_KINDS_BY_NAME=1): this unit run runs only tests named unit; an unnamed test is a ZUT, unit run only", "test-one: tests/runtime/test_plan_check.py::test_jj_that_cannot_start_in_a_gone_tree_exits_2_without_filing: no tests"], True),
    (["89 skipped in 1.20s", "test-one: pkg: no tests"], True),
    (["89 skipped in 1.20s"], True),
    (["===== 3 skipped, 2 deselected in 0.10s ====="], True),
    (["1 xfailed, 1 skipped in 0.10s"], False),
    (["2 passed, 1 skipped in 0.10s"], False),
    (["89 skipped in 1.20s", "test result: ok. 3 passed; 0 failed; ..."], False),
    (["2 passed, 1 skipped in 0.10s", "ok   pkg", "test-one: 1 passed, 0 failed"], False),
    (["===== 3 skipped, 2 deselected, 1 warning in 0.10s ====="], True),
    (["1 skipped, 2 warnings in 0.01s"], True),
    (["1 xpassed, 1 skipped in 0.1s"], False),
    (["1 failed, 1 skipped in 0.1s"], False),
    (["1 error, 1 skipped in 0.1s"], True),
    (["3 deselected in 0.01s"], False),
    (["no tests ran in 0.01s"], True),
    (["test result: ok. 0 passed; 0 failed"], True),
    ([""], False),
    (["89 skipped in 1.20s", "1 xfailed in 0.01s"], False),
    (["89 skipped in 1.20s", "1 xpassed in 0.01s"], False),
])
def test_whole_output_no_tests(lines, expected):
    assert module.lane_ran_no_tests(lines) is expected

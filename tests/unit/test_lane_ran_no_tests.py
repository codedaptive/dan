"""Whole-output no-tests classification."""
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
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


@pytest.mark.parametrize('line, expected', [
    ('      Tests  5 passed (5)', False),
    ('\x1b[2m      Tests \x1b[22m \x1b[32m5 passed\x1b[39m (5)', False),
    ('\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)', False),
    ('No test files found, exiting with code 0', True),
    ('      Tests  5 skipped (5)', True),
    ('\x1b[2m      Tests \x1b[22m \x1b[33m5 skipped\x1b[39m (5)', True),
    ('      Tests  2 skipped | 1 todo (3)', True),
], ids=['plain-pass', 'coloured-pass', 'coloured-fail', 'none', 'skipped', 'coloured-skipped', 'skipped-todo'])
def test_vitest_no_tests_classification(line, expected):
    assert module.lane_ran_no_tests([line]) is expected


@pytest.mark.parametrize('summary', [
    ' Test Files  2 skipped (2)',
    '\x1b[2m Test Files \x1b[22m \x1b[33m2 skipped\x1b[39m (2)',
    ' Test Files  2 todo (2)',
    ' Test Files  2 skipped | 1 todo (3)',
], ids=['plain-skipped', 'coloured-skipped', 'todo', 'skipped-todo'])
def test_vitest_files_only_no_tests(summary):
    assert module.lane_ran_no_tests(['', summary, '   Duration  123ms']) is True


def test_vitest_files_skipped_tests_passed_ran():
    assert module.lane_ran_no_tests([
        '', ' Test Files  2 skipped (2)', '      Tests  3 passed (3)', '   Duration  123ms',
    ]) is False


def test_vitest_files_passed_alone_not_no_tests():
    assert module.lane_ran_no_tests(['', ' Test Files  1 passed (1)', '   Duration  123ms']) is False


def test_vitest_ran_tests_overrides_no_tests_signal():
    assert module.lane_ran_no_tests(['No test files found, exiting with code 0',
                                     '\x1b[2m Tests \x1b[22m \x1b[32m5 passed\x1b[39m (5)']) is False


@pytest.mark.parametrize('lines', [
    [' Test Files  1 passed (1)', '      Tests  2 skipped | 1 todo (3)'],
    ['\x1b[2m Test Files \x1b[22m \x1b[32m1 passed\x1b[39m (1)',
     '\x1b[2m      Tests \x1b[22m \x1b[33m2 skipped\x1b[39m | \x1b[36m1 todo\x1b[39m (3)'],
], ids=['plain', 'coloured'])
def test_vitest_files_passed_tests_skipped_todo(lines):
    assert module.lane_ran_no_tests(lines) is True


# 856545bcb3e44a1d9ffd5a18045a065a22538307.log:1196-1197;
# f579c5f62c29c71f4ba75a077fe9b8d729e30322.log:566-567.
@pytest.mark.parametrize('lines', [
    ['\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[31m3 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m258 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m15 skipped\x1b[39m\x1b[90m (276)\x1b[39m',
     '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[31m9 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m3396 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m378 skipped\x1b[39m\x1b[90m (3783)\x1b[39m'],
    ['\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[32m183 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m16 skipped\x1b[39m\x1b[90m (199)\x1b[39m',
     '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m2801 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[36m3 expected fail\x1b[39m\x1b[2m | \x1b[22m\x1b[33m371 skipped\x1b[39m\x1b[90m (3175)\x1b[39m'],
], ids=['recorded-fail', 'recorded-pass'])
def test_vitest_recorded_summaries_show_tests_ran(lines):
    assert module.lane_ran_no_tests(lines) is False

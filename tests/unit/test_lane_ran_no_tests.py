"""Whole-output no-tests classification."""

import pytest

import lane_ran_no_tests as module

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
    (["test-one: x: no tests", "test-one: 0 legs ok, 0 failed"], False),
    (["===== 2 passed in 0.02s ====="], False),
    (["test-one: kinds by name (CODETEAM_KINDS_BY_NAME=1): this unit run runs only tests named unit; an unnamed test is a ZUT, unit run only", "test-one: tests/runtime/test_plan_check.py::test_jj_that_cannot_start_in_a_gone_tree_exits_2_without_filing: no tests"], True),
    (["89 skipped in 1.20s", "test-one: pkg: no tests"], True),
    (["89 skipped in 1.20s"], True),
    (["===== 3 skipped, 2 deselected in 0.10s ====="], True),
    (["1 xfailed, 1 skipped in 0.10s"], False),
    (["2 passed, 1 skipped in 0.10s"], False),
    (["89 skipped in 1.20s", "test result: ok. 3 passed; 0 failed; ..."], False),
    (["2 passed, 1 skipped in 0.10s", "ok   pkg", "test-one: 1 legs ok, 0 failed"], False),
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
    (['      Tests  5 passed (5)'], False),
    (['\x1b[2m      Tests \x1b[22m \x1b[32m5 passed\x1b[39m (5)'], False),
    (['\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)'], False),
    (['No test files found, exiting with code 0'], True),
    (['      Tests  5 skipped (5)'], True),
    (['\x1b[2m      Tests \x1b[22m \x1b[33m5 skipped\x1b[39m (5)'], True),
    (['      Tests  2 skipped | 1 todo (3)'], True),
    (['', ' Test Files  2 skipped (2)', '   Duration  123ms'], True),
    (['', '\x1b[2m Test Files \x1b[22m \x1b[33m2 skipped\x1b[39m (2)', '   Duration  123ms'], True),
    (['', ' Test Files  2 todo (2)', '   Duration  123ms'], True),
    (['', ' Test Files  2 skipped | 1 todo (3)', '   Duration  123ms'], True),
    (['', ' Test Files  2 skipped (2)', '      Tests  3 passed (3)', '   Duration  123ms'], False),
    (['', ' Test Files  1 passed (1)', '   Duration  123ms'], False),
    (['No test files found, exiting with code 0', '\x1b[2m Tests \x1b[22m \x1b[32m5 passed\x1b[39m (5)'], False),
    ([' Test Files  1 passed (1)', '      Tests  2 skipped | 1 todo (3)'], True),
    (['\x1b[2m Test Files \x1b[22m \x1b[32m1 passed\x1b[39m (1)', '\x1b[2m      Tests \x1b[22m \x1b[33m2 skipped\x1b[39m | \x1b[36m1 todo\x1b[39m (3)'], True),
    (['\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[31m3 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m258 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m15 skipped\x1b[39m\x1b[90m (276)\x1b[39m',
      '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[31m9 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m3396 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m378 skipped\x1b[39m\x1b[90m (3783)\x1b[39m'], False),
    (['\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[32m183 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m16 skipped\x1b[39m\x1b[90m (199)\x1b[39m',
      '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m2801 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[36m3 expected fail\x1b[39m\x1b[2m | \x1b[22m\x1b[33m371 skipped\x1b[39m\x1b[90m (3175)\x1b[39m'], False),
    (["Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.001) seconds", "Test run with 10 tests in 4 suites passed after 0.025 seconds.", "test-one: rust: no tests"], False),
    (["Test run with 3 tests failed after 0.1 seconds.", "===== no tests ran in 0.01s ====="], False),
    (["Test run with 0 tests passed after 0.001 seconds.", "test-one: rust: no tests"], True),
    (["89 skipped in 1.20s", "ok   tests/a.sh (0.1 s)", "test-one: 1 legs ok, 0 failed"], False),
    (["test-one: x: no tests", "test-one: 0 passed, 0 failed"], True),
], ids=[f'whole-{i}' for i in range(33)] + [
    'plain-pass', 'coloured-pass', 'coloured-fail', 'none', 'skipped', 'coloured-skipped', 'skipped-todo',
    'files-skipped', 'files-coloured-skipped', 'files-todo', 'files-skipped-todo', 'files-skipped-tests-pass',
    'files-pass-only', 'tests-pass-overrides-none', 'files-pass-tests-skipped', 'coloured-files-pass-tests-skipped',
    'recorded-fail', 'recorded-pass', 'swift-moot', 'swift-failed', 'swift-zero',
    'skipped-and-shell-leg', 'old-summary-not-special',
])
def test_whole_output_no_tests(lines, expected):
    assert module.lane_ran_no_tests(lines) is expected


@pytest.mark.parametrize('line, expected', [
    ('Test run with 10 tests in 4 suites passed after 0.025 seconds.', True),
    ('Test run with 3 tests failed after 0.1 seconds.', True),
    ('Test run with 0 tests passed after 0.001 seconds.', False),
    ('Executed 4 tests, with 0 failures (0 unexpected) in 0.1 seconds', True),
    (' Test Files  1 passed (1)', False),
], ids=['swift-pass', 'swift-failed', 'swift-zero', 'xctest', 'vitest-files'])
def test_lane_shows_ran(line, expected):
    from lane_shows_ran import lane_shows_ran
    assert lane_shows_ran(line) is expected


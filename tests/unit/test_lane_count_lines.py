# codechi:test rit
import pytest


@pytest.mark.parametrize('lines, expected', [
    (['noise', '\x1b[2m Test Files \x1b[22m \x1b[32m2 passed\x1b[39m (2)',
      '\x1b[2m      Tests \x1b[22m \x1b[32m5 passed\x1b[39m (5)'],
     [' Test Files  2 passed (2)', '      Tests  5 passed (5)']),
    (['\x1b[2m Test Files \x1b[22m \x1b[31m1 failed\x1b[39m | 1 passed (2)',
      '\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)'],
     [' Test Files  1 failed | 1 passed (2)', '      Tests  1 failed | 4 passed (5)']),
    (['      Tests  5 skipped (5)'], ['      Tests  5 skipped (5)']),
    (['test result: ok. 2 passed; 0 failed', '  3 passed in 0.1s', 'noise'],
     ['test result: ok. 2 passed; 0 failed', '  3 passed in 0.1s']),
    (['1 passed', '2 passed', '3 passed', '4 passed', '5 passed', '6 passed', '7 passed'],
     ['2 passed', '3 passed', '4 passed', '5 passed', '6 passed', '7 passed']),
    (['noise', 'Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.001) seconds', 'Test run with 10 tests in 4 suites passed after 0.025 seconds.'],
     ['Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.001) seconds', 'Test run with 10 tests in 4 suites passed after 0.025 seconds.']),
    (['Test run with 0 tests passed after 0.001 seconds.'], ['Test run with 0 tests passed after 0.001 seconds.']),
    (['  3 passed in 0.1s', 'ok   tests/a.sh (0.1 s)', 'test-one: 2 legs ok, 0 failed'],
     ['  3 passed in 0.1s', 'test-one: 2 legs ok, 0 failed']),
], ids=['pass', 'fail', 'skipped', 'cargo-pytest', 'last-six', 'swift-moot', 'swift-zero', 'test-one-legs'])
def test_vitest_count_lines(lines, expected):
    from dan.failures.runs import lane_count_lines
    assert lane_count_lines(lines) == expected


# 856545bcb3e44a1d9ffd5a18045a065a22538307.log:1196-1197;
# f579c5f62c29c71f4ba75a077fe9b8d729e30322.log:566-567.
@pytest.mark.parametrize('lines, expected', [
    (['\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[31m3 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m258 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m15 skipped\x1b[39m\x1b[90m (276)\x1b[39m',
      '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[31m9 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m3396 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m378 skipped\x1b[39m\x1b[90m (3783)\x1b[39m'],
     [' Test Files  3 failed | 258 passed | 15 skipped (276)',
      '      Tests  9 failed | 3396 passed | 378 skipped (3783)']),
    (['\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[32m183 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m16 skipped\x1b[39m\x1b[90m (199)\x1b[39m',
      '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m2801 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[36m3 expected fail\x1b[39m\x1b[2m | \x1b[22m\x1b[33m371 skipped\x1b[39m\x1b[90m (3175)\x1b[39m'],
     [' Test Files  183 passed | 16 skipped (199)',
      '      Tests  2801 passed | 3 expected fail | 371 skipped (3175)']),
], ids=['recorded-fail', 'recorded-pass'])
def test_vitest_count_lines_recorded_summaries(lines, expected):
    from dan.failures.runs import lane_count_lines
    assert lane_count_lines(lines) == expected

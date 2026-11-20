import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share'))


@pytest.mark.parametrize('line, expected', [
    (' Test Files  3 failed | 258 passed | 15 skipped (276)',
     ('Test Files', {'failed': 3, 'passed': 258, 'skipped': 15})),
    (' Tests  2 skipped | 1 todo (3)', ('Tests', {'skipped': 2, 'todo': 1})),
    (' Tests  5 passed (5)', ('Tests', {'passed': 5})),
    ('Start at  11:10:48', None),
    ('Duration  49.73s', None),
    ('3 passed in 0.1s', None),
    ('Tests', None),
    ('Tests  3', None),
    ('Tests  3 skipped', None),
    ('Tests  3 skipped | (3)', None),
], ids=['multiple-counts', 'skipped-todo', 'single-count', 'start', 'duration', 'pytest',
        'no-counts', 'no-status', 'no-total', 'incomplete-item'])
def test_vitest_summary_parses_complete_lines(line, expected):
    from lane_vitest_summary import lane_vitest_summary
    assert lane_vitest_summary(line) == expected


# 856545bcb3e44a1d9ffd5a18045a065a22538307.log:1196-1197;
# f579c5f62c29c71f4ba75a077fe9b8d729e30322.log:566.
@pytest.mark.parametrize('line, expected', [
    ('\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[31m3 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m258 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m15 skipped\x1b[39m\x1b[90m (276)\x1b[39m',
     ('Test Files', {'failed': 3, 'passed': 258, 'skipped': 15})),
    ('\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[31m9 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m3396 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m378 skipped\x1b[39m\x1b[90m (3783)\x1b[39m',
     ('Tests', {'failed': 9, 'passed': 3396, 'skipped': 378})),
    ('\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[32m183 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m16 skipped\x1b[39m\x1b[90m (199)\x1b[39m',
     ('Test Files', {'passed': 183, 'skipped': 16})),
], ids=['real-fail-files', 'real-fail-tests', 'real-pass-files'])
def test_vitest_summary_parses_recorded_coloured_lines(line, expected):
    from lane_vitest_summary import lane_vitest_summary
    assert lane_vitest_summary(line) == expected

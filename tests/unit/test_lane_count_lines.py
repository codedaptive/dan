import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share'))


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
], ids=['pass', 'fail', 'skipped', 'cargo-pytest', 'last-six'])
def test_vitest_count_lines(lines, expected):
    from lane_count_lines import lane_count_lines
    assert lane_count_lines(lines) == expected

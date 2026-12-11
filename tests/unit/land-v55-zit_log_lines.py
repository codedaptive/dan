import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'share'))


@pytest.mark.parametrize('text, failed, expected', [
    (' ✓ src/a.test.ts (5 tests)\n Test Files  2 passed (2)\n      Tests  5 passed (5)\n', False,
     ['Test Files  2 passed (2)', 'Tests  5 passed (5)']),
    ('\x1b[31m FAIL \x1b[39m src/b.test.ts > math > adds\n'
     ' FAIL  src/a.test.ts > group > fails\n FAIL  src/b.test.ts > math > subtracts\n'
     '\x1b[2m Test Files \x1b[22m \x1b[31m2 failed\x1b[39m (2)\n'
     '\x1b[2m      Tests \x1b[22m \x1b[31m3 failed\x1b[39m (3)\n', True,
     ['Test Files  2 failed (2)', 'Tests  3 failed (3)', 'failing: src/b.test.ts', 'failing: src/a.test.ts']),
    (' FAIL  src/b.test.ts > math > adds\n Tests  1 failed (1)\n', False, ['Tests  1 failed (1)']),
    ('No test files found, exiting with code 0\n', False, []),
    ('   Running tests/a.rs\ntest result: ok. 2 passed; 0 failed\n  3 passed in 0.1s\n', False,
     ['Running tests/a.rs', 'test result: ok. 2 passed; 0 failed', '3 passed in 0.1s']),
    (' Test Files  2 skipped (2)\n      Tests  5 skipped (5)\n', False,
     ['Test Files  2 skipped (2)', 'Tests  5 skipped (5)']),
    pytest.param(
        '\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/cli-line-drift.test.ts\x1b[2m > \x1b[22mcallers, callees and impact flag files edited since the last index (#3260)\x1b[2m > \x1b[22m`callers` says nothing about a file nobody touched\n'
        '\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/parse-deadline.test.ts\x1b[2m > \x1b[22mthe CLI finishes with a file whose parse never ends (#3274)\x1b[2m > \x1b[22minit, index and sync exit on their own (wasm)\n'
        '\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/undeclared-package-imports.test.ts\x1b[2m > \x1b[22man undeclared specifier with no install evidence keeps linking\x1b[2m > \x1b[22ma sibling package under a packages folder that links out of the project\n'
        '\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[31m3 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m258 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m15 skipped\x1b[39m\x1b[90m (276)\x1b[39m\n'
        '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[31m9 failed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[1m\x1b[32m3396 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m378 skipped\x1b[39m\x1b[90m (3783)\x1b[39m\n', True,
        ['Test Files  3 failed | 258 passed | 15 skipped (276)',
         'Tests  9 failed | 3396 passed | 378 skipped (3783)',
         'failing: __tests__/cli-line-drift.test.ts', 'failing: __tests__/parse-deadline.test.ts',
         'failing: __tests__/undeclared-package-imports.test.ts'], id='recorded-failure'),
    pytest.param(
        '\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[32m183 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m16 skipped\x1b[39m\x1b[90m (199)\x1b[39m\n'
        '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m2801 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[36m3 expected fail\x1b[39m\x1b[2m | \x1b[22m\x1b[33m371 skipped\x1b[39m\x1b[90m (3175)\x1b[39m\n', False,
        ['Test Files  183 passed | 16 skipped (199)',
         'Tests  2801 passed | 3 expected fail | 371 skipped (3175)'], id='recorded-pass'),
    ('\t Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.000) seconds\n'
     ' Testing Library Version: 2501\n'
     ' Test run with 10 tests in 4 suites passed after 0.025 seconds.\n', False,
     ['Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.000) seconds',
      'Test run with 10 tests in 4 suites passed after 0.025 seconds.']),
], ids=['pass', 'coloured-fail-dedup', 'not-failed', 'none', 'cargo-pytest', 'skipped', None, None, 'swift-testing'])
def test_vitest_zit_log_lines(text, failed, expected):
    spec = importlib.util.spec_from_file_location('zit_log_lines', ROOT / 'bin/land_v55/zit_log_lines.py')
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(re=re)
    spec.loader.exec_module(module)
    assert module.zit_log_lines(text, failed) == expected



if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))

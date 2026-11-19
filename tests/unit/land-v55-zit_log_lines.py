import importlib.util
import sys
from pathlib import Path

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
], ids=['pass', 'coloured-fail-dedup', 'not-failed', 'none', 'cargo-pytest', 'skipped'])
def test_vitest_zit_log_lines(text, failed, expected):
    spec = importlib.util.spec_from_file_location('zit_log_lines', ROOT / 'bin/land_v55/zit_log_lines.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.zit_log_lines(text, failed) == expected


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))

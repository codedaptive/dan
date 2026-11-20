import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share'))


@pytest.mark.parametrize('text, expected', [
    (' FAIL  src/b.test.ts > math > adds\n FAIL  src/a.test.ts [ src/a.test.ts ]\n'
     ' FAIL  src/b.test.ts > math > subtracts\n', ['src/b.test.ts', 'src/a.test.ts']),
    (' Test Files  2 passed (2)\n Tests  5 passed (5)\n', []),
    (' FAIL  engine  src/broken.test.ts\n FAIL  src/broken.test.ts > group > case\n',
     ['src/broken.test.ts']),
], ids=['ordered-deduplicated', 'none', 'project-and-file-failure'])
def test_vitest_failing_files(text, expected):
    from lane_failing_files import lane_failing_files
    assert lane_failing_files(text) == expected


@pytest.mark.parametrize('text, expected', [
    ('\x1b[>4;2m FAIL  src/a.test.ts > g > t\x1b[0m', ['src/a.test.ts']),
    ('\x1b[38:5:196m FAIL  src/b.test.ts > g > t\x1b[0m', ['src/b.test.ts']),
    ('\x1b[<1m FAIL  src/c.test.ts > g > t\x1b[0m', ['src/c.test.ts']),
    ('\x1b[=1m FAIL  src/d.test.ts > g > t\x1b[0m', ['src/d.test.ts']),
], ids=['greater-than', 'colon', 'less-than', 'equals'])
def test_vitest_failing_files_strips_full_ecma48_parameters(text, expected):
    from lane_failing_files import lane_failing_files
    assert lane_failing_files(text) == expected


def test_vitest_failing_files_recorded_pass_has_none():
    from lane_failing_files import lane_failing_files
    # f579c5f62c29c71f4ba75a077fe9b8d729e30322.log:566-567.
    text = ('\x1b[2m Test Files \x1b[22m \x1b[1m\x1b[32m183 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[33m16 skipped\x1b[39m\x1b[90m (199)\x1b[39m\n'
            '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m2801 passed\x1b[39m\x1b[22m\x1b[2m | \x1b[22m\x1b[36m3 expected fail\x1b[39m\x1b[2m | \x1b[22m\x1b[33m371 skipped\x1b[39m\x1b[90m (3175)\x1b[39m\n')
    assert lane_failing_files(text) == []


def test_vitest_failing_files_recorded_project_labels():
    from lane_failing_files import lane_failing_files
    # 856545bcb3e44a1d9ffd5a18045a065a22538307.log:1026,1164,1183.
    text = (
        '\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/cli-line-drift.test.ts\x1b[2m > \x1b[22mcallers, callees and impact flag files edited since the last index (#3260)\x1b[2m > \x1b[22m`callers` says nothing about a file nobody touched\n'
        '\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/parse-deadline.test.ts\x1b[2m > \x1b[22mthe CLI finishes with a file whose parse never ends (#3274)\x1b[2m > \x1b[22minit, index and sync exit on their own (wasm)\n'
        '\x1b[41m\x1b[1m FAIL \x1b[22m\x1b[49m \x1b[30m\x1b[46m engine \x1b[49m\x1b[39m __tests__/undeclared-package-imports.test.ts\x1b[2m > \x1b[22man undeclared specifier with no install evidence keeps linking\x1b[2m > \x1b[22ma sibling package under a packages folder that links out of the project\n')
    assert lane_failing_files(text) == ['__tests__/cli-line-drift.test.ts', '__tests__/parse-deadline.test.ts',
                                        '__tests__/undeclared-package-imports.test.ts']

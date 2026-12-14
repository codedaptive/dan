"""Vitest output through a disposable team's real v5.5 zone test step."""
import json
import runpy
import shlex
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_fixtures = runpy.run_path(str(ROOT / 'tests/integration/test_land_v55_real.py'))
sandbox = _fixtures['sandbox']
repository_seed = _fixtures['repository_seed']


@pytest.mark.parametrize('output, exit_code, expected_result, expected_exit, expected_lines, expected_counts, expected_files', [
    ('\x1b[2m Test Files \x1b[22m \x1b[32m2 passed\x1b[39m (2)\n'
     '\x1b[2m      Tests \x1b[22m \x1b[32m5 passed\x1b[39m (5)\n', 0, 'PASS', 0,
     ['    Test Files  2 passed (2)', '    Tests  5 passed (5)', 'zit app: PASS'],
     [' Test Files  2 passed (2)', '      Tests  5 passed (5)'], []),
    ('\x1b[31m FAIL \x1b[39m src/b.test.ts > math > adds\n' + 'noise\n' * 90 +
     '\x1b[2m Test Files \x1b[22m \x1b[31m1 failed\x1b[39m | 1 passed (2)\n'
     '\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)\n', 1, 'FAIL', 3,
     ['    Test Files  1 failed | 1 passed (2)', '    Tests  1 failed | 4 passed (5)',
      '    failing: src/b.test.ts', 'zit app: FAIL'],
     [' Test Files  1 failed | 1 passed (2)', '      Tests  1 failed | 4 passed (5)'], ['src/b.test.ts']),
    ('No test files found, exiting with code 0\n', 0, 'NO TESTS', 0,
     ['    no tests', 'zit app: no zone integration tests', 'zit app: PASS'], [], []),
    ('\x1b[2m Test Files \x1b[22m \x1b[32m1 passed\x1b[39m (1)\n'
     '\x1b[2m      Tests \x1b[22m \x1b[33m2 skipped\x1b[39m | \x1b[36m1 todo\x1b[39m (3)\n', 0, 'NO TESTS', 0,
     ['    no tests', 'zit app: no zone integration tests', 'zit app: PASS'],
     [' Test Files  1 passed (1)', '      Tests  2 skipped | 1 todo (3)'], []),
    ('\x1b[2m Test Files \x1b[22m \x1b[33m2 skipped\x1b[39m (2)\n', 0, 'NO TESTS', 0,
     ['    no tests', 'zit app: no zone integration tests', 'zit app: PASS'],
     [' Test Files  2 skipped (2)'], []),
], ids=['pass', 'fail', 'nothing-ran', 'files-passed-tests-skipped', 'files-skipped-no-tests-line'])
def test_vitest_zit_record_and_report(sandbox, output, exit_code, expected_result, expected_exit,
                                      expected_lines, expected_counts, expected_files):
    box = sandbox
    box.env.pop('CODETEAM_BUILDQ_LAUNCH', None)
    box.env['SSH_AUTH_SOCK'] = ''
    box.env['GIT_CONFIG_GLOBAL'] = '/dev/null'
    stub = box.root / 'vitest-stub.sh'
    stub.write_text('printf %s ' + shlex.quote(output) + '\nexit ' + str(exit_code) + '\n')
    command = shlex.join([str(ROOT / 'bin/zone-tool'), 'test', '--key', 'vitest', '--', 'sh', str(stub)])
    with box.manifest.open('a') as manifest:
        manifest.write(f'test = {json.dumps(command)}\n')
    # The sandbox reports zero free bytes. Only this disposable team's Wuji config uses a zero floor.
    from unittest.mock import patch

    import codeteam_jj

    run_wuji = codeteam_jj.codeteam_ccwuji

    def scratch_wuji(args, *pos, **kwargs):
        if args[0] == "init":
            args = [*args, "--floor-bytes", "0"]
        return run_wuji(args, *pos, **kwargs)

    with patch.object(codeteam_jj, "codeteam_ccwuji", scratch_wuji):
        box.cut('vitest')
    result = box.land('zit', 'app', expected=expected_exit)
    records = list((box.team / 'zwt/app').glob('.test-record-*.json'))
    assert len(records) == 1
    record = json.loads(records[0].read_text())
    assert record['result'] == expected_result
    assert record['counts'] == expected_counts
    assert record.get('failing_files') == expected_files
    for line in expected_lines:
        assert line in result.stdout.splitlines()

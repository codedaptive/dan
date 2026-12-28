# codechi:test zit
import os
from pathlib import Path
import subprocess

import pytest


@pytest.mark.parametrize('snippet,expected', [
    pytest.param(
        '''import dan.failures.append_fault
import dan.failures.format_fault_line
import dan.failures.parse_fault_line
import dan.failures.read_faults
import dan.paths.fault_log
import dan.model.fault_record
import dan.adapters.clock
import dan.adapters.files
import dan.team.mail_route''',
        '', id='closure-imports',
    ),
    pytest.param(
        '''import dan.failures.raise_repeated_fault
import dan.failures.append_fault''',
        '', id='repeated-fault-imports',
    ),
    pytest.param(
        '''from dan.failures.parse_fault_line import parse_fault_line
print(repr(parse_fault_line('{"time": "2025-12-06T05:46:40Z", "tool": "ccjin", "version": "2.3.1", "reason": "timeout", "folder": "/w/a", "minutes_lost": 2.5}')))''',
        "FaultRecord(time=1765000000.0, tool='ccjin', version='2.3.1', reason='timeout', folder='/w/a', minutes_lost=2.5)\n",
        id='parse-z-line',
    ),
    pytest.param(
        '''from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.fault_record import FaultRecord
print(repr(parse_fault_line(format_fault_line(FaultRecord(1765000000.0, "ccwuji", "1", "error", "/雪/é", 0.0)))))''',
        "FaultRecord(time=1765000000.0, tool='ccwuji', version='1', reason='error', folder='/雪/é', minutes_lost=0.0)\n",
        id='round-trip',
    ),
    pytest.param(
        '''import sys
from dan.adapters.files import LocalFiles
from dan.failures.append_fault import append_fault
from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path

class Clock:
    def now(self):
        return 1765000000.0
    def new_sid(self):
        return "sid-1"

path = fault_log_path(sys.argv[1])
record = append_fault(LocalFiles(), Clock(), path, tool="codeteam-mail-forward", version="1", reason="forward-failed", folder="/w/b", minutes_lost=0.0)
print(repr(record))
with path.open(encoding="utf-8") as stream:
    print(repr(parse_fault_line(stream.read())))''',
        "FaultRecord(time=1765000000.0, tool='codeteam-mail-forward', version='1', reason='forward-failed', folder='/w/b', minutes_lost=0.0)\n"
        "FaultRecord(time=1765000000.0, tool='codeteam-mail-forward', version='1', reason='forward-failed', folder='/w/b', minutes_lost=0.0)\n",
        id='append-fault',
    ),
    pytest.param(
        '''import sys
from pathlib import Path
from dan.adapters.files import LocalFiles
Path(sys.argv[1], 'a.log').write_text('x')
print(LocalFiles().glob(sys.argv[1] + '/*.log') == [sys.argv[1] + '/a.log'])''',
        'True\n', id='glob-no-root-dir',
    ),
])
def test_fault_log_python39(apple_python, tmp_path, snippet, expected):
    env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[4] / 'lib'), 'PYTHONIOENCODING': 'utf-8', 'TZ': 'Pacific/Kiritimati'}
    result = subprocess.run([str(apple_python), '-c', snippet, str(tmp_path)], cwd=tmp_path,
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected

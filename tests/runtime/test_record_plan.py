# codechi:test zit
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.planning import Planning

RECORD = Path("/w/t/.test-record-preflight-plan.jsonl")


@pytest.fixture
def module():
    files = FakeFiles("/w/t", clock=FakeClock())
    files.append = Mock(wraps=files.append)
    command = Planning(SimpleNamespace(files=files, stderr=lambda: sys.stderr))
    command.local_now = Mock()
    command.local_now.return_value.astimezone.return_value = datetime(2026, 11, 18, 8, 0, tzinfo=timezone(timedelta(hours=-6)))
    command.plan_record_path = Mock(return_value=str(RECORD))
    return command


def test_appends_exact_line_with_order_and_duplicates(module):
    result = module.record_plan("/w/t", ["b.py", "a.py", "b.py"])

    assert result is True
    assert module.ports.files.read_text(RECORD) == (
        '{"time": "2026-11-18T08:00:00-06:00", '
        '"files": ["b.py", "a.py", "b.py"]}\n'
    )
    module.plan_record_path.assert_called_once_with("/w/t")
    module.ports.files.append.assert_called_once_with(RECORD, module.ports.files.read_text(RECORD))


@pytest.mark.parametrize("failure", ["open", "write"])
def test_oserror_reports_once_and_returns_without_writing(module, capsys, failure):
    error = OSError("disk unavailable")
    if failure == "open":
        module.ports.files.append.side_effect = error
    else:
        module.ports.files.append.side_effect = lambda path, line: module.ports.files.write(path, line)
        module.ports.files.write = Mock(side_effect=error)

    assert module.record_plan("/w/t", ["a.py"]) is False
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "preflight-lookup: plan not recorded at "
        "/w/t/.test-record-preflight-plan.jsonl: disk unavailable\n"
    )
    assert not module.ports.files.exists(RECORD)

import io
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest


@pytest.fixture
def module(load_session_module):
    writer = io.StringIO()
    opened = MagicMock()
    opened.__enter__.return_value = writer
    path = Mock()
    path.open.return_value = opened
    clock = Mock()
    clock.now.return_value.astimezone.return_value = datetime(
        2026, 11, 18, 8, 0, tzinfo=timezone(timedelta(hours=-6)),
    )
    module = load_session_module("record_plan", SimpleNamespace(
        Path=Mock(return_value=path),
        datetime=clock,
        plan_record_path=Mock(return_value="/w/t/.test-record-preflight-plan.jsonl"),
    ))
    module.writer = writer
    module.path = path
    return module


def test_appends_exact_line_with_order_and_duplicates(module):
    result = module.record_plan("/w/t", ["b.py", "a.py", "b.py"])

    assert result is True
    assert module.writer.getvalue() == (
        '{"time": "2026-11-18T08:00:00-06:00", '
        '"files": ["b.py", "a.py", "b.py"]}\n'
    )
    module.host.plan_record_path.assert_called_once_with("/w/t")
    module.host.Path.assert_called_once_with("/w/t/.test-record-preflight-plan.jsonl")
    module.path.open.assert_called_once_with("a")


def test_repeated_calls_append_lines_in_order(module):
    module.record_plan("/w/t", ["first.py"])
    module.record_plan("/w/t", ["second.py"])

    assert module.writer.getvalue() == (
        '{"time": "2026-11-18T08:00:00-06:00", "files": ["first.py"]}\n'
        '{"time": "2026-11-18T08:00:00-06:00", "files": ["second.py"]}\n'
    )


@pytest.mark.parametrize("failure", ["open", "write"])
def test_oserror_reports_once_and_returns_without_writing(module, capsys, failure):
    if failure == "open":
        module.path.open.side_effect = OSError("disk unavailable")
    else:
        writer = Mock()
        writer.write.side_effect = OSError("disk unavailable")
        module.path.open.return_value.__enter__.return_value = writer

    assert module.record_plan("/w/t", ["a.py"]) is False
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "preflight-lookup: plan not recorded at "
        "/w/t/.test-record-preflight-plan.jsonl: disk unavailable\n"
    )
    assert module.writer.getvalue() == ""

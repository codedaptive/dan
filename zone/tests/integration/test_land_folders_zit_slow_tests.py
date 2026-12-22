# codechi:test zit
"""Unit contracts for G4 slow-test reporting's failures."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import timings
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


def _setup(monkeypatch, flag):
    team = SimpleNamespace(log=Mock())
    results = [{"name": "tests cli (bin)", "outcome": "PASS", "seconds": 960}]
    rows = [{"step": "tests cli (bin)", "result": "pass", "seconds": 960}]
    record = Mock(return_value=rows)
    slow_flag = Mock(return_value=flag)
    jj = SimpleNamespace(resolve_revision=Mock(return_value=("change", "0123456789abcdef")))
    report = Mock()
    request = Mock()
    monkeypatch.setattr(timings, "stage2_record", record)
    monkeypatch.setattr(timings, "slow_tests_flag", slow_flag)
    ports = folder_case(now=lambda: "NOW", report_slow_tests=report)
    ports.history = jj
    monkeypatch.setattr(timings, "slow_squash_request", request)
    return ports, team, results, rows, record, slow_flag, jj, report, request


def test_revision_error_reports_unknown_commit(monkeypatch):
    flag = {"total_s": 960.0, "steps": []}
    ports, team, results, _, _, _, jj, report, request = _setup(monkeypatch, flag)
    jj.resolve_revision.side_effect = OSError("jj unavailable")
    assert timings.zit_slow_tests(ports, team, Path("/unused"), "cli", results) is None
    team.log.assert_called_once_with({"time": "NOW", "zit": "zone/cli", "commit": "unknown", "slow_tests": flag})
    bound = report.call_args.kwargs["request"]
    assert bound.func is request and bound.args == (ports,)
    report.assert_called_once_with(team, flag, "zit zone/cli", "G4",
                                   {"wo": "zone/cli", "stage": "G4", "commit": "unknown"}, request=bound)


def test_unexpected_error_is_logged_and_does_not_raise(monkeypatch):
    ports, team, results, _, record, _, jj, report, _ = _setup(monkeypatch, None)
    record.side_effect = ValueError("bad result")
    assert timings.zit_slow_tests(ports, team, Path("/unused"), "cli", results) is None
    team.log.assert_called_once_with({"time": "NOW", "zit": "zone/cli",
                                      "slow_tests_error": "ValueError: bad result"})
    jj.resolve_revision.assert_not_called()
    report.assert_not_called()


@pytest.mark.parametrize(
    ("seconds", "queue", "expected"),
    [
        pytest.param(2082, {}, None, id="no-queued-no-ran"),
        pytest.param(2082, {"queued": 2079}, None, id="queued-subtracted-under-limit"),
        pytest.param(2000, {"queued": 500}, {"total_s": 1500.0, "steps": [
            {"step": "tests cli (bin)", "run_s": 1500.0, "queued_s": 500.0},
        ]}, id="queued-subtracted-over-limit"),
    ],
)
def test_zit_slow_tests_fallback_queue_wait(seconds, queue, expected):
    report = Mock()
    ports = folder_case(now=lambda: "NOW", report_slow_tests=report)
    ports.history = SimpleNamespace(resolve_revision=Mock(return_value=("change", "0123456789abcdef")))
    team = SimpleNamespace(log=Mock())
    result = {"name": "tests cli (bin)", "outcome": "PASS", "seconds": seconds, **queue}
    timings.zit_slow_tests(ports, team, Path("/unused"), "cli", [result])
    if expected is None:
        report.assert_not_called()
        team.log.assert_not_called()
    else:
        report.assert_called_once()
        flag = report.call_args.args[1]
        assert flag["total_s"] == expected["total_s"]
        assert flag["steps"] == expected["steps"]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, timings, 'now', 'report_slow_tests')

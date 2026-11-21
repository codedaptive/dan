"""Unit contracts for G4 slow-test reporting's failures. A run at or over the limit, its landed.log row and the
follow-up's REQUEST and NOTE texts are zone/tests/integration/test_land_v55_slow_zit.py's, through a real zit."""
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_zit_slow")


def _setup(monkeypatch, flag):
    team = SimpleNamespace(log=Mock())
    results = [{"name": "tests cli (bin)", "outcome": "PASS", "seconds": 960}]
    rows = [{"step": "tests cli (bin)", "result": "pass", "seconds": 960}]
    record = Mock(return_value=rows)
    slow_flag = Mock(return_value=flag)
    jj = SimpleNamespace(resolve_revision=Mock(return_value=("change", "0123456789abcdef")))
    config = Mock(return_value="CONFIG")
    report = Mock()
    request = Mock()
    monkeypatch.setattr(cl, "stage2_record", record)
    monkeypatch.setattr(cl, "slow_tests_flag", slow_flag)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "jj_config", config)
    monkeypatch.setattr(cl, "now", Mock(return_value="NOW"))
    monkeypatch.setattr(cl, "report_slow_tests", report)
    monkeypatch.setattr(cl, "slow_squash_request", request, raising=False)
    return team, results, rows, record, slow_flag, jj, config, report, request


def test_revision_error_reports_unknown_commit(monkeypatch):
    flag = {"total_s": 960.0, "steps": []}
    team, results, _, _, _, jj, _, report, request = _setup(monkeypatch, flag)
    jj.resolve_revision.side_effect = OSError("jj unavailable")
    assert cl.zit_slow_tests(team, Path("/unused"), "cli", results) is None
    team.log.assert_called_once_with({"time": "NOW", "zit": "zone/cli", "commit": "unknown", "slow_tests": flag})
    report.assert_called_once_with(team, flag, "zit zone/cli", "G4",
                                   {"wo": "zone/cli", "stage": "G4", "commit": "unknown"}, request=request)


def test_unexpected_error_is_logged_and_does_not_raise(monkeypatch):
    team, results, _, record, _, jj, _, report, _ = _setup(monkeypatch, None)
    record.side_effect = ValueError("bad result")
    assert cl.zit_slow_tests(team, Path("/unused"), "cli", results) is None
    team.log.assert_called_once_with({"time": "NOW", "zit": "zone/cli",
                                      "slow_tests_error": "ValueError: bad result"})
    jj.resolve_revision.assert_not_called()
    report.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

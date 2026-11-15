"""Unit contracts for G4 slow-test reporting and squash follow-up text."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_v55_zit_slow", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_slow_squash_request_formats_contract_text(monkeypatch):
    team = SimpleNamespace(manifest="team.toml")
    entry = {"id": "slow#3", "zone": "cli",
             "from": {"wo": "zone/cli", "stage": "G4", "commit": "0123456789abcdef"},
             "total_s": 960.0,
             "steps": [{"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 0.0},
                       {"step": "tests cli (zone)", "run_s": 360.0, "queued_s": 0.0}]}
    formatter = Mock(return_value="tests cli (bin) 10.0 min, tests cli (zone) 6.0 min")
    monkeypatch.setattr(cl, "slowest_steps", formatter)
    assert cl.slow_squash_request(team, entry) == (
        "SLOW TESTS FOLLOW-UP slow#3 | zone cli | ran in zone/cli at G4, commit 0123456789 | "
        "tests ran 16.0 min of run time (R-35 limit 15) | slowest: tests cli (bin) 10.0 min, "
        "tests cli (zone) 6.0 min. Route it as a work order: find why these tests take that long "
        "and write it up in a report; the team's designer reviews it and takes it to Bob if it "
        "needs a rule change. Land it in the zone's next squash, codeteam-land team.toml squash "
        "cli --fixes slow#3, whose publish closes the follow-up. Nothing is held.")
    # The formatter gets the entry's steps once, in their recorded order (slowest first), not a reordering of them.
    formatter.assert_called_once_with([{"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 0.0},
                                       {"step": "tests cli (zone)", "run_s": 360.0, "queued_s": 0.0}])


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


def test_no_flag_skips_revision_logging_and_reporting(monkeypatch):
    team, results, rows, record, slow_flag, jj, config, report, _ = _setup(monkeypatch, None)
    assert cl.zit_slow_tests(team, Path("/unused"), "cli", results) is None
    record.assert_called_once_with(results)
    slow_flag.assert_called_once_with(rows)
    jj.resolve_revision.assert_not_called()
    config.assert_not_called()
    team.log.assert_not_called()
    report.assert_not_called()


def test_flag_logs_and_reports_g4_source(monkeypatch):
    flag = {"total_s": 960.0, "steps": []}
    team, results, rows, record, slow_flag, jj, config, report, request = _setup(monkeypatch, flag)
    folder = Path("/unused")
    assert cl.zit_slow_tests(team, folder, "cli", results) is None
    record.assert_called_once_with(results)
    slow_flag.assert_called_once_with(rows)
    config.assert_called_once_with(team)
    jj.resolve_revision.assert_called_once_with(folder, "@-", config="CONFIG")
    team.log.assert_called_once_with({"time": "NOW", "zit": "zone/cli", "commit": "0123456789abcdef",
                                      "slow_tests": flag})
    report.assert_called_once_with(team, flag, "zit zone/cli", "G4",
                                   {"wo": "zone/cli", "stage": "G4", "commit": "0123456789abcdef"},
                                   request=request)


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

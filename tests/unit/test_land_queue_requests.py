# codechi:test zit
"""Slow follow-up requests name the receiving zone."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.queue import followups
from dan.landing.queue.followups import report_slow_tests
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports


def team():
    return SimpleNamespace(dir=Path("/unused"), manifest="team.toml", m={}, zones={"cli": ["bin"]},
                           c=lambda key, default: "Orchestrator", notify=Mock(), log=Mock())


def flag():
    return {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 200.0}]}


def test_report_slow_tests_uses_requested_text_for_opened_followup(monkeypatch):
    t = team()
    entry = {"id": "slow#3", "zone": "cli"}
    request = Mock(return_value="TEXT")
    monkeypatch.setattr(followups, "slow_tests_note", Mock(return_value="NOTE TEXT"))
    ports = queue_ports()
    ports.open_slow_followup = Mock(return_value=(entry, True))
    ports.now = lambda: 'NOW'
    ports.slow_followup_request = Mock(side_effect=AssertionError)
    report_slow_tests(t, flag(), 'zit zone/cli', 'G4', {'wo': 'zone/cli'}, request=request, ports=ports)
    request.assert_called_once_with(t, entry)
    assert t.notify.call_args_list == [call("Coordinator-cli", "REQUEST", "TEXT"),
                                       call("Orchestrator", "NOTE", "NOTE TEXT")]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, followups, 'now', 'open_slow_followup', 'slow_followup_request')

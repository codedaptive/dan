# codechi:test zit
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import dan.landing.validation.log as subject
import pytest
from dan.testing.landing_jobs import isolate
from land_review_cases import review_ports  # noqa: F401


def test_skip_writes_pass_and_log_without_notification(ports, tmp_path):
    team = SimpleNamespace(dir=tmp_path, notify=Mock())
    with patch.object(ports, "now", return_value="now"):
        row = subject.skip_validation(ports, team, "C", "P")
    expected = {
        "time": "now",
        "commit": "C",
        "result": "pass",
        "seconds": 0,
        "tests": [],
        "skipped": True,
        "last_pass": "P",
    }
    assert row == expected
    assert json.loads(ports.files.read_text((tmp_path / "validation-results.jsonl"))) == expected
    log = json.loads(ports.files.read_text((tmp_path / "load-failures.jsonl")))
    assert (log["kind"], log["rule"], log["commit"], log["last_pass"]) == ("skipped run", 5, "C", "P")
    assert "SPEC v5.5 validation run step 1, creator #7311" in log["reason"]
    team.notify.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now', 'validation_zone')

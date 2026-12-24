# codechi:test zit
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import dan.landing.validation.log as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize("v55", [False, True])
@pytest.mark.parametrize("lab", [False, True])
def test_skip_writes_pass_and_log_without_notification(ports, tmp_path, v55, lab):
    team = SimpleNamespace(dir=tmp_path, v55=v55, lab=lab, notify=Mock())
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
    if not lab:
        expected["v54"] = True
    assert row == expected
    assert json.loads(ports.files.read_text((tmp_path / "validation-results.jsonl"))) == expected
    log = json.loads(ports.files.read_text((tmp_path / "load-failures.jsonl")))
    assert (log["kind"], log["rule"], log["commit"], log["last_pass"]) == ("skipped run", 5, "C", "P")
    assert "SPEC v5.5 Stage 7 step 1, creator #7311" in log["reason"]
    team.notify.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now', 'validation_zone')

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
@pytest.mark.parametrize("zone,recipient", [("app", "Coord-app"), ("orc", "Skippy")])
def test_third_failure_requests_once_and_fourth_does_not(ports, tmp_path, v55, zone, recipient):
    team = SimpleNamespace(
        dir=tmp_path, v55=v55, notify=Mock(), c=lambda key, default: "Skippy" if key == "orchestrator" else default
    )
    log = tmp_path / "load-failures.jsonl"
    with patch.object(ports, "validation_zone", return_value=zone):
        for count in range(1, 5):
            ports.files.append(log, json.dumps({"kind": "load failure", "test": "test A"}) + "\n")
            assert subject.load_fix_request(ports, team, "test A", "abcdef012345", "now") is (count == 3)
            assert team.notify.call_count == (0 if count < 3 else 1)
    assert team.notify.call_args.args[:2] == (recipient, "REQUEST")
    text = team.notify.call_args.args[2]
    assert text.startswith(f"LOAD-FAILURE test A | zone {zone} |")
    assert "wait on the event" in text
    requests = [
        json.loads(line)
        for line in ports.files.read_text(log).splitlines()
        if json.loads(line)["kind"] == "fix request"
    ]
    assert len(requests) == 1
    assert requests[0]["load_failures"] == 3


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now', 'validation_zone')

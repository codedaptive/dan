# codechi:test zit
"""Unit contracts for validation finding requests."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation.findings import open_validation_finding
from dan.landing.validation import findings as validation_findings
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs


@pytest.fixture
def team():
    return SimpleNamespace(m={}, manifest="<manifest>", zones={"app": ["app"]}, notify=Mock())


@pytest.mark.parametrize("blame, recipient, command", [
    pytest.param(None, "Coordinator-app", "codeteam-land <manifest> squash app --fixes validation#1", id="publisher"),
    pytest.param({"zone": "web", "note": "; bisect points to web", "bisect": {"change": "abc"}},
                 "Coordinator-web", "codeteam-land <manifest> squash web --fixes validation#1", id="blamed-zone"),
])
def test_validation_request_tokens(team, blame, recipient, command):
    ports = validation_inputs(load_findings=lambda *_: [], save_findings=Mock(), published_zone=lambda *_: "app")
    if blame is None:
        open_validation_finding(ports, team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now")
    else:
        open_validation_finding(ports, team, "1234567890abcdef", {"name": "app", "result": "fail"}, "now", blame)
    team.notify.assert_called_once()
    actual_recipient, kind, text = team.notify.call_args.args
    assert (actual_recipient, kind) == (recipient, "REQUEST")
    assert command in text
    if blame is None:
        for token in ("validation#1", "app", "1234567890"):
            assert token in text


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation_findings, 'load_findings', 'published_zone', 'save_findings')

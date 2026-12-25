# codechi:test zit
"""Validation targets the base tip."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation import target
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs


@pytest.fixture
def landing():
    ports = validation_inputs(out=Mock(side_effect=AssertionError("unexpected out call")))
    return SimpleNamespace(ports=ports, team=SimpleNamespace(dir=ports.root, repo=ports.root, m={}))


def test_v55_validation_targets_base_tip(landing, monkeypatch):
    monkeypatch.setattr(landing.ports, "out", lambda repo, *args: "basetip" if args == ("rev-parse", "main") else "landingtip\n")
    assert target.stage6_target(landing.ports, landing.team) == "basetip"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, target, 'out')

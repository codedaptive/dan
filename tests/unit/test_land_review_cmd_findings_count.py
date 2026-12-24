# codechi:test rit
"""Contracts for the findings-count command without the CLI parser."""

from types import SimpleNamespace

import dan.landing.findings.counts as subject
import pytest
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def team(tmp_path):
    return SimpleNamespace(v55=True, dir=tmp_path)


def args(zone=None, until=None, json=False):
    return SimpleNamespace(zone=zone, until=until, json=json)


def test_invalid_until_exits_with_value(ports, team, capsys):
    with pytest.raises(SystemExit):
        subject.cmd_findings_count(ports, team, args(until="not-a-time"))
    stderr = capsys.readouterr().err
    assert "findings-count: --until" in stderr
    assert "not-a-time" in stderr

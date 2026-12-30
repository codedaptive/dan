# codechi:test rit
"""Rule 12 notification examples for the shared security router."""

from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.routing as subject
import pytest


def team():
    return SimpleNamespace(
        manifest="team.toml", m={"assistants": [{"name": "Designer-Dan", "role": "designer"}]},
        c=lambda key, default: "Skippy" if key == "orchestrator" else default, notify=Mock()
    )


@pytest.mark.parametrize(
    "finding, source, command, tokens",
    [
        pytest.param(
            {"id": "feat#1", "zone": "app", "where": "a.py:3", "severity": 2, "what": "leak", "by": "Perkins"},
            "work orders W1",
            "codeteam-land team.toml land <wo> --fixes feat#1",
            ["feat#1", "app", "W1", "sev 2", "a.py:3", "leak", "Perkins"],
            id="app",
        ),
        pytest.param(
            {"id": "feat#2", "zone": "orc", "where": "b.py:7", "severity": 1, "what": "secret", "by": "Kong"},
            "change abc at 123",
            "codeteam-land team.toml squash orc --fixes feat#2",
            ["feat#2", "orc", "abc", "123", "sev 1", "b.py:7", "secret", "Kong"],
            id="orc",
        ),
    ],
)
def test_security_fix_forward_deliveries(finding, source, command, tokens):
    t = team()
    subject.security_fix_forward(t, finding, source, command)
    calls = t.notify.call_args_list
    assert sorted(entry.args[:2] for entry in calls) == [("Designer-Dan", "NOTE"), ("Skippy", "NOTE")]
    designer = next(entry.args[2] for entry in calls if entry.args[0] == "Designer-Dan")
    orc = next(entry.args[2] for entry in calls if entry.args[0] == "Skippy")
    assert designer.startswith(f"FIX-FORWARD {finding['id']}")
    for token in tokens:
        assert token in designer and token in orc
    assert "security" in designer.lower() and "security" in orc.lower()

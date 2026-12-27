# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.tab_of import tab_of
from dan.model.team import Session


@pytest.mark.parametrize(
    "key,kind,expected",
    [
        pytest.param("orc", "staff", "Orc", id="orchestrator"),
        pytest.param("Backporter", "staff", "Orc", id="backporter"),
        pytest.param("Director", "staff", "Leads", id="director"),
        pytest.param("Designer-Dan", "staff", "Leads", id="designer"),
        pytest.param("Kong", "staff", "Staff", id="spec-guard"),
        pytest.param("Nagatha", "staff", "Staff", id="lander"),
        pytest.param("Perkins", "staff", "Staff", id="security-reviewer"),
        pytest.param("Docs", "staff", "Staff", id="docs"),
        pytest.param("shared", "lane", "shared", id="lane"),
    ],
)
def test_tab_of(key, kind, expected):
    manifest = {
        "assistants": [
            {"name": "Backporter", "role": "Backporter"}, {"name": "Director", "agent": "director"},
            {"name": "Designer-Dan", "role": "designer"}, {"name": "Kong", "agent": "spec-guard"},
            {"name": "Nagatha", "agent": "integration-builder"}, {"name": "Perkins", "agent": "security-reviewer"},
            {"name": "Docs", "agent": "docs"},
        ],
        "seats": {"lander": "Nagatha", "security_reviewer": "Perkins"},
    }
    session = Session(key=key, display="Seat Display", kind=kind, agent="seat-agent", cwd=Path("/x"))
    assert tab_of(session, manifest) == expected

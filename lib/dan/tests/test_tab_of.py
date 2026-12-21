# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.tab_of import tab_of
from dan.model.team import Session


@pytest.mark.parametrize(
    "key,kind,assistant,expected",
    [
        ("director-seat", "staff", {"agent": "director"}, "direct"),
        ("designer-seat", "staff", {"role": "designer"}, "direct"),
        ("orc", "staff", {}, "Orc-Dan2x"),
        ("nagatha", "staff", {}, "Orc-Dan2x"),
        ("kong", "staff", {"agent": "spec-guard", "role": "guard"}, "staff"),
        ("shared", "lane", {}, "shared"),
    ],
    ids=["director", "designer", "orc", "lander", "staff", "lane"],
)
def test_tab_of(key, kind, assistant, expected):
    session = Session(key=key, display="Seat Display", kind=kind, agent="seat-agent", cwd=Path("/x"))
    assert tab_of(session, {key: assistant}, "Orc-Dan2x", "nagatha") == expected

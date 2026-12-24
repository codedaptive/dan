# codechi:test zut
import pytest

from dan.landing.shared.seat_recipient import seat_recipient


@pytest.mark.parametrize("manifest,zone,expected", [
    pytest.param({}, "land", "Coordinator-land", id="lane"),
    pytest.param({"seats": {"coordinator": "Coord"}}, "land", "Coord-land", id="lane-seats"),
    pytest.param({}, "orc", "Orchestrator", id="orc-default"),
    pytest.param({"seats": {"orchestrator": "Orc-Dan2x"}}, "orc", "Orc-Dan2x", id="orc-seats"),
    pytest.param({"land": {"orchestrator": "orc"}}, "orc", "Orchestrator", id="orc-land-ignored"),
    pytest.param({}, "docs:some-request", "Docs", id="docs-default"),
    pytest.param({"seats": {"docs": "docs"}}, "docs:some-request", "docs", id="docs-seats"),
    pytest.param({}, "ghost", "Coordinator-ghost", id="unknown"),
])
def test_seat_recipient(manifest, zone, expected):
    assert seat_recipient(manifest, zone) == expected

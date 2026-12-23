# codechi:test zut
import pytest

from dan.manifest.seat_display import seat_display


@pytest.mark.parametrize(
    ("manifest", "key", "lanes", "expected"),
    [
        pytest.param(
            {"product": "dan-2x", "seats": {"orchestrator": "Conductor", "coordinator": "Lead"}},
            "orc", ("alpha",), "Conductor", id="seats-set-orc",
        ),
        pytest.param(
            {"product": "dan-2x", "seats": {"orchestrator": "Conductor", "coordinator": "Lead"}},
            "alpha", ("alpha", "beta"), "Lead-alpha", id="seats-set-lane",
        ),
        pytest.param(
            {"product": "dan-2x", "orc_name": "Orc-Dan2x"},
            "orc", ("shared",), "Orchestrator", id="no-seats-orc",
        ),
        pytest.param(
            {"product": "dan-2x"}, "shared", ("shared", "runtime"), "Coordinator-shared", id="no-seats-lane",
        ),
        pytest.param(
            {"product": "dan-2x", "seats": {"orchestrator": "Orc-Dan2x", "coordinator": "Coord"}},
            "orc", ("shared", "runtime"), "Orc-Dan2x", id="dan-2x-orc",
        ),
        pytest.param(
            {"product": "dan-2x", "seats": {"orchestrator": "Orc-Dan2x", "coordinator": "Coord"}},
            "shared", ("shared", "runtime"), "Coord-shared", id="dan-2x-lane",
        ),
        pytest.param(
            {"product": "dan-2x", "seats": {"orchestrator": ""}},
            "orc", ("shared",), "Orchestrator", id="seats-empty-orc",
        ),
        pytest.param(
            {"product": "dan-2x", "assistants": [{"name": "Designer-Dan"}]},
            "Designer-Dan",
            ("shared",),
            "Designer-Dan",
            id="assistant",
        ),
        pytest.param({"product": "dan-2x"}, "Ghost", ("shared",), "Ghost", id="unknown"),
    ],
)
def test_seat_display(manifest, key, lanes, expected):
    assert seat_display(manifest, key, lanes) == expected

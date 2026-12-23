# codechi:test zut
import pytest

from dan.seat.seat_display import seat_display


@pytest.mark.parametrize(
    ("manifest", "key", "lanes", "expected"),
    [
        pytest.param(
            {"product": "dan-2x", "orc_name": "Orc-Dan2x"}, "orc", ("shared",), "Orc-Dan2x", id="orc-name-set"
        ),
        pytest.param({"product": "dan-2x"}, "orc", ("shared",), "Orc-Dan-2x", id="orc-name-unset"),
        pytest.param({"product": "dan-2x", "orc_name": ""}, "orc", ("shared",), "Orc-Dan-2x", id="orc-name-empty"),
        pytest.param({"product": "dan-2x"}, "shared", ("shared", "runtime"), "Coord-shared", id="lane"),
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

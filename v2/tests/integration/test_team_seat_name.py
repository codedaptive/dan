import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.team.seat_name import seat_name
from conftest import integration_module

pytestmark = integration_module


@pytest.mark.parametrize(
    "manifest, seat, zone, expected",
    [
        ({"seats": {"orchestrator": "Orc-Dan"}}, "orchestrator", None, "Orc-Dan"),
        ({}, "orchestrator", None, "Orchestrator"),
        ({}, "docs", None, "Docs"),
        ({"seats": {"docs": ""}}, "docs", None, "Docs"),
        ({"seats": {"coordinator": "Coord"}}, "coordinator", "loop", "Coord-loop"),
        ({}, "coordinator", "loop", "Coordinator-loop"),
        ({"seats": {"orchestrator": ""}}, "orchestrator", None, "Orchestrator"),
        ({}, "nope", None, None),
    ],
)
def test_seat_name(manifest, seat, zone, expected):
    with pytest.raises(ValueError) if expected is None else nullcontext():
        assert seat_name(manifest, seat, zone) == expected

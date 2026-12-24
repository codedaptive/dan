# codechi:test zut
import pytest

from dan.model.team import Session


@pytest.mark.parametrize("name", ["orc", "Helper", "alpha", "Backporter", "backporter", "Drifter", "unknown"])
def test_seat(external_seat_team, tmp_path, name):
    team = external_seat_team
    seat = team.seat(name)
    if name in ("orc", "Helper", "alpha"):
        assert seat is not None
        assert seat == team.session(name)
    elif name.lower() == "backporter":
        assert seat == Session("Backporter", "Backporter", "staff", "fixture-backporter", tmp_path,
                               tmp_path / "backporter")
        assert team.session(name) is None
    elif name == "Drifter":
        assert seat == Session("Drifter", "Drifter", "staff", "fixture-drifter", tmp_path, None)
        assert team.session(name) is None
    else:
        assert seat is None

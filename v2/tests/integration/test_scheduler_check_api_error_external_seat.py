# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

from dan.scheduler.runtime_check_api_error import check_api_error
from dan.seat.turn_end import TurnEnd


def test_check_api_error_external_seat(external_seat_team):
    screen = Mock(return_value=None)
    owner = SimpleNamespace(team=external_seat_team, screen=screen)
    rec = {"status": "working"}
    check_api_error(owner, "Backporter", rec, TurnEnd(1, "error", "API Error: 529"))
    screen.assert_not_called()
    assert rec == {"status": "working"}

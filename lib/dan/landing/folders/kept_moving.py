import sys
from typing import NoReturn

from dan.landing.folders.join_state import JoinState
from dan.landing.folders.sync_warning import sync_warning
from dan.ports.team import LandingTeam as Team

KEPT_MOVING = 7


def kept_moving(team: Team, rec: dict, state: JoinState, result) -> NoReturn:
    """Exit 7 with the last move checked and its tool-check carried, so the next join needs no rerun."""
    team.save_wo(rec)
    sync_warning(state.wo, result)
    print(f"moved {state.wo}: rebased onto {state.bookmark}; the zone kept moving; its check carried; join again")
    sys.exit(KEPT_MOVING)

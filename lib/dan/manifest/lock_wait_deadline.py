from collections.abc import Mapping

from dan.model.clock import DURATION_BOUND
from dan.model.errors import ManifestError
from dan.model.team import Team


def lock_wait_deadline(team: Team) -> float:
    land = team.get("land", {})
    if not isinstance(land, Mapping):
        raise ManifestError(f"manifest key [land] must be a table, not {type(land).__name__}")
    value = land.get("lock_wait_deadline_s", 1800.0)
    if type(value) not in (int, float):
        raise ManifestError(f"manifest key [land] lock_wait_deadline_s must be a number of seconds, got {value!r}")
    if not value < DURATION_BOUND:
        raise ManifestError(
            f"manifest key [land] lock_wait_deadline_s must be below {DURATION_BOUND} seconds, got {value!r}")
    return float(value)

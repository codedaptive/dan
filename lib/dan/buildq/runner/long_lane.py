from collections.abc import Callable

from dan.buildq.runner.constants import LONG_MAX
from dan.buildq.runner.is_full_prove import is_full_prove


def long_lane(jobs: list[dict], ok: Callable[[dict], bool]) -> dict | None:
    if sum(is_full_prove(j) for j in jobs if j.get("state") == "running") >= LONG_MAX:
        return None
    return min((j for j in jobs if j.get("state") == "queued" and is_full_prove(j) and ok(j)),
               key=lambda j: j.get("submitted") or 0, default=None)

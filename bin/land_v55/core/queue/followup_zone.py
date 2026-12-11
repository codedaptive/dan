# followup_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def followup_zone(team, step: str, own: str | None, changed: Iterable[str]) -> str:
    """The zone that gets a slow landing's follow-up (R-35): the slowest step's zone when it holds a file the landing
    changed, or when the work order's own zone is not known; otherwise the work order's own zone, whose change made
    the landing wide (Bob, Q-slow-owner (b), creator #4612, D548: moot's tooling change reached 39 zones and
    GeniusLocusKit got slow#17 for its own step, which the change never touched). "orc", step_owner's zone for a
    folder no zone owns, holds a changed file that no zone owns."""
    slowest = step_owner(team, step)
    if not own or own == slowest:
        return slowest
    if slowest == "orc":
        held = any(zone_of_file(team, f) is None for f in changed)
    else:
        held = any(in_zone(team, f, slowest) for f in changed)
    return slowest if held else own

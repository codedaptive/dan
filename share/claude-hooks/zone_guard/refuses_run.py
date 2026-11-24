from zone_guard.classify import classify
from zone_guard.guard_allow import guard_allowed


def refuses_run(p):
    """True when the walls refuse a make DIR, test or build in p (resolved) for this lane: classify calls it
    "outside" and the team's allow list does not list it for runs (guard_allow)."""
    return classify(p) == "outside" and not guard_allowed(p, "run")

from dan.hooks.zone_guard.classify import classify
from dan.hooks.zone_guard.guard_allow import guard_allowed


def refuses_run(ctx, p):
    """True when the walls refuse a make DIR, test or build in p (resolved) for this lane: classify calls it
    "outside" and the team's allow list does not list it for runs (guard_allow)."""
    return classify(ctx, p) == "outside" and not guard_allowed(ctx, p, "run")

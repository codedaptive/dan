from dan.hooks.zone_guard.jin_team import PROVE, jin_team


def proving_route(ctx) -> str:
    return PROVE if jin_team(ctx) else "make zone-test-one"

from dan.hooks.zone_guard.jin_team import PROVE, jin_team


def route_for_tests(ctx) -> str:
    return PROVE if jin_team(ctx) else "make zone-test-one"

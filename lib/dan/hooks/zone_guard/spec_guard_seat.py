from dan.hooks.zone_guard.seat_agent import seat_agent


def spec_guard_seat(ctx) -> bool:
    return not ctx.SWT and seat_agent(ctx).lower() == "spec-guard"

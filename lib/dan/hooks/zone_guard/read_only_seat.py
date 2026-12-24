from dan.hooks.zone_guard.seat_agent import seat_agent

READ_ONLY_AGENTS = ("spec-guard", "docs", "docs-review")


def read_only_seat(ctx) -> bool:
    return not ctx.SWT and seat_agent(ctx).lower() in READ_ONLY_AGENTS

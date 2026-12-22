from dan.hooks.zone_guard.manifest_table import manifest_table


def seat_agent(ctx) -> str:
    if not ctx.LANE:
        return ""
    assistants = manifest_table(ctx).get("assistants")
    if not isinstance(assistants, list):
        return ""
    for entry in assistants:
        if isinstance(entry, dict) and entry.get("name") == ctx.LANE:
            agent = entry.get("agent")
            return agent if isinstance(agent, str) else ""
    return ""

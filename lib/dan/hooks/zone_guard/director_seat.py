from dan.hooks.zone_guard.manifest_table import manifest_table


def director_seat(ctx) -> bool:
    if not ctx.LANE:
        return False
    assistants = manifest_table(ctx).get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(entry, dict) and entry.get("name") == ctx.LANE and entry.get("agent") == "director"
        for entry in assistants)

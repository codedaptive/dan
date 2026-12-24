"""Whether this session is the docs seat."""

from dan.hooks.zone_guard.manifest_table import manifest_table


def docs_seat(ctx) -> bool:
    """True for the docs seat without a lane worktree; False otherwise, including when the manifest is missing,
    unreadable, unparsable, nested too deep or not UTF-8, or its assistants are not a list (an entry that is not a
    table never matches)."""
    if not ctx.LANE or ctx.SWT:
        return False
    assistants = manifest_table(ctx).get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(a, dict) and a.get("name") == ctx.LANE and str(a.get("agent", "")).lower() == "docs"
        for a in assistants)

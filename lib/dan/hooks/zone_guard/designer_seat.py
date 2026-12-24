"""Whether this session is a designer."""

from dan.hooks.zone_guard.manifest_table import manifest_table


def designer_seat(ctx) -> bool:
    """True for a designer without a lane worktree; False otherwise, including when the manifest is missing,
    unreadable, unparsable, nested too deep or not UTF-8, or its assistants are not a list (an entry that is not a
    table never matches)."""
    if not ctx.LANE or ctx.SWT:
        return False
    assistants = manifest_table(ctx).get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(a, dict) and a.get("name") == ctx.LANE and str(a.get("role", "")).lower() == "designer"
        for a in assistants)

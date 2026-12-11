"""Whether this session is a designer: its CODETEAM_SESSION names an [[assistants]] entry with role "designer" (any
case) in the team manifest (manifest()), the same rule the v2 loop uses for keep_awake.

LANE is the hook's own environment, so a command's `CODETEAM_SESSION=...` prefix never reaches it.
"""
from zone_guard.config import LANE, SWT
from zone_guard.manifest_table import manifest_table


def designer_seat() -> bool:
    """True for a designer without a lane worktree; False otherwise, including when the manifest is missing,
    unreadable, unparsable, nested too deep or not UTF-8, or its assistants are not a list (an entry that is not a
    table never matches)."""
    if not LANE or SWT:
        return False
    assistants = manifest_table().get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(a, dict) and a.get("name") == LANE and str(a.get("role", "")).lower() == "designer"
        for a in assistants)

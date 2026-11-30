"""Whether this session is a charter seat: the orchestrator or a designer, the sessions the product's charter is
shown to again after a compaction (mode_start).

A designer is a session whose CODETEAM_SESSION names an [[assistants]] entry with role "designer" (any case) in the
team manifest (manifest()), the same rule the v2 loop uses for keep_awake.
"""
from zone_guard.config import LANE, ORC_ZONE, SWT
from zone_guard.manifest_table import manifest_table


def charter_seat() -> bool:
    """True for the orchestrator (ORC_ZONE) or a designer without a lane worktree; False otherwise, including when
    the manifest is missing, unreadable, unparsable, nested too deep or not UTF-8, or its assistants are not a list
    (an entry that is not a table never matches)."""
    if ORC_ZONE:
        return True
    if not LANE or SWT:
        return False
    assistants = manifest_table().get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(a, dict) and a.get("name") == LANE and str(a.get("role", "")).lower() == "designer"
        for a in assistants)

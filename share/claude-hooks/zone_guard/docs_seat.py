"""Whether this session is the docs seat: its CODETEAM_SESSION names an [[assistants]] entry whose agent is "docs"
(any case) in the team manifest (manifest()), as SPEC v5.5 §26 step 2 names the seat.
Nothing else names the docs seat: neither [seats] nor an entry's role is read.

LANE is the hook's own environment, so a command's `CODETEAM_SESSION=...` prefix never reaches it.
"""
from zone_guard.config import LANE, SWT
from zone_guard.manifest_table import manifest_table


def docs_seat() -> bool:
    """True for the docs seat without a lane worktree; False otherwise, including when the manifest is missing,
    unreadable, unparsable, nested too deep or not UTF-8, or its assistants are not a list (an entry that is not a
    table never matches)."""
    if not LANE or SWT:
        return False
    assistants = manifest_table().get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(a, dict) and a.get("name") == LANE and str(a.get("agent", "")).lower() == "docs"
        for a in assistants)

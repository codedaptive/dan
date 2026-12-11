import os

from zone_guard.config import LANE, SWT


def staff_session():
    """An orchestrator, designer or guard session codeteam started (no lane worktree): it gets the compaction
    prompt and the /compact after its handoff too (Bob, 2026-11-04: every agent refocuses before compacting),
    and the start hook (the charter after a compaction, for the orchestrator and designer)."""
    return bool(LANE) and not SWT and bool(os.environ.get("CODETEAM_MANIFEST"))

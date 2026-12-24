from dan.paths.env_name import env_name


def staff_session(ctx):
    """An orchestrator, designer or guard session codeteam started (no lane worktree): it gets the compaction
    prompt and the /compact after its handoff too (Bob, 2026-11-04: every agent refocuses before compacting),
    and the start hook (the charter after a compaction, for the orchestrator and designer)."""
    return bool(ctx.LANE) and not ctx.SWT and bool(ctx.env.get(env_name("CODETEAM_MANIFEST")))

"""ccwuji_snapshot: start Wuji's snapshot of the lane's request or attempt folder the session works in, detached.

The Stop and SubagentStop hooks call it (mode_stop, mode_subagent_stop) so a turn's unsaved edits are kept in Wuji's
snapshot refs. Claude Code gives the hook 15 s and the turn waits on it, while a snapshot of a big tree can take
longer: so the run is started in its own session with no pipes and never waited for; ccwuji-snapshot-run.py beside the
hooks runs it and logs a failure. A zone folder is skipped: Wuji refuses a snapshot there.
Stdlib only.
"""
from pathlib import Path


from dan.hooks.zone_guard.wuji_folder import wuji_folder


def ccwuji_snapshot(ctx, cwd: str) -> None:
    """From cwd, walk up to the first folder holding `.git`; when it is this lane's Wuji request or attempt folder,
    start `ccwuji-snapshot-run.py <CCWUJI>` there, detached. Never raises and never waits: the Stop and SubagentStop
    hooks must not fail or stall on a snapshot."""
    try:
        folder = next((p for p in (Path(cwd), *Path(cwd).parents) if ctx.ports.files.exists(p / '.git')), None)
        if folder is None or wuji_folder(ctx, folder) not in ("request", "attempt"):
            return
        runner = ctx.root / "share/claude-hooks/ccwuji-snapshot-run.py"
        ctx.ports.proc.spawn_detached([ctx.python, str(runner), ctx.CCWUJI], cwd=str(folder))
    except Exception:   # any failure: a snapshot never breaks the Stop hook
        return

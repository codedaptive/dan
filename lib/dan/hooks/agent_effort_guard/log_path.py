from pathlib import Path

from dan.hooks.agent_effort_guard.config import LOG_SUFFIX


def log_path(ctx):
    home = ctx.env.get("CODETEAM_HOME")
    return (ctx.expanded(Path(home)) if home else ctx.root) / LOG_SUFFIX

from pathlib import Path

from dan.hooks.agent_effort_guard.config import LOG_SUFFIX
from dan.paths.env_name import env_name


def log_path(ctx):
    home = ctx.env.get(env_name("CODETEAM_HOME"))
    return (ctx.expanded(Path(home)) if home else ctx.root) / LOG_SUFFIX

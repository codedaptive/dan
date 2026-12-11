# git: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def git(cwd, *args, check=True, env=None):
    """Identify the landing tool to ref hooks, including ref writes in migration commands."""
    return run(cwd, "git", *args, check=check, env=dict(os.environ if env is None else env, **{LAND_TOOL_ENV: "1"}))

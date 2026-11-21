"""_git: one git command with JJ_CONFIG set, for codeteam_jj._git."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _git(args, cwd, config, run):
    """Run one git command with JJ_CONFIG set and the same errors as a jj command; XDG_CONFIG_HOME passes through."""
    return host._run((host.GIT,), args, cwd, config, run)

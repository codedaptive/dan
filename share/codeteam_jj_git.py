"""_git: one git command, for codeteam_jj._git."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _git(args, cwd, config=None, run=None):
    """Run one git command with the same environment and errors as a jj command."""
    return host._run((host.GIT,), args, cwd, config, run)

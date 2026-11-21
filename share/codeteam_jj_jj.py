"""_jj: one jj command, run with the team's config and no editor, for codeteam_jj._jj."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _jj(args, cwd, config, run):
    """Run one jj command; every jj call in this module goes through here."""
    return host._run((host.JJ, *host.NO_EDITOR), args, cwd, config, run, config_home=True)

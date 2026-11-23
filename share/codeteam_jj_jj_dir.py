"""_jj_dir: a repository's state folder (.jj, or .git under history "mr"), refusing one that is missing, for
codeteam_jj._jj_dir."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _jj_dir(repo):
    name = host.STATE_FOLDER[host.history()]
    state = host.Path(repo) / name
    if not state.is_dir():
        raise host.JjError(f"no {name.lstrip('.')} repository at {repo}")
    return state

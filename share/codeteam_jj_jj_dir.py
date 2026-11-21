"""_jj_dir: a repository's .jj folder, refusing a folder that is not a jj repository, for codeteam_jj._jj_dir."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _jj_dir(repo):
    jj_dir = host.Path(repo) / ".jj"
    if not jj_dir.is_dir():
        raise host.JjError(f"no jj repository at {repo}")
    return jj_dir

from provenance_hook.running_commit import running_commit


def is_commit(cmd):
    """True when the shell runs a `git commit` in cmd (RUNS), however the git options before it are written."""
    return running_commit(cmd) is not None

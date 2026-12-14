from dan.hooks.provenance.running_commit import running_commit


def is_commit(cmd):
    """True when the shell runs a `git commit` in cmd (running_commit._RUNS), however the git options before it are written."""
    return running_commit(cmd) is not None

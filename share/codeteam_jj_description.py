"""description: a revision's whole message, for codeteam_jj.description."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def description(folder, revision, *, config=None, run=None) -> str:
    """Return revision's whole message as `git log -1 --format=%B <revision>` prints it. A failing git raises
    JjError."""
    return host._git(["log", "-1", "--format=%B", revision], folder, config, run).stdout

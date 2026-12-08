"""description: a revision's whole message, for codeteam_jj.description."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def description(folder, revision, *, config, run=None) -> str:
    """Return revision's whole message as the reader prints it: `jj log -r <revision> --no-graph -T description`, or
    under history "ccwuji" `git log -1 --format=%B <revision>`. A failing jj or git raises JjError."""
    if host.history() == "ccwuji":
        return host._git(["log", "-1", "--format=%B", revision], folder, config, run).stdout
    host.require_version(folder, config=config, run=run)
    return host._jj(["log", "-r", revision, "--no-graph", "-T", "description"], folder, config, run).stdout

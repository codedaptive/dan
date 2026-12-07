"""visible_commits: refuse any given commit jj keeps hidden, for codeteam_jj.visible_commits."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# One row per commit jj knows: its ID, whether it is hidden, and its change.
_ROWS = 'commit_id ++ " " ++ hidden ++ " " ++ change_id ++ "\\n"'


def visible_commits(folder, commits, *, config, run=None) -> None:
    """Raise JjError naming each given commit that is hidden (rewritten or abandoned) and its change's current commit
    or commits, or saying the change has none; pass when every given commit is visible.

    A hidden commit given by ID to `jj new` comes back visible: a divergent copy when its change has another visible
    commit, else the change's only copy; so a caller checks the IDs it holds first. Writes nothing: the reads take
    --ignore-working-copy, so jj records no operation. A commit jj does not know has no row and is left to the jj
    command that uses it. Under history "ccwuji" a commit is never hidden, so it passes with no call."""
    if not commits or host.history() == "ccwuji":
        return
    host.require_version(folder, config=config, run=run)
    revset = " | ".join(f"present({commit})" for commit in commits)
    rows = [line.split() for line in _read(folder, revset, _ROWS, config, run).splitlines() if line.strip()]
    hidden = [f"commit {commit} is hidden; its change {change} is now {_current(folder, change, config, run)}"
              for commit, flag, change in rows if flag == "true"]
    if hidden:
        raise host.JjError("; ".join(hidden))


def _current(folder, change, config, run):
    current = _read(folder, f"change_id({change})", host._LIST_COMMITS, config, run).split()
    return ", ".join(current) if current else "gone (no visible commit)"


def _read(folder, revset, template, config, run):
    return host._jj(["log", "--ignore-working-copy", "--no-graph", "-r", revset, "-T", template], folder, config,
                    run).stdout

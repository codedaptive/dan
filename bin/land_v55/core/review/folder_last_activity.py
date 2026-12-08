# folder_last_activity: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def folder_last_activity(tree: Path, config: Path, *, exact: bool = False) -> float | None:
    """Epoch seconds of a request or zone folder's newest commit or edit: the newer of git's reading
    (git_last_activity) and jj's `@`, or None when neither can say. Under ccwuji there is no jj, and git's reading is
    the answer. With exact, it is None whenever git gives no reading, jj ignored: a listing past 5000 changed paths
    (git_last_activity's exact), or a folder git cannot read, whose unsnapshotted edits nothing sees. Writes nothing."""
    git_last = git_last_activity(tree, exact=exact)[0]
    if (exact and git_last is None) or codeteam_jj.history() == "ccwuji":
        return git_last
    return max((t for t in (git_last, _folder_last_activity_jj(tree, config)) if t is not None), default=None)


def _folder_last_activity_jj(tree, config):
    """Epoch seconds of the folder's `@` committer time, or None when jj cannot say."""
    # --ignore-working-copy: an hourly housekeeping pass must not snapshot a lead's working copy (that would
    # auto-track unignored build output into the lead's change, walk the tree as in problem 27, and fail on a stale
    # workspace). The edits jj has not snapshotted are covered by git's reading where git can read the folder (up to
    # its first 5000 changed paths); where it cannot, such a folder can look older than it is.
    try:
        out = codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", "@",
                               "-T", 'committer.timestamp().format("%s")'], tree, config, None).stdout
    except codeteam_jj.JjError:
        return None
    return float(out.strip() or 0)

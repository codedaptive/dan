# folder_last_activity: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def folder_last_activity(tree: Path, config: Path) -> float | None:
    """Epoch seconds of a jj folder's (a request or zone folder's) newest commit or edit: the newer of git's reading
    (git_last_activity) and jj's `@`, or None when neither can say. Writes nothing."""
    return max((t for t in (git_last_activity(tree)[0], _folder_last_activity_jj(tree, config)) if t is not None),
               default=None)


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

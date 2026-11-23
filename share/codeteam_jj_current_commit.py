"""current_commit: a change's full ID and its one visible commit, from a change ID or any commit ID of it, for
codeteam_jj.current_commit."""

import re

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# jj writes change IDs in the letters k-z and commit IDs in hex, so the two never overlap.
_CHANGE_ID = re.compile(r"[k-z]+")
_COMMIT_ID = re.compile(r"[0-9a-f]+")


def current_commit(repo, revision, *, config, run=None, retry="fix-folder") -> tuple[str, str]:
    """Return (change, commit): the full change ID revision names (a change ID or a prefix of one, or a commit ID of
    the change, hidden or not) and the change's one visible commit. Refuses with ValueError a revision that is
    neither ID, before any jj call; with JjError a change with no visible commit; with Divergent, naming retry as the
    command to run again, a change with more than one.

    Under history "mr" git and mr's squash refs answer it (_mr_commit): a change ID names the squash at
    refs/mortar/squash/* carrying it, a commit ID that commit, whose Mortar-Change-Id (or its own ID when it carries
    none) is the change; JjError when nothing matches, and never Divergent."""
    is_change = _CHANGE_ID.fullmatch(revision)
    if not is_change and not _COMMIT_ID.fullmatch(revision):
        raise ValueError(f"{revision!r} is neither a change ID nor a commit ID")
    if host.history() == "mr":
        return host._mr_commit(repo, revision, config, run)
    host._jj_dir(repo)
    host.require_version(repo, config=config, run=run)
    # jj log reads a hidden commit by its ID too, so an old commit of a moved change still names its change.
    named = revision if is_change else host._log(repo, revision, 'change_id ++ "\\n"', config, run).strip()
    # Change and commit together: a prefix of the change ID comes back as the full one.
    rows = [line.split() for line in
            host._log(repo, f"change_id({named})", 'change_id ++ " " ++ commit_id ++ "\\n"', config, run).splitlines()
            if line.strip()]
    if not rows:
        raise host.JjError(f"change {named} has no visible commit")
    if len(rows) > 1:
        raise host.Divergent(rows[0][0], [commit for _, commit in rows], retry=retry)
    return rows[0][0], rows[0][1]

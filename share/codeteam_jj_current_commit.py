"""current_commit: a change's full ID and its commit, from a change ID or any commit ID of it, for
codeteam_jj.current_commit."""

import re

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_COMMIT_ID = re.compile(r"[0-9a-f]+")


def current_commit(repo, revision, *, config, run=None, retry="fix-folder") -> tuple[str, str]:
    """Return (change, commit) for revision, a change ID (or a prefix of one) or a commit ID. Refuses with ValueError
    a revision that is neither ID, before any call.

    git and ccwuji's squash refs answer it (_ccwuji_commit): a change ID names the squash at refs/wuji/squash/*
    carrying it, a commit ID that commit, whose Wuji-Change-Id (or its own ID when it carries none) is the change;
    JjError when nothing matches. It never raises Divergent, so retry, the command a Divergent would name, is not
    used."""
    if not host._CHANGE_ID.fullmatch(revision) and not _COMMIT_ID.fullmatch(revision):
        raise ValueError(f"{revision!r} is neither a change ID nor a commit ID")
    return host._ccwuji_commit(repo, revision, config, run)

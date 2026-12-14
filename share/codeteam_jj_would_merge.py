"""would_merge: whether a squash merges onto integration and its conflicts, for codeteam_jj.would_merge."""

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def would_merge(cwd, integration, squash, message, *, run=None, partners=()) -> host.MergeCheck:
    """Report whether the squash, with each partner in order, merges onto integration and, if not, the conflicted
    paths; moves no branch.

    `ccwuji would-merge <squash> --with <partner>...` in cwd answers against the integration branch ccwuji is
    configured with (each a full commit ID or a change ID); integration and message are not used. Its `conflict`
    refusal gives the conflicted files, whichever step of the merge conflicted, and any other refusal raises
    JjError."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    withs = [word for partner in partners for word in ("--with", partner)]
    try:
        host.codeteam_ccwuji(["would-merge", squash, *withs], cwd, run=run)
    except host.JjError as error:
        # ccwuji answers a conflict as a refusal (ok false, exit 1) that lists the files and the step that conflicted.
        if error.answer is None or error.answer.get("outcome") != Refusal.CONFLICT:
            raise
        return host.MergeCheck(False, tuple(error.answer["files"]))
    return host.MergeCheck(True, ())

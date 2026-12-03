"""would_merge: whether a squash merges onto integration and its conflicts, for codeteam_jj.would_merge."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def would_merge(cwd, integration, squash, message, *, config, run=None) -> host.MergeCheck:
    """Report whether the squash merges onto integration and, if not, its conflicted paths; moves no bookmark or branch.

    With jj, a throwaway merge commit with the message is made and abandoned. A squash given as a hidden commit ID
    (one since rewritten or abandoned) raises JjError from visible_commits, which checks the jj version, before any
    write, since `jj new` would make it visible again. Under history "mr", `mr would-merge <squash>` in cwd answers against the integration branch mr is
    configured with (squash is a full commit ID or a change ID); integration and message are not used, its `conflict`
    refusal gives the conflicted files, and any other refusal raises JjError."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    if host.history() == "mr":
        return _mr_would_merge(cwd, squash, config, run)
    host.visible_commits(cwd, [squash], config=config, run=run)
    merge = host._created(host._jj(["new", integration, squash, "--no-edit", "-m", message], cwd, config, run))
    try:
        word = host._log(cwd, merge, 'if(conflict, "conflicted", "clean") ++ "\\n"', config, run).strip()
        if word == "clean":
            return host.MergeCheck(True, ())
        if word == "conflicted":
            return host.MergeCheck(False, host._conflicted_paths(cwd, merge, config, run))
        raise host.JjError(f"cannot read the merge's state from {word!r}")
    finally:
        host._jj(["abandon", merge], cwd, config, run)


def _mr_would_merge(cwd, squash, config, run):
    try:
        host.codeteam_mr(["would-merge", squash], cwd, config=config, run=run)
    except host.JjError as error:
        # mr answers a conflict as a refusal (ok false, exit 2) that lists the files.
        if error.answer is None or error.answer.get("outcome") != "conflict":
            raise
        return host.MergeCheck(False, tuple(error.answer["files"]))
    return host.MergeCheck(True, ())

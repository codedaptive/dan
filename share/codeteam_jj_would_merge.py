"""would_merge: a throwaway merge of a squash onto integration and its conflicts, for codeteam_jj.would_merge."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def would_merge(cwd, integration, squash, message, *, config, run=None) -> host.MergeCheck:
    """Try the squash onto integration in a throwaway merge commit and report its conflicts; moves no bookmark."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    host.require_version(cwd, config=config, run=run)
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

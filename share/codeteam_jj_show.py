"""show: a change's diff, or what changed since an approved commit, for codeteam_jj.show."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def show(cwd, change_id, *, config, approved=None, run=None) -> str:
    """Return the change's diff, or with approved only what changed since that commit (SPEC v5.5 §7.4).

    Under history "ccwuji" the change's commit comes from _ccwuji_commit: its diff is `git show <commit>`, and what
    changed since approved is the range-diff lines of `ccwuji rereview <approved> <commit>`, one per line."""
    if not change_id:
        raise ValueError("a change ID is required")
    if host.history() == "ccwuji":
        commit = host._ccwuji_commit(cwd, change_id, config, run)[1]
        if approved is None:
            return host._git(["show", commit], cwd, config, run).stdout
        return "\n".join(host.codeteam_ccwuji(["rereview", approved, commit], cwd, config=config, run=run)["lines"])
    host.require_version(cwd, config=config, run=run)
    args = ["show", change_id] if approved is None else ["interdiff", "--from", approved, "--to", change_id]
    return host._jj(args, cwd, config, run).stdout

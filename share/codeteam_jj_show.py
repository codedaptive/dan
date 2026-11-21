"""show: a change's diff, or what changed since an approved commit, for codeteam_jj.show."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def show(cwd, change_id, *, config, approved=None, run=None) -> str:
    """Return the change's diff, or with approved only what changed since that commit (SPEC v5.5 §7.4)."""
    if not change_id:
        raise ValueError("a change ID is required")
    host.require_version(cwd, config=config, run=run)
    args = ["show", change_id] if approved is None else ["interdiff", "--from", approved, "--to", change_id]
    return host._jj(args, cwd, config, run).stdout

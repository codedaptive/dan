"""unchanged_since: whether a change holds the same diff as its approved commit, for codeteam_jj.unchanged_since."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def unchanged_since(cwd, change_id, approved, *, config, run=None) -> bool:
    """True if the change holds the same diff as the approved commit, so its approval stands (settled S-3)."""
    if not change_id:
        raise ValueError("a change ID is required")
    if not approved:
        raise ValueError("an approved commit ID is required")
    host.require_version(cwd, config=config, run=run)
    return host._jj(["interdiff", "--from", approved, "--to", change_id], cwd, config, run).stdout.strip() == ""

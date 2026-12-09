"""squash_recorded: the change ID in a zone's squash record, or None, for codeteam_jj.squash_recorded."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def squash_recorded(repo, zone) -> str | None:
    """Return the change ID in the zone's S-2 squash record, or None when there is no record or it is blank.

    The record is the one squash writes: the zone's last squash while it is out or already published, unlike
    squash_out, which answers None once it is published; a withdraw clears the record, so a withdrawn squash reads
    None. zone is the zone bookmark name, as for squash_out. Reads
    the record file only, with no lock; for a git worktree (`.git` a file) it first runs one `git rev-parse` to find
    the common git folder. The record is codeteam-squash-<zone, quoted> in the state folder
    (`.git`, or a worktree's main repository's common git folder; ccwuji's squash writes there too), not refs/wuji/squash.
    """
    return host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone)) or None

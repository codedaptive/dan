# recheck_ready: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_ready(team: Team) -> list[dict] | None:
    """The rows the next recheck runs (recheck_batch: a pending move row alone, else every pending row at or behind
    the newest pending landing commit on git's history), or None when nothing is pending or the runner must wait."""
    if halted(team) or runner_unmoved(team, "recheck-run"):
        return None
    rows = read_recheck(team)
    if pending_recheck(rows) is None:
        return None
    batch = recheck_batch(rows, lambda newest, M: git(team.repo, "merge-base", "--is-ancestor", M, newest,
                                                      check=False).returncode == 0)
    return [rows[i] for i in batch] or None

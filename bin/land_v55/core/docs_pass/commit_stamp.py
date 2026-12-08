# commit_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def commit_stamp(team: Team, wo: str, h: str, take: list[dict], base_hash: str) -> str | None:
    """The stamp commit in a work order of its own. A failure retires that work order (the next promotion cuts a
    fresh one; the rows stay owed) and raises StampFailed with the step's own output. This is the v5.4 promotion path;
    v5.5 stamps in the landing (stamp_in_landing, history "ccwuji") or at G8 (stamp_after_publish, history jj)."""
    wo_cut_git(team, "orc", wo, staff_as_orc=True)
    try:
        return write_stamp_commit(team, wo, h, take, base_hash)
    except BaseException:
        try:
            cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="stamp failed"))
        except BaseException:           # the stamp's own failure is the one to report
            pass
        raise

"""_restore_zone: put a zone whose rebase settled conflicted back on its own commits, for codeteam_jj._restore_zone."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# One "commit change" line per commit; _move_zone reads the moved set with it before the rebase, for `before`, and _restore_zone after it.
_COMMIT_CHANGE = 'commit_id ++ " " ++ change_id ++ "\\n"'


def _restore_zone(folder, zone, work, before, conflicts, config, run):
    # before is (the zone bookmark's commit, @'s commit, {change ID: commit ID} of the moved set), read before the
    # rebase. Returns conflicts keyed by those original commits. The restore goes by commit IDs, not `jj op restore`:
    # every lane's jj operations share one op log, so restoring an earlier operation would undo other lanes' work.
    zone_commit, at_commit, originals = before
    rewritten = dict(line.split() for line in
                     host._log(folder, f"roots({work})::", _COMMIT_CHANGE, config, run).splitlines() if line.strip())
    host._jj(["bookmark", "set", zone, "-r", zone_commit, "--allow-backwards"], folder, config, run)
    host._jj(["edit", at_commit], folder, config, run)
    host._jj(["abandon", " | ".join(rewritten)], folder, config, run)
    return {originals[rewritten[commit]]: paths for commit, paths in conflicts.items()}

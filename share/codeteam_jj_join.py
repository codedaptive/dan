"""join: bring a request's commits onto its zone, for codeteam_jj.join.

Two forms. The default joins a lone request: rebase it if the zone moved, else move the zone bookmark to it. The
source form joins a landing set member (SPEC v5.5 §17 step 3): its tree sits on a merge with its partner zones, so
`request..zone` can be empty and `rebase -b` would carry the partners' commits onto the zone too. It always rebases
the request's commits from `source` on with `rebase -s` and never moves the bookmark; the caller moves it once G1
passes on the merge of the zone's new tip with its partners' newest commits that follows the rebase."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def join(repo, request_folder, request, zone, *, config, run=None, lock=None, source=None) -> host.JoinResult:
    """Bring a request's commits onto its zone (SPEC v5.5 §5.2, §5.3), under the zone's ZIT lock.

    source None: rebase if the zone moved ("moved"), else "conflicted" or move the zone bookmark ("joined").
    source given (the request's first commit): rebase from it onto the zone with -s and return "moved" with the
    conflicts ({} when clean); the bookmark stays, for the caller to move
    after G1 passes on the partner merge that follows (§17 step 3)."""
    if not request:
        raise ValueError("a request revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    host._jj_dir(repo)
    host.require_version(request_folder, config=config, run=run)
    with host.zit_lock(repo, zone, lock=lock):
        moved = source is not None or bool(
            host._log(request_folder, f"{request}..{zone}", host._LIST_COMMITS, config, run).strip())
        if moved:
            rebase = ["-s", source] if source is not None else ["-b", request]
            host._jj(["rebase", *rebase, "-o", zone], request_folder, config, run)
        scan = host._log(request_folder, f"{zone}..{request}", 'if(conflict, commit_id ++ "\\n")', config, run)
        conflicts = {commit: host._conflicted_paths(request_folder, commit, config, run)
                     for commit in scan.split()}
        if moved:
            # The request now sits on commits its tests never saw: G1 runs again before the join (§5.2).
            return host.JoinResult("moved", conflicts)
        if conflicts:
            return host.JoinResult("conflicted", conflicts)
        # The request descends from the zone here, so the move is forward and needs no --allow-backwards.
        host._jj(["bookmark", "move", zone, "--to", request], request_folder, config, run)
        return host.JoinResult("joined", {})

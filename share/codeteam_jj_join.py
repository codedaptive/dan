"""join: bring a request's commits onto its zone, for codeteam_jj.join."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def join(repo, request_folder, request, zone, *, config, run=None, lock=None) -> host.JoinResult:
    """Bring a request's commits onto its zone: rebase if the zone moved, else move the zone bookmark (SPEC v5.5 §5.2, §5.3)."""
    if not request:
        raise ValueError("a request revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    host._jj_dir(repo)
    host.require_version(request_folder, config=config, run=run)
    with host.zit_lock(repo, zone, lock=lock):
        moved = bool(host._log(request_folder, f"{request}..{zone}", host._LIST_COMMITS, config, run).strip())
        if moved:
            host._jj(["rebase", "-b", request, "-o", zone], request_folder, config, run)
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

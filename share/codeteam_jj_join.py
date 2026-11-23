"""join: bring a request's commits onto its zone, for codeteam_jj.join.

Two forms. The default joins a lone request: rebase it if the zone moved, else move the zone bookmark to it. The
source form joins a landing set member (SPEC v5.5 §17 step 3): its tree sits on a merge with its partner zones, so
`request..zone` can be empty and `rebase -b` would carry the partners' commits onto the zone too. It always rebases
the request's commits from `source` on with `rebase -s` and never moves the bookmark; the caller moves it once G1
passes on the merge of the zone's new tip with its partners' newest commits that follows the rebase. Under history
"mr" only the default form exists: the source form raises JjError."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def join(repo, request_folder, request, zone, *, config, run=None, lock=None, source=None) -> host.JoinResult:
    """Bring a request's commits onto its zone (SPEC v5.5 §5.2, §5.3), under the zone's ZIT lock.

    source None: rebase if the zone moved ("moved"), else "conflicted" or move the zone bookmark ("joined").
    source given (the request's first commit): rebase from it onto the zone with -s and return "moved" with the
    conflicts ({} when clean); the bookmark stays, for the caller to move
    after G1 passes on the partner merge that follows (§17 step 3).

    Under history "mr", source None runs `mr join` in request_folder (request is only checked to be non-empty): "joined", "moved" when
    mr rebased the request onto the zone, or "conflicted" with the commit that did not apply and its files. A given
    source raises JjError before any process starts: landing sets wait for Mortar G6/G7."""
    if not request:
        raise ValueError("a request revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if host.history() == "mr":
        if source is not None:
            raise host.JjError(f"join {zone} from {source}: landing sets wait for Mortar G6/G7")
        return _mr_join(repo, request_folder, zone, config, run, lock)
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


def _mr_join(repo, request_folder, zone, config, run, lock):
    with host.zit_lock(repo, zone, lock=lock):
        try:
            # join is the request's own verb: mr takes no --actor on it.
            answer = host.codeteam_mr(["join"], request_folder, config=config, actor=None, run=run)
        except host.JjError as error:
            if error.answer is None or error.answer.get("outcome") != "conflicted":
                raise
            return host.JoinResult("conflicted", {error.answer["commit"]: tuple(error.answer["files"])})
    # "rebased": the request now sits on zone commits its tests never saw, as jj's "moved" (§5.2); every other
    # outcome mr answers ok leaves the request in the zone.
    return host.JoinResult("moved" if answer["outcome"] == "rebased" else "joined", {})

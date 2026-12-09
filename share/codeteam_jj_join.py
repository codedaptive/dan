"""join: bring a request's commits onto its zone, for codeteam_jj.join.

Two forms. The default joins a lone request: when `zone..request` lists nothing (the zone already holds every commit of
the request) it is "joined" as it stands, with no rebase and no bookmark move, so the bookmark never moves back; else it
rebases the request if the zone moved, else moves the zone bookmark to it. A request opened before a squash, a land
merge or a rebase-join rewrote its zone sits on zone commits the zone already carries in another form: the default form
drops each commit (_squashed_ancestors) that is an exact version the zone carries (held rewritten, or on the zone's
carried list) or was rebased from one with no new content and the same message; an amend of content or message is the
request's own. It rebases the rest onto the zone with `rebase -s` and returns "moved", so no edit is applied twice. The
source form joins a landing set member (SPEC v5.5 §17 step 3): its tree sits on a merge with its partner zones, so
`request..zone` can be empty and `rebase -b` would carry the partners' commits onto the zone too. It always rebases the
request's commits from `source` on that the zone does not hold, with `rebase -s`, and never moves the bookmark; the
caller moves it once G1 passes on the merge of the zone's new tip with each partner's side (its open set-member
folder's last commit, else the partner zone's newest) that follows the rebase. Under history "ccwuji" both forms run
`ccwuji join` in the request's folder, with one `--with <name>` per name in with_, in order; a "joined" answer has
already moved the zone, so a caller keeping SPEC v5.5 §17 step 3 must have G1 passed in the `--with` request folder
(the merge of the zone with its partners) before it calls join. with_ is ccwuji's alone: under history "jj" a
non-empty with_ is refused."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def join(repo, request_folder, request, zone, *, config, run=None, lock=None, source=None,
         with_=()) -> host.JoinResult:
    """Bring a request's commits onto its zone (SPEC v5.5 §5.2, §5.3), under the zone's ZIT lock.

    source None: "joined" at once when the zone already holds every commit of the request (`zone..request` lists
    nothing): no rebase, no bookmark move. Else rebase if the zone moved ("moved"), else "conflicted" or move the zone
    bookmark ("joined"). When the request holds commits the zone already carries (_squashed_ancestors: an exact version
    held rewritten on the zone or on the carried list, or a rebase of one with no new content and the same message),
    those are abandoned unless another working copy sits on them, the rest (an amend of content or message among them)
    are rebased onto the zone with -s, and the result is "moved" with the conflicts.
    source given (the request's first commit): rebase the request's commits from it on that the zone does not hold
    onto the zone with -s and return "moved" with the conflicts ({} when clean); the bookmark stays, for the caller to
    move after G1 passes on the partner merge that follows (§17 step 3).

    Under history "ccwuji", `ccwuji join` runs in request_folder whether or not source is given (request is only
    checked to be non-empty, source is not used), with `--with <name>` for each partner named in with_, in order:
    "joined", "moved" when ccwuji rebased the request onto the zone, or "conflicted" with the commit that did not
    apply and its files, unless only ccjin receipt files conflicted: codeteam_jj.settle_receipts then takes the zone's
    version of each and join answers "moved". zone is the zone's bookmark itself (zone/<name>). After a ccwuji
    answer of ok, not the settled-receipts "moved", the zone folder is reset to its HEAD under the same lock
    (_sync_zone_folder); a failed sync leaves that outcome standing, with warning set to the error's text. "joined"
    has already moved the zone, so the caller must have G1 passed in the `--with`
    request folder (the merge of the zone with its partners) before it calls join (§17 step 3); "moved" moves nothing on the zone. When neither the zone nor a partner moved, ccwuji gives the zone only the request's own
    commits; when one moved, ccwuji replays the request onto a new merge and answers rebased, join returns "moved",
    and the zone takes nothing. join does not judge whether a partner's move touches the member's reach: the caller
    (land) judges reach (SPEC v5.5 §17 step 3) and may call join again at once, and a second join right after a
    "moved" joins the request.

    Under history "jj" a non-empty with_ raises JjError before any process starts; an empty one changes nothing."""
    if not request:
        raise ValueError("a request revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if host.history() == "ccwuji":
        return _ccwuji_join(repo, request_folder, zone, with_, config, run, lock)
    if with_:
        raise host.JjError("join: with_ only under history \"ccwuji\"")
    host._jj_dir(repo)
    host.require_version(request_folder, config=config, run=run)
    with host.zit_lock(repo, zone, lock=lock):
        # A request whose commits are all on the zone is joined as it stands: `rebase -b` onto a descendant does
        # nothing, `request..zone` stays non-empty, and moving the bookmark to the request would move it back. Not
        # `::@ ~ ::zone`: that always holds the folder's empty working copy.
        if source is None and not host._log(
                request_folder, f"{zone}..{request}", host._LIST_COMMITS, config, run).strip():
            return host.JoinResult("joined", {})
        return _jj_join(repo, request_folder, request, zone, config, run, source)


def _jj_join(repo, request_folder, request, zone, config, run, source):
    moved = source is not None or bool(
        host._log(request_folder, f"{request}..{zone}", host._LIST_COMMITS, config, run).strip())
    dropped = [] if source is not None else host._squashed_ancestors(
        repo, request_folder, request, zone, config, run)
    if dropped:
        _drop_squashed(request_folder, zone, "|".join(dropped), config, run)
        moved = True
    elif moved:
        # The source form starts from the request's commits the zone does not hold: a source already in ::zone (the
        # zone tip after a rework joined above a squash) is never a rebase source. Every descendant of the request's
        # first commit moves with it, a folder's working copy on those commits too. jj exits 0 when the set is empty.
        rebase = (["-s", f"roots(({source}:: & ::{request}) ~ ::{zone})"] if source is not None
                  else ["-b", request])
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


def _drop_squashed(request_folder, zone, dropped, config, run):
    # The request's own commits (which sit above the carried ones) and the folder's working copy move; the carried
    # ones stay behind, since replaying them onto the squash would apply their edits twice. The roots are taken over
    # @, the folder's working copy, so a request with no commit of its own still moves: its root is @ itself.
    host._jj(["rebase", "-s", f"roots((::@ ~ ::{zone}) ~ ({dropped}))", "-o", zone],
             request_folder, config, run)
    # An original another open folder still sits on stays until that folder joins.
    host._jj(["abandon", "--retain-bookmarks", f"({dropped}) ~ ::working_copies()"], request_folder, config, run)


def _ccwuji_join(repo, request_folder, zone, with_, config, run, lock):
    with host.zit_lock(repo, zone, lock=lock):
        try:
            # join is the request's own verb: ccwuji takes no --actor on it.
            answer = host.codeteam_ccwuji(["join", *(item for name in with_ for item in ("--with", name))],
                                          request_folder, config=config, actor=None, run=run)
        except host.JjError as error:
            if error.answer is None or error.answer.get("outcome") != "conflicted":
                raise
            files = tuple(error.answer["files"])
            if not (files and all(host._receipt(f) for f in files)
                    and host.settle_receipts(repo, request_folder, zone, config=config, run=run)):
                return host.JoinResult("conflicted", {error.answer["commit"]: files})
            # Only ccjin receipts conflicted and each took the zone's version: the request was replayed onto the
            # zone, so its tests run again, as after a rebase (creator hotfix 2026-12-08, Orc-Wuji #27386, jin #27379).
            return host.JoinResult("moved", {})
        # "rebased": the request now sits on zone commits its tests never saw, as jj's "moved" (§5.2); every other
        # outcome ccwuji answers ok leaves the request in the zone. The join has landed by now, so a failed sync
        # cannot undo it: the outcome stands and carries the error as its warning.
        status = "moved" if answer["outcome"] == "rebased" else "joined"
        try:
            _sync_zone_folder(repo, zone)
        except host.JjError as error:
            return host.JoinResult(status, {}, str(error))
    return host.JoinResult(status, {})


def _sync_zone_folder(repo, zone):
    """Bring the zone folder's index and files to its HEAD after a join moved zone, the zone's bookmark (zone/<name>):
    ccwuji 0.9.1 moves the branch the zone folder has checked out without updating the folder, so it shows the join as
    staged reverts that a zit would test and a save would commit (creator hotfix 2026-12-08, tessera #27452/#27482). A
    zone folder holds no work of its own (agent verbs are refused there), so a hard reset to HEAD loses nothing;
    untracked receipts stay. A failed listing or reset raises JjError, which _ccwuji_join turns into the join's
    warning; a branch no folder has checked out is a no-op."""
    listing = host.subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"], capture_output=True,
                                  text=True)
    if listing.returncode:
        raise host.JjError(f"git worktree list exited {listing.returncode}: {listing.stderr.strip()}")
    folder = None
    for block in listing.stdout.split("\n\n"):
        lines = dict(l.split(" ", 1) for l in block.splitlines() if " " in l)
        if lines.get("branch") == f"refs/heads/{zone}":
            folder = lines.get("worktree")
    if not folder:
        return
    reset = host.subprocess.run(["git", "-C", folder, "reset", "-q", "--hard", "HEAD"], capture_output=True, text=True)
    if reset.returncode:
        raise host.JjError(f"git reset exited {reset.returncode}: {reset.stderr.strip()}")
